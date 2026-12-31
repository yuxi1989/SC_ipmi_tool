from PyQt5 import QtWidgets, QtCore
from models import database

class DeleteServerDialog(QtWidgets.QDialog):
    def __init__(self, server_id, parent=None):
        super(DeleteServerDialog, self).__init__(parent)
        self.server_id = server_id
        self.setup_ui()

    def setup_ui(self):
        self.setWindowTitle("删除服务器")

        layout = QtWidgets.QVBoxLayout()
        self.label = QtWidgets.QLabel("确认删除服务器吗？")
        layout.addWidget(self.label)

        self.buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel,
            QtCore.Qt.Horizontal,
            self
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        self.setLayout(layout)

    def accept(self):
        database.delete_server(self.server_id)
        super(DeleteServerDialog, self).accept()