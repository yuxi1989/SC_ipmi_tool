"""用操作系统凭据库保管每个数据库的 Fernet 密钥。"""
import sys
from uuid import uuid4

from cryptography.fernet import Fernet

SERVICE = "SC_ipmi_tool"


def system_vault():
    """只使用系统凭据后端，锁定或不可用时向调用者报告失败。"""
    if sys.platform == "darwin":
        from keyring.backends.macOS import Keyring
    elif sys.platform == "win32":
        from keyring.backends.Windows import WinVaultKeyring as Keyring
    else:
        from keyring.backends.SecretService import Keyring
    return Keyring()


def database_cipher(cursor, *, create=True):
    """在持有 SQLite 写锁的事务中初始化密钥标识，已有标识必须能解锁。"""
    row = cursor.execute("SELECT key_id FROM credential_store").fetchone()
    vault = system_vault()
    if row:
        key = vault.get_password(SERVICE, row[0])
        if not key:
            raise RuntimeError("系统凭据库中缺少此数据库的密钥")
    else:
        if not create:
            raise RuntimeError("数据库缺少凭据密钥标识")
        key_id = str(uuid4())
        key = Fernet.generate_key().decode("ascii")
        vault.set_password(SERVICE, key_id, key)
        if vault.get_password(SERVICE, key_id) != key:
            raise RuntimeError("系统凭据库未能保存密钥")
        cursor.execute("INSERT INTO credential_store VALUES (?)", (key_id,))
    return Fernet(key)
