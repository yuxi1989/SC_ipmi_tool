from PyQt5 import QtWidgets, QtCore
from gui.background import run_task
from models import database

class ModifyServerDialog(QtWidgets.QDialog):
    def __init__(self, server_id, parent=None):
        super(ModifyServerDialog, self).__init__(parent)
        self.server_id = server_id
        self.setup_ui()
        self.load_server_data()

    def setup_ui(self):
        self.setWindowTitle("修改服务器")

        # 布局和控件
        layout = QtWidgets.QVBoxLayout()

        self.hostname_label = QtWidgets.QLabel("主机名:")
        self.hostname_input = QtWidgets.QLineEdit()
        layout.addWidget(self.hostname_label)
        layout.addWidget(self.hostname_input)

        self.ip_label = QtWidgets.QLabel("IP 地址:")
        self.ip_input = QtWidgets.QLineEdit()
        layout.addWidget(self.ip_label)
        layout.addWidget(self.ip_input)

        self.ssh_port_label = QtWidgets.QLabel("SSH 端口:")
        self.ssh_port_input = QtWidgets.QLineEdit()
        layout.addWidget(self.ssh_port_label)
        layout.addWidget(self.ssh_port_input)

        self.ipmi_port_label = QtWidgets.QLabel("IPMI 端口:")
        self.ipmi_port_input = QtWidgets.QLineEdit()
        layout.addWidget(self.ipmi_port_label)
        layout.addWidget(self.ipmi_port_input)

        self.username_label = QtWidgets.QLabel("用户名:")
        self.username_input = QtWidgets.QLineEdit()
        layout.addWidget(self.username_label)
        layout.addWidget(self.username_input)

        self.password_label = QtWidgets.QLabel("密码:")
        self.password_input = QtWidgets.QLineEdit()
        self.password_input.setEchoMode(QtWidgets.QLineEdit.Password)
        layout.addWidget(self.password_label)
        layout.addWidget(self.password_input)

        # 添加确认和取消按钮
        self.buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel,
            QtCore.Qt.Horizontal,
            self
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        self.setLayout(layout)

    def load_server_data(self):
        # 从数据库加载服务器数据
        server = run_task(self.parent() or self, "正在读取服务器…", lambda: database.get_server_by_id(self.server_id))
        if server:
            self.hostname_input.setText(server[1])
            self.ip_input.setText(server[2])
            self.ssh_port_input.setText(server[3])
            self.ipmi_port_input.setText(server[4])
            self.username_input.setText(server[5])
            self.password_input.setText(server[6])
            self.password_input.setModified(False)

    def accept(self):
        # 更新数据库中的服务器数据
        hostname = self.hostname_input.text()
        ip_address = self.ip_input.text()
        ssh_port = self.ssh_port_input.text()
        ipmi_port = self.ipmi_port_input.text()
        username = self.username_input.text()
        password = self.password_input.text()

        if hostname and ip_address and username:
            try:
                changes = dict(
                    hostname=hostname,
                    ip_address=ip_address,
                    ssh_port=ssh_port,
                    ipmi_port=ipmi_port,
                    username=username,
                )
                if self.password_input.isModified():
                    changes["password"] = password
                run_task(self, "正在保存修改…", lambda: database.update_server(self.server_id, **changes))
            except Exception as exc:
                QtWidgets.QMessageBox.critical(self, "保存失败", str(exc))
                return
            super(ModifyServerDialog, self).accept()
        else:
            QtWidgets.QMessageBox.warning(self, "Warning", "请填写所有字段")