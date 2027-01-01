"""
数据访问层 - 提供统一的数据访问接口
封装所有数据库操作，提供更高级的数据访问方法
"""
import sqlite3
from functools import lru_cache
from contextlib import contextmanager
from typing import List, Optional, Dict, Any, Tuple
from utils.exceptions import DatabaseError, handle_database_operation
from utils.logger import logger
from models.config import Config
from models.constants import HEADER_TO_DB_COLUMN_MAP
from models.credentials import database_cipher

SERVER_COLUMNS = tuple(HEADER_TO_DB_COLUMN_MAP.values())
LIST_COLUMNS = ", ".join("NULL AS password" if col == "password" else col for col in SERVER_COLUMNS)


class DatabaseConnection:
    """数据库连接管理器"""
    
    def __init__(self, database_path: str = None):
        self.database_path = database_path or Config.DATABASE_FILE
    
    @contextmanager
    def get_connection(self):
        """获取数据库连接的上下文管理器"""
        conn = None
        try:
            conn = sqlite3.connect(self.database_path)
            conn.execute("PRAGMA secure_delete = ON")
            conn.row_factory = sqlite3.Row  # 允许按列名访问
            yield conn
        except sqlite3.Error as e:
            logger.error(f"数据库连接错误: {e}")
            if conn:
                conn.rollback()
            raise DatabaseError(f"数据库连接失败: {str(e)}", "数据库连接", e)
        finally:
            if conn:
                conn.close()
    
    @contextmanager
    def get_cursor(self):
        """获取数据库游标的上下文管理器"""
        with self.get_connection() as conn:
            try:
                cursor = conn.cursor()
                yield cursor, conn
                conn.commit()
            except sqlite3.Error as e:
                conn.rollback()
                raise DatabaseError(f"数据库操作失败: {str(e)}", "数据库操作", e)


