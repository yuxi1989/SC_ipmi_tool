from PyQt5 import QtCore, QtGui, QtWidgets

class UiAddServerDialog(object):
    def setup_ui(self, dialog):
        dialog.setObjectName("Dialog")
        dialog.resize(400, 300)
        self.form_layout = QtWidgets.QFormLayout(dialog)
        self.form_layout.setObjectName("formLayout")

        self.hostname_label = QtWidgets.QLabel(dialog)
        self.hostname_label.setObjectName("hostname_label")
        self.form_layout.setWidget(0, QtWidgets.QFormLayout.LabelRole, self.hostname_label)
        self.hostname_edit = QtWidgets.QLineEdit(dialog)
        self.hostname_edit.setObjectName("hostname_edit")
        self.form_layout.setWidget(0, QtWidgets.QFormLayout.FieldRole, self.hostname_edit)

        self.ip_label = QtWidgets.QLabel(dialog)
        self.ip_label.setObjectName("ip_label")
        self.form_layout.setWidget(1, QtWidgets.QFormLayout.LabelRole, self.ip_label)
        self.ip_edit = QtWidgets.QLineEdit(dialog)
        self.ip_edit.setObjectName("ip_edit")
        self.form_layout.setWidget(1, QtWidgets.QFormLayout.FieldRole, self.ip_edit)

        self.ssh_port_label = QtWidgets.QLabel(dialog)
        self.ssh_port_label.setObjectName("ssh_port_label")
        self.form_layout.setWidget(2, QtWidgets.QFormLayout.LabelRole, self.ssh_port_label)
        self.ssh_port_edit = QtWidgets.QLineEdit(dialog)
        self.ssh_port_edit.setText("22")
        self.ssh_port_edit.setObjectName("ssh_port_edit")
        self.form_layout.setWidget(2, QtWidgets.QFormLayout.FieldRole, self.ssh_port_edit)

        self.ipmi_port_label = QtWidgets.QLabel(dialog)
        self.ipmi_port_label.setObjectName("ipmi_port_label")
        self.form_layout.setWidget(3, QtWidgets.QFormLayout.LabelRole, self.ipmi_port_label)
        self.ipmi_port_edit = QtWidgets.QLineEdit(dialog)
        self.ipmi_port_edit.setText("623")
        self.ipmi_port_edit.setObjectName("ipmi_port_edit")
        self.form_layout.setWidget(3, QtWidgets.QFormLayout.FieldRole, self.ipmi_port_edit)

        self.username_label = QtWidgets.QLabel(dialog)
        self.username_label.setObjectName("username_label")
        self.form_layout.setWidget(4, QtWidgets.QFormLayout.LabelRole, self.username_label)
        self.username_edit = QtWidgets.QLineEdit(dialog)
        self.username_edit.setObjectName("username_edit")
        self.form_layout.setWidget(4, QtWidgets.QFormLayout.FieldRole, self.username_edit)

        self.password_label = QtWidgets.QLabel(dialog)
        self.password_label.setObjectName("password_label")
        self.form_layout.setWidget(5, QtWidgets.QFormLayout.LabelRole, self.password_label)
        self.password_edit = QtWidgets.QLineEdit(dialog)
        self.password_edit.setObjectName("password_edit")
        self.password_edit.setEchoMode(QtWidgets.QLineEdit.Password)
        self.form_layout.setWidget(5, QtWidgets.QFormLayout.FieldRole, self.password_edit)

        self.button_box = QtWidgets.QDialogButtonBox(dialog)
        self.button_box.setOrientation(QtCore.Qt.Horizontal)
        self.button_box.setStandardButtons(QtWidgets.QDialogButtonBox.Cancel | QtWidgets.QDialogButtonBox.Ok)
        self.button_box.setObjectName("button_box")
        self.form_layout.setWidget(6, QtWidgets.QFormLayout.SpanningRole, self.button_box)

        self.retranslate_ui(dialog)
        QtCore.QMetaObject.connectSlotsByName(dialog)

    def retranslate_ui(self, dialog):
        _translate = QtCore.QCoreApplication.translate
        dialog.setWindowTitle(_translate("Dialog", "添加服务器"))
        self.hostname_label.setText(_translate("Dialog", "主机名"))
        self.ip_label.setText(_translate("Dialog", "IP 地址"))
        self.ssh_port_label.setText(_translate("Dialog", "SSH 端口"))
        self.ipmi_port_label.setText(_translate("Dialog", "IPMI 端口"))
        self.username_label.setText(_translate("Dialog", "用户名"))
        self.password_label.setText(_translate("Dialog", "密码"))