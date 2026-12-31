import runpy
from pathlib import Path
import warnings
from cryptography.utils import CryptographyDeprecationWarning
from PyQt5 import QtWidgets, QtCore, QtGui
import sys
from controllers.main_window import MainWindow
from models.database import init_db
from models.config import Config
from utils.logger import logger
from utils.exceptions import handle_exceptions
from version import SOFTWARE_VERSION

# 忽略 CryptographyDeprecationWarning 警告
warnings.filterwarnings("ignore", category=CryptographyDeprecationWarning)

@handle_exceptions("应用程序启动", show_dialog=True)
def main():
    """应用程序主入口"""
    logger.info("应用程序启动")
    
    # 启用高DPI支持
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling)
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps)

    app = QtWidgets.QApplication(sys.argv)

    # 设置全局字体大小
    font = QtGui.QFont()
    font.setPointSize(Config.DEFAULT_FONT_SIZE)
    app.setFont(font)
    logger.info(f"设置全局字体大小: {Config.DEFAULT_FONT_SIZE}")

    # 初始化数据库
    try:
        init_db()
        logger.info("数据库初始化完成")
    except Exception as e:
        logger.error(f"数据库初始化失败: {e}")
        QtWidgets.QMessageBox.critical(
            None, "数据库错误", 
            f"数据库初始化失败：{str(e)}\n\n应用程序将退出。"
        )
        sys.exit(1)

    # 创建主窗口
    window = MainWindow()
    window.setWindowTitle(SOFTWARE_VERSION)
    window.show()
    
    logger.info("主窗口创建完成，应用程序启动成功")
    
    # 运行应用程序
    exit_code = app.exec_()
    logger.info(f"应用程序退出，退出码: {exit_code}")
    sys.exit(exit_code)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--run-script"]:
        if len(sys.argv) < 3:
            sys.exit(2)
        name = sys.argv[2]
        if Path(name).name != name or Path(name).suffix != ".py":
            sys.exit(2)
        script = Path(Config.get_scripts_dir_path()) / name
        sys.argv = [str(script), *sys.argv[3:]]
        runpy.run_path(str(script), run_name="__main__")
    else:
        main()