class ServerRepository:
    """服务器数据访问仓储类"""
    
    def __init__(self, database_path=None):
        self.db = DatabaseConnection(database_path)
        self._ensure_database_initialized()
    
    def _ensure_database_initialized(self):
        """确保数据库已初始化"""
        try:
            self.create_table()
            self.update_table_structure()
            with self.db.get_cursor() as (cursor, _):
                cursor.execute("BEGIN IMMEDIATE")
                cursor.execute("CREATE TABLE IF NOT EXISTS credential_store (key_id TEXT NOT NULL)")
                legacy = cursor.execute(
                    "SELECT id, password FROM servers WHERE typeof(password) = 'text' AND password != ''"
                ).fetchall()
                if legacy:
                    cipher = database_cipher(cursor)
                    cursor.executemany("UPDATE servers SET password = ? WHERE id = ?", (
                        (cipher.encrypt(password.encode()), server_id) for server_id, password in legacy
                    ))
        except Exception as e:
            logger.error(f"数据库初始化失败: {e}")
            raise DatabaseError("数据库初始化失败：" + str(e), "数据库初始化", e)
    
    def create_table(self) -> None:
        """创建服务器表，确保表结构与UI中的列顺序一致"""
        with self.db.get_cursor() as (cursor, conn):
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS servers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    hostname TEXT NOT NULL,
                    ip_address TEXT NOT NULL,
                    ssh_port TEXT,
                    ipmi_port TEXT,
                    username TEXT NOT NULL,
                    password TEXT NOT NULL,
                    brand TEXT,
                    system_model TEXT,
                    status_update_time TEXT,
                    service_tag TEXT,
                    temperature TEXT,
                    fan_speed TEXT,
                    power_consumption TEXT,
                    voltage TEXT,
                    firmware_version TEXT,
                    mac_address TEXT,
                    power_state TEXT,
                    cpu_info TEXT,
                    memory_info TEXT,
                    mgmt_ip TEXT,
                    disk_info TEXT
                )
            ''')
        logger.info("服务器表创建成功")
    
    def update_table_structure(self) -> None:
        """更新服务器表的结构，添加缺少的列"""
        expected_columns = [
            "id", "hostname", "ip_address", "ssh_port", "ipmi_port", "username", "password",
            "brand", "system_model", "status_update_time", "service_tag", "temperature",
            "fan_speed", "power_consumption", "voltage", "firmware_version", 
            "mac_address", "power_state", "cpu_info", "memory_info", "mgmt_ip", "disk_info"
        ]
        
        with self.db.get_cursor() as (cursor, conn):
            cursor.execute("PRAGMA table_info(servers)")
            current_columns = [info[1] for info in cursor.fetchall()]

            # 添加缺少的列
            for column in expected_columns:
                if column not in current_columns:
                    cursor.execute(f"ALTER TABLE servers ADD COLUMN {column} TEXT")
                    logger.info(f"添加列: {column}")
    
    @handle_database_operation("获取所有服务器")
    def get_all_servers(self) -> List[Tuple]:
        """获取所有服务器信息"""
        with self.db.get_cursor() as (cursor, conn):
            cursor.execute(f"SELECT {LIST_COLUMNS} FROM servers ORDER BY id")
            servers = cursor.fetchall()
            logger.debug(f"获取到 {len(servers)} 台服务器")
            return [tuple(server) for server in servers]
    
    def get_list_row(self, server_id):
        """读取单行列表资料，无需访问凭据库。"""
        with self.db.get_cursor() as (cursor, _):
            row = cursor.execute(f"SELECT {LIST_COLUMNS} FROM servers WHERE id = ?", (server_id,)).fetchone()
            return tuple(row) if row else None

    def get_server_by_id(self, server_id: int) -> Optional[Tuple]:
        """根据ID获取服务器信息"""
        with self.db.get_cursor() as (cursor, conn):
            cursor.execute(f"SELECT {', '.join(SERVER_COLUMNS)} FROM servers WHERE id = ?", (server_id,))
            server = cursor.fetchone()
            if server:
                logger.debug(f"获取服务器 ID={server_id}")
                values = list(server)
                if server["password"]:
                    values[6] = database_cipher(cursor, create=False).decrypt(server["password"]).decode()
                return tuple(values)
            else:
                logger.warning(f"未找到服务器 ID={server_id}")
                return None
    
    def add_server(self, server_data: Dict[str, Any]) -> int:
        """添加新的服务器记录"""
        with self.db.get_cursor() as (cursor, _):
            cursor.execute("BEGIN IMMEDIATE")
            return self._insert_server(cursor, server_data)

    def _insert_server(self, cursor, fields):
        """在调用者的事务中新增服务器。"""
        for name in ("hostname", "ip_address", "username"):
            if not fields.get(name):
                raise DatabaseError(f"缺少必填字段: {name}", "数据验证")
        values = {column: fields.get(column, "") for column in SERVER_COLUMNS[1:]}
        self._encrypt_password(cursor, values)
        columns = ", ".join(values)
        placeholders = ", ".join("?" for _ in values)
        cursor.execute(f"INSERT INTO servers ({columns}) VALUES ({placeholders})", tuple(values.values()))
        logger.info(f"添加服务器成功 ID={cursor.lastrowid}")
        return cursor.lastrowid

    @staticmethod
    def _encrypt_password(cursor, fields):
        """仅在提交密码字段时加密。"""
        if "password" in fields:
            password = fields["password"]
            fields["password"] = database_cipher(cursor).encrypt(str(password).encode()) if password else ""

    def _update_server(self, cursor, server_id, fields):
        """在调用者的事务中更新指定字段。"""
        if not fields.keys() <= set(SERVER_COLUMNS[1:]):
            raise DatabaseError("未知服务器字段", "更新服务器")
        self._encrypt_password(cursor, fields)
        assignments = ", ".join(f"{name} = ?" for name in fields)
        cursor.execute(f"UPDATE servers SET {assignments} WHERE id = ?", (*fields.values(), server_id))
        if cursor.rowcount == 0:
            raise DatabaseError(f"未找到要更新的服务器 ID={server_id}", "更新服务器")
        logger.info(f"更新服务器成功 ID={server_id}, 字段={list(fields)}")

    def update_server(self, server_id: int, **kwargs) -> None:
        """更新服务器信息，支持动态字段更新。"""
        if kwargs:
            with self.db.get_cursor() as (cursor, _):
                cursor.execute("BEGIN IMMEDIATE")
                self._update_server(cursor, server_id, kwargs)

    def import_server(self, fields):
        """按管理地址和 IPMI 端口匹配，在同一事务中比较、写入并返回行结果。"""
        values = {key: "" if value is None else str(value) for key, value in fields.items()
                  if key in SERVER_COLUMNS[1:]}
        for name in ("hostname", "ip_address", "username"):
            values[name] = values.get(name, "").strip()
            if not values[name]:
                raise DatabaseError(f"缺少必填字段: {name}", "Excel 导入")
        for name in ("ssh_port", "ipmi_port"):
            port = values.get(name, "").strip()
            if port and (not port.isascii() or not port.isdigit() or not 1 <= int(port) <= 65535):
                raise DatabaseError(f"端口无效: {name}", "Excel 导入")
            values[name] = str(int(port)) if port else ""
        if not values.get("password"):
            values.pop("password", None)

        with self.db.get_cursor() as (cursor, _):
            cursor.execute("BEGIN IMMEDIATE")
            matches = cursor.execute("""
                SELECT * FROM servers
                WHERE trim(ip_address) = ? COLLATE NOCASE
                  AND ltrim(COALESCE(NULLIF(trim(ipmi_port), ''), '623'), '0') = ?
                LIMIT 2
            """, (values["ip_address"], values["ipmi_port"] or "623")).fetchall()
            if len(matches) > 1:
                raise DatabaseError("管理地址和 IPMI 端口匹配到多条记录", "Excel 导入")
            if not matches:
                self._insert_server(cursor, values)
                return "新增"

            current = matches[0]
            changes = {}
            for name, value in values.items():
                previous = current[name] or ""
                if name == "password" and previous:
                    previous = database_cipher(cursor, create=False).decrypt(previous).decode()
                if previous != value:
                    changes[name] = value
            if not changes:
                return "跳过"
            self._update_server(cursor, current["id"], changes)
            return "更新"

    def update_server_field(self, server_id: int, column_name: str, new_value: Any) -> None:
        """更新服务器的指定字段"""
        self.update_server(server_id, **{column_name: new_value})

    @handle_database_operation("删除服务器")
    def delete_server(self, server_id: int) -> None:
        """删除服务器记录"""
        with self.db.get_cursor() as (cursor, conn):
            cursor.execute('DELETE FROM servers WHERE id = ?', (server_id,))
            
            if cursor.rowcount == 0:
                raise DatabaseError(f"未找到要删除的服务器 ID={server_id}", "删除服务器")
            
            logger.info(f"删除服务器成功 ID={server_id}")
    
    def delete_servers(self, server_ids: List[int]) -> int:
        """批量删除服务器记录"""
        if not server_ids:
            return 0
        
        with self.db.get_cursor() as (cursor, conn):
            placeholders = ', '.join(['?' for _ in server_ids])
            cursor.execute(f'DELETE FROM servers WHERE id IN ({placeholders})', server_ids)
            deleted_count = cursor.rowcount
            
            logger.info(f"批量删除服务器成功，删除数量: {deleted_count}")
            return deleted_count
    
    @handle_database_operation("清空服务器表")
    def clear_all_servers(self) -> int:
        """清空服务器表"""
        with self.db.get_cursor() as (cursor, conn):
            cursor.execute('DELETE FROM servers')
            deleted_count = cursor.rowcount
            
            logger.info(f"清空服务器表成功，删除数量: {deleted_count}")
            return deleted_count
    
    @handle_database_operation("搜索服务器")
    def search_servers(self, keyword: str, fields: List[str] = None) -> List[Tuple]:
        """搜索服务器"""
        if not keyword.strip():
            return self.get_all_servers()
        
        if fields is None:
            fields = ['hostname', 'ip_address', 'brand', 'system_model']
        
        # 构建搜索条件
        conditions = []
        params = []
        for field in fields:
            conditions.append(f"{field} LIKE ?")
            params.append(f"%{keyword}%")
        
        where_clause = " OR ".join(conditions)
        
        with self.db.get_cursor() as (cursor, conn):
            cursor.execute(f"SELECT {LIST_COLUMNS} FROM servers WHERE {where_clause} ORDER BY id", params)
            servers = cursor.fetchall()
            logger.debug(f"搜索关键词'{keyword}'，找到 {len(servers)} 台服务器")
            return [tuple(server) for server in servers]
    
    @handle_database_operation("获取服务器统计信息")
    def get_server_statistics(self) -> Dict[str, Any]:
        """获取服务器统计信息"""
        with self.db.get_cursor() as (cursor, conn):
            # 总数量
            cursor.execute("SELECT COUNT(*) FROM servers")
            total_count = cursor.fetchone()[0]
            
            # 按品牌统计
            cursor.execute("""
                SELECT brand, COUNT(*) as count 
                FROM servers 
                WHERE brand != '' AND brand IS NOT NULL
                GROUP BY brand 
                ORDER BY count DESC
            """)
            brand_stats = dict(cursor.fetchall())
            
            # 按电源状态统计
            cursor.execute("""
                SELECT power_state, COUNT(*) as count 
                FROM servers 
                WHERE power_state != '' AND power_state IS NOT NULL
                GROUP BY power_state
            """)
            power_stats = dict(cursor.fetchall())
            
            stats = {
                'total_count': total_count,
                'brand_statistics': brand_stats,
                'power_statistics': power_stats
            }
            
            logger.debug(f"获取服务器统计信息: {stats}")
            return stats


# 全局仓储实例
@lru_cache(maxsize=1)
def get_repository():
    """首次启动或首次使用数据库时完成初始化。"""
    return ServerRepository()
