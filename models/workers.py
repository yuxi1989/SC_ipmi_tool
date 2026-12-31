from PyQt5 import QtCore
from models.idrac import get_idrac_status
from models.ipmi import get_ipmi_status

class ServerStatusWorker(QtCore.QThread):
    status_ready = QtCore.pyqtSignal(dict)
    log_message = QtCore.pyqtSignal(str)  # 用于发送日志消息
    error_occurred = QtCore.pyqtSignal(str, str)  # 用于发送错误信息 (标题, 消息)

    def __init__(self, ip, ssh_port, ipmi_port, username, password, server_id, hostname, row, status_function=None, logger=None, parent=None):
        super(ServerStatusWorker, self).__init__(parent)
        self.ip = ip
        self.ssh_port = ssh_port
        self.ipmi_port = ipmi_port
        self.username = username
        self.password = password
        self.server_id = server_id
        self.hostname = hostname
        self.row = row
        self.status_function = status_function or get_idrac_status
        self.logger = logger

    def run(self):
        """执行状态查询任务"""
        self.log(f"开始查询服务器状态: ID({self.server_id}) ({self.hostname})")
        
        try:
            # 根据选择的状态函数获取服务器状态
            if self.status_function == get_ipmi_status:
                status = self.status_function(self.ip, self.ipmi_port, self.username, self.password, self.server_id, self.hostname, self)
            else:
                status = self.status_function(self.ip, self.ssh_port, self.username, self.password, self.server_id, self.hostname, self)

            # 检查状态是否为有效字典
            if status is None or not isinstance(status, dict):
                raise ValueError(f"状态查询函数返回了无效的结果: {type(status)}")

            # 检查是否有错误状态
            if "error" in status:
                self.log(f"服务器 ID({self.server_id}) ({self.hostname}) 状态查询完成但有错误: {status.get('error', '未知错误')}")
            else:
                self.log(f"服务器 ID({self.server_id}) ({self.hostname}) 的状态已成功获取: 获取时间已更新为 {QtCore.QDateTime.currentDateTime().toString('yyyy-MM-dd HH:mm:ss')}")
            
            # 总是发送状态，无论是否有错误
            self.status_ready.emit(status)
        
        except Exception as e:
            # 处理意外的异常情况（理论上不应该发生，因为状态函数已经处理了所有异常）
            error_message = f"工作线程异常: ID({self.server_id}) ({self.hostname}), 错误: {str(e)}"
            self.log(error_message)
            
            # 发送错误信号到主线程
            self.error_occurred.emit(
                "工作线程异常", 
                f"服务器 {self.hostname}({self.ip}) 工作线程发生异常：\n{str(e)}"
            )
            
            # 发送备用错误状态
            error_status = {
                "server_id": self.server_id,
                "error": str(e),
                "power_state": "查询失败",
                "brand": "Unknown",
                "firmware_version": "N/A",
                "mac_address": "N/A",
                "system_model": "N/A",
                "service_tag": "N/A",
                "inlet_temp": "N/A",
                "exhaust_temp": "N/A",
                "cpu_temp_1": "N/A",
                "cpu_temp_2": "N/A",
                "fan_speed": "N/A",
                "voltage": "N/A",
                "mgmt_ip": "N/A",
            }
            self.status_ready.emit(error_status)

    def log(self, message):
        """用于在IPMI命令执行过程中发送日志"""
        print(message)  # 打印到控制台
        self.log_message.emit(message)  # 发送日志消息信号


class PowerWorker(QtCore.QThread):
    """在后台执行一次电源操作，结束后由主线程显示结果。"""

    def __init__(self, server_id, hostname, action_label, parameters, parent):
        super().__init__(parent)
        self.server_id = server_id
        self.hostname = hostname
        self.action_label = action_label
        self.parameters = parameters

    def run(self):
        try:
            from models.power_control import power_controller
            self.success, self.message = power_controller.control_power(**self.parameters)
        except Exception as exc:
            self.success, self.message = False, str(exc)
        finally:
            self.parameters.clear()
