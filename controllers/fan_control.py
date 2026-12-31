import subprocess
from PyQt5 import QtWidgets
import os
import platform
from models.config import Config

# 全局系统类型判断
IS_WINDOWS = platform.system() == "Windows"
IS_MACOS = platform.system() == "Darwin"

# 风扇速度设置
MIN_FAN_SPEED = 15  # 最低风扇速度
DEFAULT_FAN_SPEED = 30  # 默认风扇速度
MAX_FAN_SPEED = 100  # 最高风扇速度

def set_fan_speed_via_ipmi(parent, ip, ipmi_port, username, password, fan_speed_percent):
    """通过IPMI设置风扇转速"""
    try:
        # 参数验证
        if not all([ip, ipmi_port, username, password]):
            raise ValueError("缺少必要的参数")
        if not isinstance(ipmi_port, int):
            ipmi_port = int(ipmi_port)
            
        if not MIN_FAN_SPEED <= fan_speed_percent <= MAX_FAN_SPEED:
            raise ValueError(f"风扇速度必须在 {MIN_FAN_SPEED} 和 {MAX_FAN_SPEED} 之间")

        # 构建基础命令部分
        base_command = [
            Config.get_ipmitool_path(),
            "-I", "lanplus",
            "-H", ip,
            "-p", str(ipmi_port),
            "-U", username,
            "-E",
        ]

        # 创建 startupinfo 对象（仅在 Windows 下使用）
        startupinfo = None
        if IS_WINDOWS:
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE

        # 1. 首先设置为手动模式
        manual_mode_command = base_command + ["raw", "0x30", "0x30", "0x01", "0x00"]
        print(f"Setting fan control to manual mode: {' '.join(manual_mode_command)}")
        
        result = subprocess.run(
            manual_mode_command,
            check=True, env=dict(os.environ, IPMI_PASSWORD=password),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            startupinfo=startupinfo,  # 添加 startupinfo
            creationflags=subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0  # 添加 creationflags
        )

        # 检查手动模式设置结果
        if result.stderr:
            raise subprocess.CalledProcessError(1, manual_mode_command, result.stderr)

        # 2. 设置风扇速度
        speed_command = base_command + ["raw", "0x30", "0x30", "0x02", "0xff", hex(fan_speed_percent)]
        print(f"Setting fan speed: {' '.join(speed_command)}")
        
        result = subprocess.run(
            speed_command,
            check=True, env=dict(os.environ, IPMI_PASSWORD=password),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            startupinfo=startupinfo,  # 添加 startupinfo
            creationflags=subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0  # 添加 creationflags
        )

        # 检查命令输出
        if result.stdout:
            print(f"Command output: {result.stdout}")
        if result.stderr:
            print(f"Command error output: {result.stderr}")

        # 显示成功消息
        QtWidgets.QMessageBox.information(
            parent,
            "成功",
            f"风扇转速已设置为 {fan_speed_percent}%"
        )

    except subprocess.CalledProcessError as e:
        error_msg = f"设置风扇转速失败:\n命令: {' '.join(e.cmd)}\n错误输出: {e.stderr}"
        print(error_msg)
        QtWidgets.QMessageBox.critical(parent, "错误", error_msg)
    except Exception as e:
        error_msg = f"未知错误: {str(e)}"
        print(error_msg)
        QtWidgets.QMessageBox.critical(parent, "错误", error_msg)