from PyQt5 import QtWidgets, QtCore, QtGui
import openpyxl
import sqlite3
import os
import sys
import json
import subprocess
from models import database
from models.constants import TABLE_HEADERS, EDITABLE_COLUMNS, STATUS_COL, TIMER_INTERVAL, HEADER_TO_DB_COLUMN_MAP

class UiMainWindow(object):
    SETTINGS_FILE = 'settings.json'

    def setup_ui(self, main_window):
        main_window.setObjectName("MainWindow")
        main_window.resize(800, 600)

        # 创建菜单栏
        self.menubar = QtWidgets.QMenuBar(main_window)
        main_window.setMenuBar(self.menubar)

        # 创建操作菜单
        self.operation_menu = QtWidgets.QMenu("操作")
        self.menubar.addMenu(self.operation_menu)

        # 添加IPMI电源操作菜单项
        self.ipmi_power_action = QtWidgets.QAction("服务器IPMI电源操作", main_window)
        self.ipmi_power_action.setIcon(QtGui.QIcon(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'resources', 'power.svg')))
        self.ipmi_power_action.setStatusTip("控制服务器电源状态")
        self.operation_menu.addAction(self.ipmi_power_action)

        # 添加华为风扇控制菜单项
        self.huawei_fan_action = QtWidgets.QAction("华为服务器SSH风扇转速设置", main_window)
        self.huawei_fan_action.setIcon(QtGui.QIcon(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'resources', 'fan.svg')))
        self.huawei_fan_action.setStatusTip("调整华为服务器风扇转速")
        self.operation_menu.addAction(self.huawei_fan_action)

        # 添加帮助菜单
        self.help_menu = QtWidgets.QMenu("帮助")
        self.menubar.addMenu(self.help_menu)
        self.update_action = QtWidgets.QAction("更新内容", main_window)
        self.help_menu.addAction(self.update_action)

        # 创建中央部件
        self.central_widget = QtWidgets.QWidget(main_window)
        self.central_widget.setObjectName("central_widget")

        # 创建垂直布局
        self.vertical_layout = QtWidgets.QVBoxLayout(self.central_widget)
        self.vertical_layout.setContentsMargins(10, 10, 10, 10)
        self.vertical_layout.setSpacing(10)

        self.server_table = QtWidgets.QTableWidget(self.central_widget)
        self.server_table.setObjectName("server_table")
        self.server_table.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.server_table.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.server_table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.vertical_layout.addWidget(self.server_table)

        self.button_layout = QtWidgets.QHBoxLayout()
        self.button_layout.setSpacing(10)

        self.add_button = QtWidgets.QPushButton("添加", self.central_widget)
        self.button_layout.addWidget(self.add_button)

        self.modify_button = QtWidgets.QPushButton("修改", self.central_widget)
        self.button_layout.addWidget(self.modify_button)

        self.delete_button = QtWidgets.QPushButton("删除", self.central_widget)
        self.button_layout.addWidget(self.delete_button)

        self.refresh_button = QtWidgets.QPushButton("刷新列表", self.central_widget)
        self.button_layout.addWidget(self.refresh_button)

        self.read_idrac_status_button = QtWidgets.QPushButton("读取iDRAC状态", self.central_widget)
        self.button_layout.addWidget(self.read_idrac_status_button)

        self.read_ipmi_status_button = QtWidgets.QPushButton("读取IPMI状态", self.central_widget)
        self.button_layout.addWidget(self.read_ipmi_status_button)

        self.fan_speed_button = QtWidgets.QPushButton(self.central_widget)
        self.fan_speed_button.setObjectName("fan_speed_button")
        self.fan_speed_button.setText("IPMI调整风扇转速")
        self.button_layout.addWidget(self.fan_speed_button)

        self.import_button = QtWidgets.QPushButton("导入列表", self.central_widget)
        self.button_layout.addWidget(self.import_button)

        self.export_button = QtWidgets.QPushButton("导出列表", self.central_widget)
        self.button_layout.addWidget(self.export_button)

        self.vertical_layout.addLayout(self.button_layout)

        self.log_view = QtWidgets.QTextEdit(self.central_widget)
        self.log_view.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Preferred)
        self.log_view.setObjectName("log_view")
        self.vertical_layout.addWidget(self.log_view)

        # 设置中央部件
        main_window.setCentralWidget(self.central_widget)

        # 初始化并添加状态栏
        self.statusbar = QtWidgets.QStatusBar(main_window)
        self.statusbar.setObjectName("statusbar")
        main_window.setStatusBar(self.statusbar)

        self.retranslate_ui(main_window)
        QtCore.QMetaObject.connectSlotsByName(main_window)

    def retranslate_ui(self, main_window):
        _translate = QtCore.QCoreApplication.translate
        main_window.setWindowTitle(_translate("MainWindow", "服务器管理"))

    def display_output(self, output):
        """仅负责显示输出内容"""
        current_time = QtCore.QDateTime.currentDateTime().toString("yyyy-MM-dd hh:mm:ss")
        self.log_view.append("="*50)
        self.log_view.append(f"[{current_time}] 执行结果:")
        self.log_view.append(output.strip() if output.strip() else "脚本执行完成，无输出内容")
        self.log_view.append("")
        self.log_view.verticalScrollBar().setValue(
            self.log_view.verticalScrollBar().maximum()
        )

    def clear_log(self):
        """清除日志内容"""
        self.log_view.clear()
        current_time = QtCore.QDateTime.currentDateTime().toString("yyyy-MM-dd hh:mm:ss")
        self.log_view.append(f"[{current_time}] 日志已清除")



    def stop_all_threads(self):
        """
        停止所有运行中的线程
        """
        try:
            # 停止所有工作线程
            for thread in self.worker_threads:
                if thread.isRunning():
                    thread.quit()
                    thread.wait(3000)  # 等待3秒
                    if thread.isRunning():
                        thread.terminate()
            self.worker_threads.clear()
        except Exception as e:
            print(f"停止线程时出错: {e}")

    def closeEvent(self, event):
        """
        窗口关闭事件处理
        """
        try:
            # 先停止所有线程
            self.stop_all_threads()
            # 保存设置
            self.save_settings()
            event.accept()
        except Exception as e:
            print(f"关闭窗口时出错: {e}")
            event.accept()

