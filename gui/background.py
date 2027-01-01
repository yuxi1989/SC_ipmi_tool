"""让模态数据操作在后台运行，同时保持 Qt 事件循环响应。"""
from PyQt5 import QtCore, QtWidgets


class _Task(QtCore.QThread):
    def __init__(self, operation):
        super().__init__()
        self.operation = operation
        self.error = None
        self.result = None

    def run(self):
        try:
            self.result = self.operation()
        except Exception as exc:
            self.error = exc


def run_task(parent, label, operation):
    dialog = QtWidgets.QProgressDialog(label, "", 0, 0, parent)
    dialog.setWindowTitle("服务器管理")
    dialog.setCancelButton(None)
    dialog.setWindowModality(QtCore.Qt.ApplicationModal)
    dialog.setMinimumDuration(250)
    dialog.setValue(0)
    loop = QtCore.QEventLoop()
    task = _Task(operation)
    task.finished.connect(loop.quit)
    parent.setEnabled(False)
    try:
        task.start()
        loop.exec_()
        task.wait()
    finally:
        dialog.close()
        parent.setEnabled(True)
    if task.error is not None:
        raise task.error
    return task.result
