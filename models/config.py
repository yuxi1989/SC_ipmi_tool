"""
配置管理模块
统一管理应用程序的所有配置信息
"""
import os
import sys
import json
from pathlib import Path
from typing import Dict, Any, Optional
from models.ipmitool_path import get_ipmitool_path


def _client_data_dir():
    """打包客户端将可写数据放在当前用户的应用数据目录。"""
    if not getattr(sys, "frozen", False):
        return None
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData/Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library/Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    return base / "SC_IPMI_TOOL"


class Config:
    """应用程序配置管理类"""
    
    # 数据库配置
    DATA_DIR = _client_data_dir()
    DATABASE_FILE = str(DATA_DIR / "servers.db") if DATA_DIR else "servers.db"
    
    # 连接超时配置
    SSH_TIMEOUT = 30
    SSH_BANNER_TIMEOUT = 60
    IPMI_TIMEOUT = 30
    IPMI_SENSOR_TIMEOUT = 90
    IPMI_RETRIES = 1
    
    # IPMI电源操作配置
    IPMI_POWER_TIMEOUT = 60  # IPMI电源操作超时时间（秒）
    IPMI_POWER_CHECK_INTERVAL = 3  # 状态检查间隔（秒）
    IPMI_POWER_MAX_RETRIES = 5  # 最大重试次数
    IPMI_POWER_WAIT_TIMES = {
        'on': 15,      # 开机等待时间（秒）
        'off': 10,     # 关机等待时间（秒）  
        'reset': 20    # 重启等待时间（秒）
    }
    
    # 日志配置
    LOG_LEVEL = "INFO"
    LOG_DIR = str(DATA_DIR / "Logs") if DATA_DIR else "Logs"
    LOG_FILE = "app.log"
    LOG_MAX_BYTES = 5 * 1024 * 1024  # 5MB
    LOG_BACKUP_COUNT = 3
    
    # UI配置
    DEFAULT_FONT_SIZE = 10
    WINDOW_TITLE = "SC IPMI工具"
    WINDOW_MIN_WIDTH = 800
    WINDOW_MIN_HEIGHT = 600
    
    # 表格配置
    MAX_CONCURRENT_WORKERS = 5
    TABLE_REFRESH_INTERVAL = 1000  # 毫秒
    
    # 设置文件路径
    SETTINGS_FILE = "settings.json"
    
    # 资源文件路径
    RESOURCES_DIR = "resources"
    
    # 脚本路径
    SCRIPTS_DIR = "scripts"
    
    @classmethod
    def get_log_file_path(cls) -> str:
        """获取日志文件完整路径"""
        return os.path.join(cls.LOG_DIR, cls.LOG_FILE)
    
    get_ipmitool_path = staticmethod(get_ipmitool_path)

    @classmethod
    def get_settings_file_path(cls) -> str:
        """获取设置文件完整路径"""
        if cls.DATA_DIR:
            return str(cls.DATA_DIR / cls.SETTINGS_FILE)
        return os.path.join(os.path.dirname(os.path.dirname(__file__)), cls.SETTINGS_FILE)
    
    @classmethod
    def get_resources_dir_path(cls) -> str:
        """获取资源目录完整路径"""
        return os.path.join(os.path.dirname(os.path.dirname(__file__)), cls.RESOURCES_DIR)
    
    @classmethod
    def get_scripts_dir_path(cls) -> str:
        """获取脚本目录完整路径"""
        return os.path.join(os.path.dirname(os.path.dirname(__file__)), cls.SCRIPTS_DIR)

    @classmethod
    def get_script_command(cls, script_name: str) -> list[str]:
        """源码运行时使用当前解释器，打包后由程序的脚本入口执行。"""
        if getattr(sys, "frozen", False):
            return [sys.executable, "--run-script", script_name]
        return [sys.executable, os.path.join(cls.get_scripts_dir_path(), script_name)]


class SettingsManager:
    """设置管理器，用于保存和恢复用户设置"""
    
    def __init__(self):
        self.settings_file = Config.get_settings_file_path()
        self._settings: Dict[str, Any] = {}
        self.load_settings()
    
    def load_settings(self) -> None:
        """从文件加载设置"""
        try:
            if os.path.exists(self.settings_file):
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    self._settings = json.load(f)
        except Exception as e:
            print(f"加载设置文件失败: {e}")
            self._settings = {}
    
    def save_settings(self) -> None:
        """保存设置到文件"""
        try:
            os.makedirs(os.path.dirname(self.settings_file), exist_ok=True)
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(self._settings, f, indent=4, ensure_ascii=False)
        except Exception as e:
            print(f"保存设置文件失败: {e}")
    
    def get_setting(self, key: str, default: Any = None) -> Any:
        """获取设置值"""
        return self._settings.get(key, default)
    
    def set_setting(self, key: str, value: Any) -> None:
        """设置值"""
        self._settings[key] = value
    
    def get_column_widths(self) -> Optional[list]:
        """获取表格列宽设置"""
        return self.get_setting('column_widths')
    
    def set_column_widths(self, widths: list) -> None:
        """设置表格列宽"""
        self.set_setting('column_widths', widths)
    
    def get_window_geometry(self) -> Optional[Dict[str, int]]:
        """获取窗口几何信息"""
        return self.get_setting('window_geometry')
    
    def set_window_geometry(self, geometry: Dict[str, int]) -> None:
        """设置窗口几何信息"""
        self.set_setting('window_geometry', geometry)


# 全局设置管理器实例
settings_manager = SettingsManager()