class IpmiStatusWorker(QtCore.QThread):
    """IPMI状态查询工作线程"""
    status_updated = QtCore.pyqtSignal(int, dict)  # 参数：server_id, status_dict

    def __init__(self, ip, port, username, password, server_id, hostname):
        super().__init__()
        self.ip = ip
        self.port = port
        self.username = username
        self.password = password
        self.server_id = server_id
        self.hostname = hostname

    def run(self):
        try:
            from models.ipmi import get_ipmi_status
            status = get_ipmi_status(
                self.ip, self.port, self.username, 
                self.password, self.server_id, self.hostname
            )
            self.status_updated.emit(self.server_id, status)
        except Exception as e:
            print(f"IPMI状态查询失败: {e}")

    def on_fan_speed_clicked(self):
        """风扇转速按钮点击事件"""
        self.run_script("huawei_server_set_FAN_level.py")

class ScriptRunner(QtCore.QThread):
    output_signal = QtCore.pyqtSignal(str)

    def __init__(self, script_path, parent=None):
        super(ScriptRunner, self).__init__(parent)
        self.script_path = script_path
        self.arguments = []  # 用于传递命令行参数

    def run(self):
        try:
            # 将脚本路径和参数合并为一个完整的命令列表
            command = ["python", self.script_path] + self.arguments
            print(f"Running script: {self.script_path}")  # 调试信息

            result = subprocess.run(
                command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding='utf-8', errors='replace'
            )
            output = result.stdout + result.stderr
        except subprocess.CalledProcessError as e:
            output = f"脚本执行失败，退出码: {e.returncode}\n标准输出: {e.stdout}\n错误输出: {e.stderr}"
        except Exception as e:
            output = f"无法执行脚本: {str(e)}"

        self.output_signal.emit(output)