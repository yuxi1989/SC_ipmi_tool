from PyQt5 import QtWidgets, QtCore, QtGui
import sys
import os
import subprocess
from datetime import datetime
from gui.background import run_task
from gui.main_window import UiMainWindow
from gui.fan_speed_dialog import FanSpeedDialog
from controllers.add_server import AddServerDialog
from controllers.modify_server import ModifyServerDialog
from controllers.delete_server import DeleteServerDialog
from models import database
from models.idrac import get_idrac_status
from models.ipmi import get_ipmi_status
from models.constants import HEADER_TO_DB_COLUMN_MAP, TABLE_HEADERS, EDITABLE_COLUMNS, STATUS_COL, TIMER_INTERVAL
from models.workers import PowerWorker, ServerStatusWorker
from models.config import Config, settings_manager
from utils.logger import logger
from utils.exceptions import handle_ui_operation, handle_database_operation, ApplicationError
from version import SOFTWARE_VERSION, UPDATE_CONTENT
import openpyxl

MESSAGE_SELECT_SERVER = "请先选择一个服务器条目"

class MainWindow(QtWidgets.QMainWindow):
    @handle_ui_operation("主窗口初始化")
    def __init__(self):
        super(MainWindow, self).__init__()
        logger.info("开始初始化主窗口")
        
        try:
            # 初始化UI
            self.ui = UiMainWindow()
            self.ui.setup_ui(self)
            logger.info("UI界面设置完成")
            
            # 设置窗口图标
            self._setup_window_icon()
            
            # 初始化数据和界面
            self.setup_table_headers()
            self.load_servers()
            self.restore_settings()
            
            # 连接信号
            self.setup_button_signals()
            self.setup_menu_signals()

            # 设置表格属性
            self.ui.server_table.horizontalHeader().setSectionsMovable(True)
            self.worker_threads = []
            self.power_worker = None
            self.fan_process = None

            # 监听表格编辑事件
            self.ui.server_table.itemChanged.connect(self.save_table_edits)

            # 存储选中行的变量
            self.selected_rows = set()

            # 连接表格选中信号
            self.ui.server_table.itemSelectionChanged.connect(self.on_selection_changed)

            # 初始化状态标志
            self.reading_idrac_status = False
            self.reading_ipmi_status = False

            # 窗口最大化
            self.showMaximized()
            
            logger.info("主窗口初始化完成")

        except Exception as e:
            logger.error(f"主窗口初始化失败: {e}")
            raise ApplicationError(f"主窗口初始化失败: {str(e)}", "主窗口初始化", e)
    
    def _setup_window_icon(self):
        """设置窗口图标"""
        try:
            resources_dir = Config.get_resources_dir_path()
            
            # 根据操作系统选择合适的图标文件
            if sys.platform == 'win32':
                icon_path = os.path.join(resources_dir, 'logo.ico')
            elif sys.platform == 'darwin':
                icon_path = os.path.join(resources_dir, 'logo.icns')
            else:
                icon_path = os.path.join(resources_dir, 'logo.svg')
            
            # 如果特定格式的图标不存在，使用通用的SVG格式
            if not os.path.exists(icon_path):
                icon_path = os.path.join(resources_dir, 'logo.svg')
            
            if os.path.exists(icon_path):
                self.setWindowIcon(QtGui.QIcon(icon_path))
                logger.info(f"窗口图标设置成功: {icon_path}")
            else:
                logger.warning("未找到窗口图标文件")
                
        except Exception as e:
            logger.warning(f"设置窗口图标失败: {e}")

    @handle_ui_operation("窗口关闭")
    def closeEvent(self, event):
        """窗口关闭事件"""
        if (self.power_worker is not None or self.fan_process is not None
                or any(worker.isRunning() for worker in self.worker_threads)):
            event.ignore()
            self.statusBar().showMessage("后台操作尚未结束，请稍后关闭窗口。")
            return
        try:
            self.save_settings()
            logger.info("应用程序正常关闭")
            event.accept()
        except Exception as e:
            logger.error(f"窗口关闭时出错: {str(e)}")
            event.accept()

    @handle_ui_operation("保存设置")
    def save_settings(self):
        """保存设置"""
        try:
            # 保存列宽设置
            column_widths = [self.ui.server_table.columnWidth(i) 
                           for i in range(self.ui.server_table.columnCount())]
            settings_manager.set_column_widths(column_widths)
            
            # 保存窗口几何信息
            geometry = {
                'x': self.x(),
                'y': self.y(),
                'width': self.width(),
                'height': self.height(),
                'maximized': self.isMaximized()
            }
            settings_manager.set_window_geometry(geometry)
            
            # 保存到文件
            settings_manager.save_settings()
            logger.info("设置保存成功")
            
        except Exception as e:
            logger.error(f"保存设置失败: {e}")

    @handle_ui_operation("恢复设置")
    def restore_settings(self):
        """恢复设置"""
        try:
            # 恢复列宽设置
            column_widths = settings_manager.get_column_widths()
            if column_widths:
                for i, width in enumerate(column_widths):
                    if i < self.ui.server_table.columnCount():
                        self.ui.server_table.setColumnWidth(i, width)
                logger.debug("列宽设置恢复成功")
            
            # 恢复窗口几何信息
            geometry = settings_manager.get_window_geometry()
            if geometry:
                self.setGeometry(
                    geometry.get('x', 100),
                    geometry.get('y', 100),
                    geometry.get('width', Config.WINDOW_MIN_WIDTH),
                    geometry.get('height', Config.WINDOW_MIN_HEIGHT)
                )
                if geometry.get('maximized', False):
                    self.showMaximized()
                logger.debug("窗口几何信息恢复成功")
                
            logger.info("设置恢复成功")
            
        except Exception as e:
            logger.error(f"恢复设置失败: {e}")

    def setup_table_signals(self):
        """设置表格相关的信号连接"""
        self.ui.server_table.cellDoubleClicked.connect(self.on_table_double_clicked)
        self.ui.server_table.itemSelectionChanged.connect(self.on_selection_changed)

    def on_table_double_clicked(self, row, column):
        """处理表格双击事件"""
        pass

    @handle_ui_operation("选择变化处理")
    def on_selection_changed(self):
        """处理表格选中行变化"""
        try:
            selected_items = self.ui.server_table.selectedItems()
            self.selected_rows = {item.row() for item in selected_items}
            logger.debug(f"表格选择变化，选中行数: {len(self.selected_rows)}")
        except Exception as e:
            logger.error(f"处理表格选择变化时出错: {e}")
            self.selected_rows = set()

    @handle_ui_operation("显示更新对话框")
    def show_update_dialog(self):
        """显示更新内容对话框"""
        logger.info("显示更新内容对话框")
        try:
            msg = QtWidgets.QMessageBox()
            msg.setWindowTitle("更新内容")
            msg.setText(f"当前版本：{SOFTWARE_VERSION}\n\n更新内容：\n{UPDATE_CONTENT}")
            msg.setIcon(QtWidgets.QMessageBox.Information)
            msg.exec_()
        except Exception as e:
            logger.error(f"显示更新对话框时出错: {e}")

    def setup_table_headers(self):
        """设置表格头部"""
        self.ui.server_table.setColumnCount(len(TABLE_HEADERS))
        self.ui.server_table.setHorizontalHeaderLabels(TABLE_HEADERS)

    def load_servers(self):
        """从数据库加载服务器列表"""
        self.servers = database.get_servers()
        with QtCore.QSignalBlocker(self.ui.server_table):
            self.ui.server_table.clearSelection()
            self.ui.server_table.setRowCount(len(self.servers))
            for row, server in enumerate(self.servers):
                self.add_server_to_table(row, server)
        self.selected_rows = set()

    def import_server_list(self):
        """导入服务器列表"""
        try:
            file_name, _ = QtWidgets.QFileDialog.getOpenFileName(
                self, "导入列表", "", "Excel 文件 (*.xlsx);;所有文件 (*)"
            )
            if file_name:
                self.process_import_file(file_name)
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "错误", f"导入失败：{str(e)}")

    def process_import_file(self, file_name):
        """
        处理导入的Excel文件
        Args:
            file_name: Excel文件路径
        """
        try:
            counts, failures = run_task(self, "正在导入服务器列表…",
                                       lambda: self._import_rows(file_name))
            self.load_servers()
            summary = "，".join(f"{name} {count}" for name, count in counts.items())
            if failures:
                summary += "\n失败行号：" + "、".join(failures)
                QtWidgets.QMessageBox.warning(self, "导入结果", summary)
            else:
                QtWidgets.QMessageBox.information(self, "导入结果", summary)

        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "错误", f"处理Excel文件时出错：{str(e)}")

    @staticmethod
    def _import_rows(file_name):
        workbook = openpyxl.load_workbook(file_name, read_only=True)
        counts = dict.fromkeys(("新增", "更新", "跳过", "失败"), 0)
        failures = []
        try:
            rows = workbook.active.iter_rows(values_only=True)
            headers = list(next(rows, ()))
            if headers not in (TABLE_HEADERS, [h for h in TABLE_HEADERS if h != "密码"]):
                raise ValueError("表头不匹配，请使用本工具导出的服务器列表格式。")
            columns = [HEADER_TO_DB_COLUMN_MAP[header] for header in headers]
            for line, row in enumerate(rows, start=2):
                if all(value is None or value == "" for value in row):
                    counts["跳过"] += 1
                    continue
                try:
                    result = database.import_server(dict(zip(columns, row)))
                    counts[result] += 1
                except Exception as exc:
                    counts["失败"] += 1
                    failures.append(str(line))
                    logger.error(f"第 {line} 行导入失败: {exc}")
        finally:
            workbook.close()

        return counts, failures

    def export_server_list(self):
        """导出服务器列表"""
        try:
            file_name, _ = QtWidgets.QFileDialog.getSaveFileName(
                self, "导出列表", "", "Excel Files (*.xlsx);;All Files (*)"
            )
            if file_name:
                if not file_name.endswith('.xlsx'):
                    file_name += '.xlsx'
                # 处理导出逻辑
                self.process_export_file(file_name)
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "错误", f"导出失败：{str(e)}")

    def process_export_file(self, file_name):
        """处理导出Excel文件
        Args:
            file_name: Excel文件保存路径
        """
        try:
            # 创建新的Excel工作簿
            workbook = openpyxl.Workbook()
            sheet = workbook.active

            # 写入表头
            for col, header in enumerate((h for h in TABLE_HEADERS if h != "密码"), start=1):
                sheet.cell(row=1, column=col, value=header)

            # 从数据库获取所有服务器数据
            servers = database.get_servers()

            # 写入数据
            for row_idx, server in enumerate(servers, start=2):
                for col_idx, value in enumerate((*server[:6], *server[7:]), start=1):
                    sheet.cell(row=row_idx, column=col_idx, value=value)

            # 保存文件
            workbook.save(file_name)
            QtWidgets.QMessageBox.information(self, "成功", "数据导出成功！")

        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "错误", f"处理Excel文件时出错：{str(e)}")

    def add_server_to_table(self, row_position, server):
        """添加服务器到表格"""
        for col, data in enumerate(server):
            text = "••••••" if col == 6 else str(data)
            existing = self.ui.server_table.item(row_position, col)
            if existing is not None and existing.text() == text:
                continue
            item = QtWidgets.QTableWidgetItem(text)
            if col == 6 or col not in EDITABLE_COLUMNS:
                item.setFlags(item.flags() & ~QtCore.Qt.ItemIsEditable)
            self.ui.server_table.setItem(row_position, col, item)

    def refresh_saved_server(self, server_id, row=None):
        server = database.get_repository().get_list_row(server_id)
        if server is None:
            self.load_servers()
            return
        table = self.ui.server_table
        with QtCore.QSignalBlocker(table):
            if row is None:
                row = table.rowCount()
                table.insertRow(row)
                self.servers.append(server)
            else:
                self.servers[row] = server
            self.add_server_to_table(row, server)

    def add_server(self):
        dialog = AddServerDialog(self)
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_saved_server(dialog.server_id)

    def modify_server(self):
        """修改服务器信息"""
        if not self.selected_rows:
            QtWidgets.QMessageBox.warning(self, "Warning", "请先选择一个服务器条目")
            return

        if len(self.selected_rows) > 1:
            QtWidgets.QMessageBox.warning(self, "Warning", "请只选择一个服务器条目")
            return

        row = list(self.selected_rows)[0]
        server_id = int(self.ui.server_table.item(row, 0).text())
        try:
            dialog = ModifyServerDialog(server_id, parent=self)
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "无法读取服务器凭据", str(exc))
            return
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            self.refresh_saved_server(server_id, row)

    def delete_server(self):
        """删除服务器"""
        if not self.selected_rows:
            QtWidgets.QMessageBox.warning(self, "Warning", "请先选择一个服务器条目")
            return

        table = self.ui.server_table
        server_ids = [int(table.item(row, 0).text()) for row in self.selected_rows]
        confirm = QtWidgets.QMessageBox.question(
            self, "确认删除", f"确定要删除选中的 {len(server_ids)} 台服务器吗？",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No
        )
        if confirm != QtWidgets.QMessageBox.Yes:
            return
        try:
            deleted = database.delete_servers(server_ids)
        except Exception as exc:
            QtWidgets.QMessageBox.critical(self, "删除失败", str(exc))
            return
        self.load_servers()
        self.statusBar().showMessage(f"已删除 {deleted} 台服务器", 5000)

    def read_idrac_status(self):
        self.start_status_query(get_idrac_status)

    def read_ipmi_status(self):
        self.start_status_query(get_ipmi_status)

    def start_status_query(self, query, rows=None):
        """为选中的服务器分别读取凭据并启动查询线程。"""
        if self.reading_ipmi_status or self.reading_idrac_status:
            return
        table = self.ui.server_table
        if rows is None:
            rows = self.selected_rows or range(table.rowCount())
        if not rows:
            QtWidgets.QMessageBox.warning(self, "Warning", MESSAGE_SELECT_SERVER)
            return

        self.reading_ipmi_status = query == get_ipmi_status
        self.reading_idrac_status = query == get_idrac_status
        self.ui.read_idrac_status_button.setDisabled(True)
        self.ui.read_ipmi_status_button.setDisabled(True)
        self.statusBar().showMessage("正在读取服务器状态...")
        self.worker_threads = []
        for row in rows:
            server_id = int(table.item(row, 0).text())
            try:
                server = database.get_server_by_id(server_id)
                if not server or not server[6]:
                    raise ValueError("请先编辑服务器并填写密码")
                ssh_port = int(server[3] or 22) if self.reading_idrac_status else 0
                ipmi_port = int(server[4] or 623) if self.reading_ipmi_status else 0
            except Exception as exc:
                self.append_log(f"服务器 {server_id} 无法开始查询：{exc}")
                continue
            worker = ServerStatusWorker(server[2], ssh_port, ipmi_port, server[5], server[6],
                                        server_id, server[1], row, query, self)
            worker.status_ready.connect(self.update_ui_with_status)
            worker.log_message.connect(self.append_log)
            worker.error_occurred.connect(self.show_worker_error)
            worker.finished.connect(self.on_worker_finished)
            self.worker_threads.append(worker)
            worker.start()
        if not self.worker_threads:
            self.on_worker_finished()

    def show_worker_error(self, title: str, message: str):
        """在主线程中显示工作线程的错误信息"""
        QtWidgets.QMessageBox.critical(self, title, message)

    def on_worker_finished(self):
        if all(not worker.isRunning() for worker in self.worker_threads):
            self.ui.read_idrac_status_button.setDisabled(False)
            self.ui.read_ipmi_status_button.setDisabled(False)
            self.statusBar().clearMessage()
            self.reading_idrac_status = False  # 重置标志，允许再次点击读取状态按钮
            self.reading_ipmi_status = False  # 重置标志，允许再次点击读取状态按钮

    @QtCore.pyqtSlot(dict)
    def update_ui_with_status(self, status):
        server_id = status.get("server_id")
        if not server_id:
            return

        for row in range(self.ui.server_table.rowCount()):
            if int(self.ui.server_table.item(row, 0).text()) == server_id:
                if status.get("error"):
                    message = f"查询失败：{status['error']}（保留上次读数）"
                    cell = self.ui.server_table.item(row, STATUS_COL)
                    last_state = cell.data(QtCore.Qt.UserRole)
                    if last_state is None:
                        last_state = cell.text()
                        cell.setData(QtCore.Qt.UserRole, last_state)
                    cell.setText(f"查询失败（上次：{last_state}）" if last_state else "查询失败")
                    cell.setToolTip(message)
                    self.append_log(f"服务器 {server_id} {message}")
                    return
                power_state = status.get('power_state', 'Unknown')
                self.ui.server_table.setItem(row, 17, QtWidgets.QTableWidgetItem(power_state))  # 电源状态
                self.ui.server_table.setItem(row, 12, QtWidgets.QTableWidgetItem(status.get('fan_speed', 'N/A')))  # 风扇转速
                self.ui.server_table.setItem(row, 7, QtWidgets.QTableWidgetItem(status.get('brand', 'N/A')))  # 品牌
                self.ui.server_table.setItem(row, 8, QtWidgets.QTableWidgetItem(status.get('system_model', 'N/A')))  # 系统型号
                self.ui.server_table.setItem(row, 9, QtWidgets.QTableWidgetItem(datetime.now().strftime("%Y-%m-%d %H:%M:%S")))  # 获取时间
                self.ui.server_table.setItem(row, 10, QtWidgets.QTableWidgetItem(status.get('service_tag', 'N/A')))  # 服务标签

                # 获取并格式化所有温度信息，显示在同一列
                inlet_temp = status.get('inlet_temp', 'N/A')
                exhaust_temp = status.get('exhaust_temp', 'N/A')
                cpu_temp_1 = status.get('cpu_temp_1', 'N/A')
                cpu_temp_2 = status.get('cpu_temp_2', 'N/A')

                # 合并所有温度信息为一个字符串
                temperature_info = (
                    f"Inlet {inlet_temp}°C, Exhaust {exhaust_temp}°C, "
                    f"CPU1 {cpu_temp_1}°C, CPU2 {cpu_temp_2}°C"
                )
                self.ui.server_table.setItem(row, 11, QtWidgets.QTableWidgetItem(temperature_info))  # 温度信息

                self.ui.server_table.setItem(row, 13, QtWidgets.QTableWidgetItem(status.get('power_consumption', 'N/A')))  # 能耗
                self.ui.server_table.setItem(row, 14, QtWidgets.QTableWidgetItem(status.get('voltage', 'N/A')))  # 电压
                self.ui.server_table.setItem(row, 15, QtWidgets.QTableWidgetItem(status.get('firmware_version', 'N/A')))  # 固件版本
                self.ui.server_table.setItem(row, 16, QtWidgets.QTableWidgetItem(status.get('mac_address', 'N/A')))  # MAC地址
                
                # 显示 CPU 信息
                self.ui.server_table.setItem(row, 18, QtWidgets.QTableWidgetItem(status.get('cpu_info', 'N/A')))  # CPU 信息
                
                # 显示内存信息
                self.ui.server_table.setItem(row, 19, QtWidgets.QTableWidgetItem(status.get('memory_info', 'N/A')))  # 内存信息
                
                # 显示管理口IP
                self.ui.server_table.setItem(row, 20, QtWidgets.QTableWidgetItem(status.get('mgmt_ip', 'N/A')))  # 管理口IP
                
                # 显示硬盘信息
                self.ui.server_table.setItem(row, 21, QtWidgets.QTableWidgetItem(status.get('disk_info', 'N/A')))  # 硬盘信息

                self.save_status_to_db(server_id, status)
                break

    def save_status_to_db(self, server_id, status):
        # 获取并格式化所有温度信息
        inlet_temp = status.get('inlet_temp', 'N/A')
        exhaust_temp = status.get('exhaust_temp', 'N/A')
        cpu_temp_1 = status.get('cpu_temp_1', 'N/A')
        cpu_temp_2 = status.get('cpu_temp_2', 'N/A')

        # 合并所有温度信息为一个字符串
        temperature_info = (
            f"Inlet {inlet_temp}°C, Exhaust {exhaust_temp}°C, "
            f"CPU1 {cpu_temp_1}°C, CPU2 {cpu_temp_2}°C"
        )

        data = {
            'fan_speed': status.get('fan_speed', 'N/A'),
            'brand': status.get('brand', 'N/A'),
            'system_model': status.get('system_model', 'N/A'),
            'status_update_time': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'service_tag': status.get('service_tag', 'N/A'),
            'temperature': temperature_info,  # 使用合并后的温度信息字符串
            'power_consumption': status.get('power_consumption', 'N/A'),
            'voltage': status.get('voltage', 'N/A'),
            'firmware_version': status.get('firmware_version', 'N/A'),
            'mac_address': status.get('mac_address', 'N/A'),
            'power_state': status.get('power_state', 'Unknown'),
            'cpu_info': status.get('cpu_info', 'N/A'),  # 保存 CPU 信息
            'memory_info': status.get('memory_info', 'N/A'),  # 保存内存信息
            'mgmt_ip': status.get('mgmt_ip', 'N/A'),  # 保存管理口IP
            'disk_info': status.get('disk_info', 'N/A'),  # 保存硬盘信息
        }

        # 更新数据库
        database.update_server(server_id, **data)

    def append_log(self, message):
        """添加日志信息到日志视图并滚动到底部"""
        try:
            # 添加日志消息
            self.ui.log_view.append(message)
            
            # 滚动到底部
            scrollbar = self.ui.log_view.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())
            
        except Exception as e:
            logger.error(f"添加日志时出错: {e}")

    def server_password(self, row):
        """按稳定的服务器 ID 读取凭据。"""
        server_id = int(self.ui.server_table.item(row, 0).text())
        try:
            password = database.get_server_by_id(server_id)[6]
            if not password:
                raise ValueError("请先编辑服务器并填写密码")
            return password
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "无法读取凭据", str(exc))
            return None

    def show_fan_speed_dialog(self):
        """显示风扇转速对话框"""
        from gui.fan_speed_dialog import show_fan_speed_dialog_common
        show_fan_speed_dialog_common(self)

    def prepare_and_run_script(self):
        """准备并执行脚本"""
        logger.debug("prepare_and_run_script方法被调用")
        if not self.selected_rows:
            QtWidgets.QMessageBox.warning(self, "Warning", "请先选择一个服务器条目")
            return

        if len(self.selected_rows) != 1:
            QtWidgets.QMessageBox.warning(self, "Warning", "请只选择一个服务器条目")
            return

        row = list(self.selected_rows)[0]  # 获取选中的行号
        ip = self.ui.server_table.item(row, 2).text() if self.ui.server_table.item(row, 2) else ""
        ssh_port = self.ui.server_table.item(row, 3).text() if self.ui.server_table.item(row, 3) else ""
        ssh_username = self.ui.server_table.item(row, 5).text() if self.ui.server_table.item(row, 5) else ""
        ssh_password = self.server_password(row)

        # 记录调试信息，确保参数正确获取
        logger.debug(f"选中的行: {row}")
        logger.debug(f"传递的参数: IP={ip}, SSH Port={ssh_port}, Username={ssh_username}, Password=******")

        # 记录到日志视图中
        self.ui.log_view.append(f"传递的参数: IP={ip}, SSH Port={ssh_port}, Username={ssh_username}, Password=******")

        # 检查是否有缺失的参数
        if not all([ip, ssh_port, ssh_username, ssh_password]):
            self.ui.log_view.append("Error: Missing one or more required parameters.")
            return

        # 暂存参数以备脚本运行使用
        self.stored_parameters = {
            "ip": ip,
            "ssh_port": ssh_port,
            "ssh_username": ssh_username,
            "ssh_password": ssh_password,
        }
        self.show_script_menu()

    def show_script_menu(self):
        """显示可用脚本的菜单"""
        script_menu = QtWidgets.QMenu(self)
        scripts = self.load_scripts()
        for script in scripts:
            action = QtWidgets.QAction(script, self)
            action.triggered.connect(lambda checked, s=script: self.run_script_with_command(s))
            script_menu.addAction(action)
        script_menu.exec_(QtGui.QCursor.pos())

    def load_scripts(self):
        """加载脚本列表"""
        base_path = Config.get_scripts_dir_path()
        if not os.path.exists(base_path):
            return []
        return [file for file in os.listdir(base_path) if file.endswith(".py")]

    def run_script_with_command(self, script_name):
        """运行指定的脚本，并传递参数"""
        if not hasattr(self, 'stored_parameters'):
            self.ui.log_view.append("Error: No parameters stored for script execution.")
            return

        ip = self.stored_parameters['ip']
        ssh_port = self.stored_parameters['ssh_port']
        ssh_username = self.stored_parameters['ssh_username']
        ssh_password = self.stored_parameters['ssh_password']

        # 打印实际运行的命令
        command = [
            *Config.get_script_command(script_name),
            ip,
            ssh_port,
            ssh_username,
            "40"  # Fan level as an example
        ]
        logger.debug(f"实际运行的命令: {' '.join(command)}")
        self.ui.log_view.append(f"Running command: {' '.join(command)}")

        # 执行脚本
        try:
            result = subprocess.run(
                command, env=dict(os.environ, SC_SERVER_PASSWORD=ssh_password), check=True,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding='utf-8', errors='replace'
            )
            output = result.stdout
            error_output = result.stderr
        except subprocess.CalledProcessError as e:
            output = e.stdout
            error_output = e.stderr
            self.ui.log_view.append(f"Command failed with exit code {e.returncode}")

        # 显示标准输出和错误输出
        self.ui.log_view.append("Output:\n" + (output or "").replace(ssh_password, "******"))
        self.ui.log_view.append("Error Output:\n" + (error_output or "").replace(ssh_password, "******"))

    def save_table_edits(self, item):
        """保存对表格的编辑到数据库"""
        try:
            row = item.row()
            server_id = int(self.ui.server_table.item(row, 0).text())
            column = item.column()

            column_map = {
                1: 'hostname',
                2: 'ip_address',
                3: 'ssh_port',
                4: 'ipmi_port',
                5: 'username'
            }
            field_name = column_map.get(column)

            if field_name:
                new_value = item.text()

                try:
                    if field_name in ['ssh_port', 'ipmi_port']:
                        new_value = str(int(new_value))
                except ValueError:
                    original_value = database.get_server_by_id(server_id)[column]
                    self.ui.server_table.blockSignals(True)
                    self.ui.server_table.setItem(row, column, QtWidgets.QTableWidgetItem(str(original_value)))
                    self.ui.server_table.blockSignals(False)
                    return

                try:
                    # 更新数据库
                    database.update_server(server_id, **{field_name: new_value})
                    
                    # 更新内存中的服务器列表
                    for i, server in enumerate(self.servers):
                        if server[0] == server_id:  # 找到匹配的服务器
                            # 创建服务器的可变列表
                            server_list = list(server)
                            # 更新对应的字段
                            server_list[column] = new_value
                            # 将更新后的列表转回元组并更新servers列表
                            self.servers[i] = tuple(server_list)
                            break
                    
                except Exception as e:
                    logger.error(f"更新服务器失败: {e}")
                    original_value = database.get_server_by_id(server_id)[column]
                    self.ui.server_table.blockSignals(True)
                    self.ui.server_table.setItem(row, column, QtWidgets.QTableWidgetItem(str(original_value)))
                    self.ui.server_table.blockSignals(False)
                    
        except Exception as e:
            logger.error(f"保存表格编辑时出错: {e}")

    @handle_ui_operation("设置菜单信号")
    def setup_menu_signals(self):
        """设置菜单栏信号连接"""
        try:
            logger.debug("开始设置菜单信号连接")
            
            # 帮助菜单
            self.ui.update_action.triggered.connect(self.show_update_dialog)
            logger.debug("连接update_action信号")
            
            # IPMI管理菜单
            self.ui.ipmi_power_action.triggered.connect(self.handle_ipmi_power)
            logger.debug("连接ipmi_power_action信号")
            
            # SSH管理菜单
            self.ui.huawei_fan_action.triggered.connect(self.handle_huawei_fan)
            logger.debug("连接SSH操作信号")
            
            logger.info("菜单信号连接成功")
        except Exception as e:
            logger.error(f"设置菜单信号时出错: {e}")
            raise ApplicationError(f"设置菜单信号失败: {str(e)}", "菜单初始化", e)

    def handle_ipmi_power(self):
        """处理IPMI电源操作"""
        if self.power_worker is not None:
            return
        if not self.selected_rows:
            QtWidgets.QMessageBox.warning(self, "Warning", "请先选择一个服务器条目")
            return

        if len(self.selected_rows) > 1:
            QtWidgets.QMessageBox.warning(self, "Warning", "一次只能操作一台服务器")
            return

        try:
            # 获取选中服务器的信息
            row = list(self.selected_rows)[0]
            hostname = self.ui.server_table.item(row, 1).text()
            service_tag = self.ui.server_table.item(row, 10).text()
            ip = self.ui.server_table.item(row, 2).text()
            ipmi_port = self.ui.server_table.item(row, 4).text()
            username = self.ui.server_table.item(row, 5).text()
            password = self.server_password(row)
            if not password:
                return

            # 创建自定义对话框
            dialog = QtWidgets.QDialog(self)
            dialog.setWindowTitle("IPMI电源操作")
            dialog.setMinimumWidth(300)
            dialog.setWindowModality(QtCore.Qt.ApplicationModal)
            
            # 创建垂直布局
            layout = QtWidgets.QVBoxLayout()
            
            # 添加服务器信息标签，将"SN"改为"服务标签"
            info_label = QtWidgets.QLabel(f"选中的服务器:\n主机名: {hostname}\n服务标签: {service_tag}")
            layout.addWidget(info_label)
            
            # 添加分隔线
            line = QtWidgets.QFrame()
            line.setFrameShape(QtWidgets.QFrame.HLine)
            line.setFrameShadow(QtWidgets.QFrame.Sunken)
            layout.addWidget(line)
            
            # 添加操作选择组合框
            layout.addWidget(QtWidgets.QLabel("请选择电源操作:"))
            combo_box = QtWidgets.QComboBox()
            combo_box.addItems(["开机", "关机", "重置"])
            layout.addWidget(combo_box)
            
            # 添加按钮布局
            button_box = QtWidgets.QDialogButtonBox(
                QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
            )
            button_box.accepted.connect(dialog.accept)
            button_box.rejected.connect(dialog.reject)
            layout.addWidget(button_box)
            
            dialog.setLayout(layout)
            
            if dialog.exec_() != QtWidgets.QDialog.Accepted:
                return

            # 获取选择的操作
            action_map = {
                "开机": "on",
                "关机": "off",
                "重置": "reset"
            }
            action = action_map[combo_box.currentText()]

            server_id = int(self.ui.server_table.item(row, 0).text())
            parameters = dict(ip=ip, ipmi_port=int(ipmi_port or 623), username=username,
                              password=password, action=action, brand=self.ui.server_table.item(row, 7).text())
            label = combo_box.currentText()
            worker = PowerWorker(server_id, hostname, label, parameters, self)
            worker.finished.connect(self.on_power_finished)
            self.power_worker = worker
            self.ui.ipmi_power_action.setEnabled(False)
            self.append_log(f"开始执行{label}操作：{hostname} ({ip})")
            self.statusBar().showMessage(f"正在对 {hostname} 执行{label}，等待设备响应…")
            worker.start()

        except Exception as e:
            error_msg = f"准备执行IPMI电源操作时出错：{str(e)}"
            self.append_log(error_msg)
            QtWidgets.QMessageBox.critical(self, "错误", error_msg)

    @QtCore.pyqtSlot()
    def on_power_finished(self):
        """显示后台结果，按原服务器 ID 发起状态回读。"""
        worker = self.power_worker
        self.power_worker = None
        self.ui.ipmi_power_action.setEnabled(True)
        self.statusBar().clearMessage()
        message = f"{worker.hostname} · {worker.action_label}：{worker.message}"
        self.append_log(message)
        worker.deleteLater()
        if not worker.success:
            QtWidgets.QMessageBox.warning(self, "电源操作未完成", message)
            return
        if not (self.reading_ipmi_status or self.reading_idrac_status):
            table = self.ui.server_table
            for row in range(table.rowCount()):
                if int(table.item(row, 0).text()) == worker.server_id:
                    self.start_status_query(get_ipmi_status, [row])
                    break
        QtWidgets.QMessageBox.information(self, "电源操作结果", message)

    def handle_huawei_fan(self):
        """处理华为服务器SSH风扇转速设置"""
        if self.fan_process is not None:
            return
        if len(self.selected_rows) > 1:
            QtWidgets.QMessageBox.warning(self, "选择服务器", "一次只能调整一台服务器的风扇。")
            return
        if not self.selected_rows:
            QtWidgets.QMessageBox.warning(self, "Warning", "请先选择一个服务器条目")
            return

        try:
            row = list(self.selected_rows)[0]
            ip = self.ui.server_table.item(row, 2).text()

            try:
                ssh_port = int(self.ui.server_table.item(row, 3).text() or 22)
            except ValueError:
                QtWidgets.QMessageBox.warning(self, "Warning", "SSH端口必须是有效数字")
                return

            username = self.ui.server_table.item(row, 5).text()
            password = self.server_password(row)
            if not password:
                return

            # 创建风扇速度输入对话框
            speed, ok = QtWidgets.QInputDialog.getInt(
                self,
                "设置风扇转速",
                "请输入风扇转速百分比 (20-100):",
                40, 20, 100, 1
            )

            if ok:
                self.append_log(f"准备连接服务器...")
                self.append_log(f"IP: {ip}, 端口: {ssh_port}, 用户名: {username}, 设置风扇速度: {speed}%")
                
                # 确保脚本路径正确
                script_name = "huawei_server_set_FAN_level.py"
                command = [
                    *Config.get_script_command(script_name),
                    str(ip),
                    str(ssh_port),
                    str(username),
                    str(speed)
                ]

                process = QtCore.QProcess(self)
                env = QtCore.QProcessEnvironment.systemEnvironment()
                env.insert("SC_SERVER_PASSWORD", password)
                env.insert("PYTHONIOENCODING", "utf-8")
                env.insert("PYTHONUNBUFFERED", "1")
                process.setProcessEnvironment(env)
                process.setProcessChannelMode(QtCore.QProcess.MergedChannels)

                def read_output():
                    while process.canReadLine():
                        line = bytes(process.readLine()).decode("utf-8", errors="replace")
                        self.append_log(line.rstrip().replace(password, "******"))

                def complete(success, message):
                    if self.fan_process is not process:
                        return
                    read_output()
                    tail = bytes(process.readAllStandardOutput()).decode("utf-8", errors="replace")
                    if tail:
                        self.append_log(tail.replace(password, "******"))
                    self.fan_process = None
                    self.ui.huawei_fan_action.setEnabled(True)
                    process.deleteLater()
                    self.append_log(message)
                    notify = QtWidgets.QMessageBox.information if success else QtWidgets.QMessageBox.warning
                    notify(self, "华为风扇操作结果", message)

                def finished(code, status):
                    success = status == QtCore.QProcess.NormalExit and code == 0
                    message = "脚本执行完成" if success else f"脚本未完成（退出码 {code}），请查看日志"
                    complete(success, f"{ip}：{message}")

                def process_error(error):
                    if error == QtCore.QProcess.FailedToStart:
                        complete(False, f"{ip}：无法启动脚本，{process.errorString()}")

                process.readyReadStandardOutput.connect(read_output)
                process.errorOccurred.connect(process_error)
                process.finished.connect(finished)
                self.fan_process = process
                self.ui.huawei_fan_action.setEnabled(False)
                process.start(command[0], command[1:])

        except Exception as e:
            error_msg = f"准备执行华为风扇设置脚本时出错：{e}"
            self.append_log(error_msg)
            QtWidgets.QMessageBox.critical(self, "错误", error_msg)

    def setup_button_signals(self):
        """设置按钮信号连接"""
        self.ui.add_button.clicked.connect(self.add_server)
        self.ui.modify_button.clicked.connect(self.modify_server)
        self.ui.delete_button.clicked.connect(self.delete_server)
        self.ui.refresh_button.clicked.connect(self.load_servers)
        self.ui.read_idrac_status_button.clicked.connect(self.read_idrac_status)
        self.ui.read_ipmi_status_button.clicked.connect(self.read_ipmi_status)
        self.ui.fan_speed_button.clicked.connect(self.show_fan_speed_dialog)
        self.ui.import_button.clicked.connect(self.import_servers)  # 使用正确的方法名
        self.ui.export_button.clicked.connect(self.export_server_list)

    def import_servers(self):
        """导入服务器列表"""
        try:
            file_name, _ = QtWidgets.QFileDialog.getOpenFileName(
                self, "导入列表", "", "Excel 文件 (*.xlsx);;所有文件 (*)"
            )
            if file_name:
                self.process_import_file(file_name)
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "错误", f"导入失败：{str(e)}")

    def export_servers(self):
        """导出服务器列表"""
        self.export_server_list()

    def handle_import(self, file_name):
        """使用统一的服务器匹配和统计规则。"""
        self.process_import_file(file_name)

    def handle_export(self, file_name):
        """复用默认的无密码导出。"""
        self.process_export_file(file_name)

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())

