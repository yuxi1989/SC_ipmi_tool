from PyQt5 import QtWidgets
from gui.add_server import UiAddServerDialog
from gui.background import run_task
import models.database as database

class AddServerDialog(QtWidgets.QDialog, UiAddServerDialog):
    def __init__(self, parent=None):
        super(AddServerDialog, self).__init__(parent)
        self.setup_ui(self)
        self.button_box.accepted.connect(self.save_server)
        self.button_box.rejected.connect(self.reject)

    def save_server(self):
        # 获取用户输入
        hostname = self.hostname_edit.text().strip()
        ip_address = self.ip_edit.text().strip()
        ssh_port = self.ssh_port_edit.text().strip()
        ipmi_port = self.ipmi_port_edit.text().strip()
        username = self.username_edit.text().strip()
        password = self.password_edit.text().strip()
        
        # 检查必填字段
        if not hostname or not ip_address or not username or not password:
            QtWidgets.QMessageBox.warning(self, "输入错误", "请填写所有必填字段。")
            return

        # 添加服务器数据，默认值设置为空字符串或其他默认值
        server_data = {
            'hostname': hostname,
            'ip_address': ip_address,
            'ssh_port': ssh_port if ssh_port else "",  # 默认值为空字符串
            'ipmi_port': ipmi_port if ipmi_port else "",  # 默认值为空字符串
            'username': username,
            'password': password,
            'brand': "",  # 添加所有需要的默认字段
            'system_model': "",
            'status_update_time': "",
            'service_tag': "",
            'temperature': "",
            'fan_speed': "",
            'power_consumption': "",
            'voltage': "",
            'firmware_version': "",
            'mac_address': "",
            'power_state': "",
            'cpu_info': "",
            'memory_info': "",
            'mgmt_ip': "",
            'disk_info': "",
        }

        # 保存到数据库
        try:
            self.server_id = run_task(self, "正在保存服务器…", lambda: database.add_server(**server_data))
            QtWidgets.QMessageBox.information(self, "成功", "服务器已添加。")
            self.accept()  # 关闭对话框
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "数据库错误", f"无法添加服务器: {e}")