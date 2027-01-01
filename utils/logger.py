"""
统一的日志管理模块
提供应用程序级别的日志记录功能
"""
import logging
import os
from logging.handlers import RotatingFileHandler
from typing import Optional
from models.config import Config


class Logger:
    """日志管理器类"""
    
    _instance: Optional['Logger'] = None
    _logger: Optional[logging.Logger] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if self._logger is None:
            self._setup_logger()
    
    def _setup_logger(self) -> None:
        """设置日志记录器"""
        # 创建日志目录
        os.makedirs(Config.LOG_DIR, exist_ok=True)
        
        # 创建logger
        self._logger = logging.getLogger("SC_IPMI_TOOL")
        self._logger.setLevel(getattr(logging, Config.LOG_LEVEL))
        
        # 避免重复添加处理器
        if not self._logger.handlers:
            # 文件处理器 - 使用轮转文件
            file_handler = RotatingFileHandler(
                Config.get_log_file_path(),
                maxBytes=Config.LOG_MAX_BYTES,
                backupCount=Config.LOG_BACKUP_COUNT,
                encoding="utf-8",
                encoding='utf-8'
            )
            file_handler.setLevel(logging.INFO)
            
            # 控制台处理器 - 仅用于调试
            console_handler = logging.StreamHandler()
            console_handler.setLevel(logging.DEBUG)
            
            # 格式化器
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
            )
            file_handler.setFormatter(formatter)
            console_handler.setFormatter(formatter)
            
            # 添加处理器
            self._logger.addHandler(file_handler)
            
            # 只在调试模式下添加控制台处理器
            if Config.LOG_LEVEL == "DEBUG":
                self._logger.addHandler(console_handler)
    
    def get_logger(self) -> logging.Logger:
        """获取日志记录器实例"""
        return self._logger
    
    def debug(self, message: str) -> None:
        """记录调试信息"""
        self._logger.debug(message)
    
    def info(self, message: str) -> None:
        """记录信息"""
        self._logger.info(message)
    
    def warning(self, message: str) -> None:
        """记录警告"""
        self._logger.warning(message)
    
    def error(self, message: str) -> None:
        """记录错误"""
        self._logger.error(message)
    
    def critical(self, message: str) -> None:
        """记录严重错误"""
        self._logger.critical(message)
    
    def exception(self, message: str) -> None:
        """记录异常（包含堆栈跟踪）"""
        self._logger.exception(message)


# 全局日志实例
logger = Logger()

# 便捷函数
def get_logger() -> logging.Logger:
    """获取日志记录器实例"""
    return logger.get_logger()

def debug(message: str) -> None:
    """记录调试信息"""
    logger.debug(message)

def info(message: str) -> None:
    """记录信息"""
    logger.info(message)

def warning(message: str) -> None:
    """记录警告"""
    logger.warning(message)

def error(message: str) -> None:
    """记录错误"""
    logger.error(message)

def critical(message: str) -> None:
    """记录严重错误"""
    logger.critical(message)

def exception(message: str) -> None:
    """记录异常（包含堆栈跟踪）"""
    logger.exception(message)
