from PyQt5 import QtWidgets
from controllers.fan_control import set_fan_speed_via_ipmi, MIN_FAN_SPEED, DEFAULT_FAN_SPEED, MAX_FAN_SPEED

class FanSpeedDialog(QtWidgets.QDialog):
    def __init__(self, ip, ipmi_port, username, password, parent=None):
        super(FanSpeedDialog, self).__init__(parent)
        self.setWindowTitle("设置风扇转速")
        self.ip = ip
        self.ipmi_port = int(ipmi_port)
        self.username = username
        self.password = password

        self.setFixedSize(300, 150)

        self.layout = QtWidgets.QVBoxLayout(self)
        self.input_label = QtWidgets.QLabel(f"请输入风扇转速百分比 ({MIN_FAN_SPEED}-{MAX_FAN_SPEED}):", self)
        self.layout.addWidget(self.input_label)

        self.spin_box = QtWidgets.QSpinBox()
        self.spin_box.setRange(MIN_FAN_SPEED, MAX_FAN_SPEED)
        self.spin_box.setValue(DEFAULT_FAN_SPEED)
        self.layout.addWidget(self.spin_box)

        button_layout = QtWidgets.QHBoxLayout()
        
        self.submit_button = QtWidgets.QPushButton("提交", self)
        self.submit_button.clicked.connect(self.on_submit)
        button_layout.addWidget(self.submit_button)
        
        self.cancel_button = QtWidgets.QPushButton("取消", self)
        self.cancel_button.clicked.connect(self.reject)
        button_layout.addWidget(self.cancel_button)
        
        self.layout.addLayout(button_layout)

    def on_submit(self):
        fan_speed_percent = self.spin_box.value()
        set_fan_speed_via_ipmi(self.parent(), self.ip, self.ipmi_port, self.username, self.password, fan_speed_percent)
        self.close()

def show_fan_speed_dialog_common(main_window):
    selected_items = main_window.ui.server_table.selectedItems()
    if not selected_items:
        QtWidgets.QMessageBox.warning(main_window, "Warning", "请先选择一个服务器条目")
        return

    if len({item.row() for item in selected_items}) != 1:
        QtWidgets.QMessageBox.warning(main_window, "选择服务器", "一次只能调整一台服务器的风扇。")
        return
    row = selected_items[0].row()
    ip = main_window.ui.server_table.item(row, 2).text()
    ipmi_port = main_window.ui.server_table.item(row, 4).text() or 623
    username = main_window.ui.server_table.item(row, 5).text()
    password = main_window.server_password(row)

    if not password:
        return

    fan_speed_dialog = FanSpeedDialog(ip, ipmi_port, username, password, main_window)
    fan_speed_dialog.exec_()