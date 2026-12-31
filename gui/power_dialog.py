from PyQt5 import QtWidgets, QtCore, QtGui
import os

class PowerDialog(QtWidgets.QDialog):
    """IPMI电源操作对话框"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setup_ui()
        self.power_action = None

    def setup_ui(self):
        """设置对话框界面"""
        self.setWindowTitle("IPMI电源操作")
        self.setFixedSize(400, 200)

        # 创建垂直布局
        layout = QtWidgets.QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(20, 20, 20, 20)

        # 显示选中的服务器信息
        self.info_label = QtWidgets.QLabel()
        self.info_label.setWordWrap(True)
        layout.addWidget(self.info_label)

        # 创建按钮布局
        button_layout = QtWidgets.QHBoxLayout()
        button_layout.setSpacing(20)
        button_layout.setAlignment(QtCore.Qt.AlignCenter)  # 设置按钮居中对齐

        # 获取资源目录路径
        resources_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'resources')

        # 开机按钮
        # 开机按钮
        self.power_on_button = QtWidgets.QPushButton()
        self.power_on_button.setIcon(QtGui.QIcon(os.path.join(resources_dir, 'power_on.svg')))
        self.power_on_button.setIconSize(QtCore.QSize(48, 48))
        self.power_on_button.setFixedSize(80, 80)
        self.power_on_button.setToolTip("开机")
        self.power_on_button.setStyleSheet("""
            QPushButton {
                border: 2px solid #4CAF50;
                border-radius: 10px;
                background-color: #E8F5E9;
            }
            QPushButton:hover {
                background-color: #C8E6C9;
            }
            QPushButton:pressed {
                background-color: #A5D6A7;
            }
        """)
        self.power_on_button.clicked.connect(lambda: self.on_power_action("on"))
        button_layout.addWidget(self.power_on_button)

        # 关机按钮
        # 关机按钮
        self.power_off_button = QtWidgets.QPushButton()
        self.power_off_button.setIcon(QtGui.QIcon(os.path.join(resources_dir, 'power_off.svg')))
        self.power_off_button.setIconSize(QtCore.QSize(48, 48))
        self.power_off_button.setFixedSize(80, 80)
        self.power_off_button.setToolTip("关机")
        self.power_off_button.setStyleSheet("""
            QPushButton {
                border: 2px solid #F44336;
                border-radius: 10px;
                background-color: #FFEBEE;
            }
            QPushButton:hover {
                background-color: #FFCDD2;
            }
            QPushButton:pressed {
                background-color: #EF9A9A;
            }
        """)
        self.power_off_button.clicked.connect(lambda: self.on_power_action("off"))
        button_layout.addWidget(self.power_off_button)

        # 重置按钮
        # 重置按钮
        self.power_reset_button = QtWidgets.QPushButton()
        self.power_reset_button.setIcon(QtGui.QIcon(os.path.join(resources_dir, 'power_reset.svg')))
        self.power_reset_button.setIconSize(QtCore.QSize(48, 48))
        self.power_reset_button.setFixedSize(80, 80)
        self.power_reset_button.setToolTip("重置")
        self.power_reset_button.setStyleSheet("""
            QPushButton {
                border: 2px solid #2196F3;
                border-radius: 10px;
                background-color: #E3F2FD;
            }
            QPushButton:hover {
                background-color: #BBDEFB;
            }
            QPushButton:pressed {
                background-color: #90CAF9;
            }
        """)
        self.power_reset_button.clicked.connect(lambda: self.on_power_action("reset"))
        button_layout.addWidget(self.power_reset_button)

        layout.addLayout(button_layout)

        # 添加取消按钮
        self.cancel_button = QtWidgets.QPushButton("取消")
        self.cancel_button.setStyleSheet("""
            QPushButton {
                border: 2px solid #9E9E9E;
                border-radius: 5px;
                padding: 5px 15px;
                background-color: #F5F5F5;
            }
            QPushButton:hover {
                background-color: #EEEEEE;
            }
            QPushButton:pressed {
                background-color: #E0E0E0;
            }
        """)
        self.cancel_button.clicked.connect(self.reject)
        layout.addWidget(self.cancel_button)

    def set_server_info(self, hostname, tag):
        """设置服务器信息"""
        self.info_label.setText(f"选中的服务器:\n主机名: {hostname}\n服务标签: {tag}")

    def on_power_action(self, action):
        """处理电源操作按钮点击事件"""
        self.power_action = action
        self.accept()

    def get_power_action(self):
        """获取选择的电源操作"""
        return self.power_action