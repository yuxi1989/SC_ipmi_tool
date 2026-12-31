"""
统一的异常处理模块
提供装饰器和异常处理工具
"""
import functools
import threading
from typing import Callable, Any, Optional, Union
from PyQt5 import QtWidgets, QtCore
from utils.logger import logger


class ApplicationError(Exception):
    """应用程序基础异常类"""
    def __init__(self, message: str, operation: str = "", original_error: Optional[Exception] = None):
        self.message = message
        self.operation = operation
        self.original_error = original_error
        super().__init__(self.message)


class DatabaseError(ApplicationError):
    """数据库操作异常"""
    pass


class NetworkError(ApplicationError):
    """网络连接异常"""
    pass


class ConfigurationError(ApplicationError):
    """配置错误异常"""
    pass


class ValidationError(ApplicationError):
    """数据验证异常"""
    pass


def _is_main_thread() -> bool:
    """检查是否在主线程中"""
    try:
        # 检查是否在Qt主线程中
        return QtCore.QThread.currentThread() == QtCore.QCoreApplication.instance().thread()
    except:
        # 如果Qt没有初始化，回退到普通线程检查
        return threading.current_thread() == threading.main_thread()


def handle_exceptions(
    operation_name: str = "",
    show_dialog: bool = True,
    return_value: Any = None,
    log_level: str = "error"
):
    """
    统一的异常处理装饰器
    
    Args:
        operation_name: 操作名称，用于日志和错误提示
        show_dialog: 是否显示错误对话框
        return_value: 异常时的返回值
        log_level: 日志级别 (debug, info, warning, error, critical)
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except ApplicationError as e:
                # 应用程序自定义异常
                error_msg = f"{operation_name}失败: {e.message}"
                if e.original_error:
                    error_msg += f" (原始错误: {str(e.original_error)})"
                
                # 记录日志
                getattr(logger, log_level)(error_msg)
                
                # 显示错误对话框 (只有在主线程中才显示)
                if show_dialog and _is_main_thread():
                    QtWidgets.QMessageBox.critical(
                        None, "错误", f"{operation_name}时发生错误：\n{e.message}"
                    )
                
                return return_value
                
            except Exception as e:
                # 其他未预期的异常
                error_msg = f"{operation_name}发生未预期的错误: {str(e)}"
                
                # 记录异常（包含堆栈跟踪）
                logger.exception(error_msg)
                
                # 显示错误对话框 (只有在主线程中才显示)
                if show_dialog and _is_main_thread():
                    QtWidgets.QMessageBox.critical(
                        None, "系统错误", 
                        f"{operation_name}时发生系统错误：\n{str(e)}\n\n请查看日志文件获取详细信息。"
                    )
                
                return return_value
        
        return wrapper
    return decorator


def handle_database_operation(operation_name: str = "数据库操作"):
    """数据库操作专用异常处理装饰器"""
    return handle_exceptions(
        operation_name=operation_name,
        show_dialog=True,
        return_value=None,
        log_level="error"
    )


def handle_network_operation(operation_name: str = "网络操作", show_dialog: bool = False):
    """网络操作专用异常处理装饰器"""
    return handle_exceptions(
        operation_name=operation_name,
        show_dialog=show_dialog,  # 默认不显示对话框，避免线程安全问题
        return_value=None,
        log_level="warning"
    )


def handle_ui_operation(operation_name: str = "界面操作"):
    """UI操作专用异常处理装饰器"""
    return handle_exceptions(
        operation_name=operation_name,
        show_dialog=False,  # UI操作通常不需要弹框
        return_value=None,
        log_level="warning"
    )


def safe_execute(func: Callable, *args, operation_name: str = "", **kwargs) -> tuple[bool, Any]:
    """
    安全执行函数，返回执行结果和状态
    
    Returns:
        tuple: (是否成功, 结果或错误信息)
    """
    try:
        result = func(*args, **kwargs)
        return True, result
    except ApplicationError as e:
        error_msg = f"{operation_name}失败: {e.message}"
        logger.error(error_msg)
        return False, e.message
    except Exception as e:
        error_msg = f"{operation_name}发生未预期的错误: {str(e)}"
        logger.exception(error_msg)
        return False, str(e)


class ErrorReporter:
    """错误报告器，用于收集和报告错误信息"""
    
    def __init__(self):
        self.error_count = 0
        self.last_errors = []
        self.max_stored_errors = 10
    
    def report_error(self, error: Exception, operation: str = "", context: dict = None):
        """报告错误"""
        self.error_count += 1
        
        error_info = {
            'error': str(error),
            'operation': operation,
            'context': context or {},
            'type': type(error).__name__
        }
        
        # 保存最近的错误
        self.last_errors.append(error_info)
        if len(self.last_errors) > self.max_stored_errors:
            self.last_errors.pop(0)
        
        # 记录到日志
        logger.error(f"错误报告 - 操作: {operation}, 错误: {str(error)}, 上下文: {context}")
    
    def get_error_summary(self) -> dict:
        """获取错误摘要"""
        return {
            'total_errors': self.error_count,
            'recent_errors': self.last_errors.copy()
        }
    
    def clear_errors(self):
        """清除错误记录"""
        self.error_count = 0
        self.last_errors.clear()


# 全局错误报告器实例
error_reporter = ErrorReporter()
