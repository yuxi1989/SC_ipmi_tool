from PyQt5 import QtCore, QtGui, QtWidgets

class UiDeleteServerDialog(object):
    def setup_ui(self, dialog):
        dialog.setObjectName("Dialog")
        dialog.resize(400, 200)
        self.vertical_layout = QtWidgets.QVBoxLayout(dialog)
        self.vertical_layout.setObjectName("vertical_layout")

        self.label = QtWidgets.QLabel(dialog)
        self.label.setObjectName("label")
        self.vertical_layout.addWidget(self.label)

        self.button_box = QtWidgets.QDialogButtonBox(dialog)
        self.button_box.setOrientation(QtCore.Qt.Horizontal)
        self.button_box.setStandardButtons(QtWidgets.QDialogButtonBox.Cancel | QtWidgets.QDialogButtonBox.Ok)
        self.button_box.setObjectName("button_box")
        self.vertical_layout.addWidget(self.button_box)

        self.retranslate_ui(dialog)
        QtCore.QMetaObject.connectSlotsByName(dialog)

    def retranslate_ui(self, dialog):
        _translate = QtCore.QCoreApplication.translate
        dialog.setWindowTitle(_translate("Dialog", "删除服务器"))
        self.label.setText(_translate("Dialog", "您确定要删除该服务器吗？"))