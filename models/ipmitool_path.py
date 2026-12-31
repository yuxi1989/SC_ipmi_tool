"""定位用户安装的 ipmitool。"""
import os
from pathlib import Path
import shutil


def get_ipmitool_path():
    """显式配置优先，否则从当前进程的 PATH 查找。"""
    configured = os.environ.get("SC_IPMITOOL_PATH")
    if configured:
        path = Path(configured).expanduser()
        if path.is_absolute() and path.is_file() and os.access(path, os.X_OK):
            return str(path)
        raise FileNotFoundError("SC_IPMITOOL_PATH 必须指向可执行的 ipmitool 绝对路径")
    executable = shutil.which("ipmitool")
    if executable:
        return executable
    raise FileNotFoundError("请安装 ipmitool 并加入 PATH，或设置 SC_IPMITOOL_PATH 指向可执行文件")
