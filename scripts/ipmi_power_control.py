import sys
from getpass import getpass
import os
import subprocess
import time
from datetime import datetime
import platform

# 支持直接运行 scripts/ 下的脚本及打包程序的脚本入口。
if not getattr(sys, "frozen", False) and not __package__:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models.ipmitool_path import get_ipmitool_path


def wait_and_verify_power_status(ip, ipmi_port, username, password, action, operation_name, ipmitool_path, startupinfo):
    """
    智能等待并验证电源状态变化
    
    :param ip: 服务器IP
    :param ipmi_port: IPMI端口
    :param username: 用户名
    :param password: 密码
    :param action: 操作类型
    :param operation_name: 操作名称
    :param ipmitool_path: ipmitool路径
    :param startupinfo: Windows启动信息
    :return: bool, str 操作结果
    """
    # 配置不同操作的等待时间（秒）
    wait_times = {
        'on': 15,      # 开机需要更长时间
        'off': 10,     # 关机相对较快
        'reset': 20    # 重启需要最长时间
    }
    
    max_retries = 5  # 最大检查次数
    check_interval = 3  # 每次检查间隔（秒）
    initial_wait = wait_times.get(action, 10)  # 初始等待时间
    
    expected_status = "on" if action in ["on", "reset"] else "off"
    
    print(f"等待 {initial_wait} 秒让设备完成{operation_name}操作...")
    time.sleep(initial_wait)
    
    # 构建状态检查命令
    status_command = [
        ipmitool_path.strip('"') if platform.system() == "Windows" else ipmitool_path,
        "-I", "lanplus",
        "-H", ip,
        "-p", str(ipmi_port),
        "-U", username,
        "-E",
        "-N", "1",
        "-R", "1",
        "-C", "3",
        "power", "status"
    ]
    
    # 多次检查状态直到成功或超时
    for retry in range(max_retries):
        try:
            print(f"第 {retry + 1} 次检查电源状态...")
            
            process = subprocess.Popen(
                status_command,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                universal_newlines=True,
                env=dict(os.environ, IPMI_PASSWORD=password),
                startupinfo=startupinfo
            )
            stdout, stderr = process.communicate()
            
            if process.returncode != 0:
                print(f"状态检查失败 (尝试 {retry + 1}/{max_retries}): {stderr}")
                if retry < max_retries - 1:
                    print(f"等待 {check_interval} 秒后重试...")
                    time.sleep(check_interval)
                    continue
                else:
                    return False, f"服务器 {ip} 状态检查失败: {stderr}"
            
            current_status = stdout.strip().lower()
            print(f"当前电源状态: {current_status}")
            
            # 检查是否达到预期状态
            if current_status == f"chassis power is {expected_status}":
                success_msg = f"服务器 {ip} {operation_name}操作成功！状态已确认为: {current_status}"
                print(success_msg)
                return True, success_msg
            
            # 状态未达到预期，继续等待
            if retry < max_retries - 1:
                print(f"状态未达到预期({expected_status})，等待 {check_interval} 秒后再次检查...")
                time.sleep(check_interval)
            
        except Exception as e:
            print(f"状态检查过程出错 (尝试 {retry + 1}/{max_retries}): {str(e)}")
            if retry < max_retries - 1:
                time.sleep(check_interval)
            
    # 所有重试都失败
    error_msg = f"服务器 {ip} {operation_name}命令已执行，但经过 {max_retries} 次检查后状态仍未达到预期"
    print(error_msg)
    return False, error_msg

def power_control_server(ip, ipmi_port, username, password, action):
    """
    使用IPMI控制服务器电源
    
    :param ip: 服务器IP地址
    :param ipmi_port: IPMI端口
    :param username: IPMI用户名
    :param password: IPMI密码
    :param action: 电源操作类型 ('on', 'off', 'reset')
    :return: bool, str 表示是否成功和详细信息
    """
    print(f"开始执行电源{action}操作: {ip}")
    
    try:
        # 获取 ipmitool 路径
        ipmitool_path = get_ipmitool_path()
        print(f"Using ipmitool path: {ipmitool_path}")  # 添加调试信息
        
        # 构建IPMI命令
        command = [
            ipmitool_path.strip('"') if platform.system() == "Windows" else ipmitool_path,
            "-I", "lanplus",
            "-H", ip,
            "-p", str(ipmi_port),
            "-U", username,
            "-E",
            "-N", "1",
            "-R", "1",
            "-C", "3",
            "power", "status"
        ]

        print(f"Executing command: {' '.join(command)}")  # 添加调试信息

        # 在 Windows 上创建 startupinfo 对象以隐藏窗口
        startupinfo = None
        if platform.system() == "Windows":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE

        # 首先检查电源状态
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            universal_newlines=True,
            env=dict(os.environ, IPMI_PASSWORD=password),
            startupinfo=startupinfo  # 添加 startupinfo
        )
        stdout, stderr = process.communicate()
        
        if process.returncode != 0:
            error_msg = f"服务器 {ip} 检查电源状态失败: {stderr}"
            print(error_msg)
            return False, error_msg

        current_status = stdout.strip().lower()
        if current_status not in ("chassis power is on", "chassis power is off"):
            return False, "无法识别电源状态响应"
        
        # 根据不同的操作类型执行相应的命令
        if action == "on" and "off" in current_status.lower():
            command[-1] = "on"
            operation_name = "开机"
        elif action == "off" and "on" in current_status.lower():
            command[-1] = "off"
            operation_name = "关机"
        elif action == "reset" and "on" in current_status.lower():
            command[-1] = "reset"
            operation_name = "重置"
        else:
            if action == "on" and "on" in current_status.lower():
                msg = f"服务器 {ip} 已经处于开机状态"
            elif action == "off" and "off" in current_status.lower():
                msg = f"服务器 {ip} 已经处于关机状态"
            else:
                return False, f"服务器 {ip} 当前状态不支持 {action} 操作"
            print(msg)
            return True, msg

        # 执行电源操作命令
        print(f"服务器 {ip} 开始执行{operation_name}...")
        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            universal_newlines=True,
            env=dict(os.environ, IPMI_PASSWORD=password),
            startupinfo=startupinfo  # 添加 startupinfo
        )
        stdout, stderr = process.communicate()
        
        if process.returncode != 0:
            error_msg = f"服务器 {ip} {operation_name}命令执行失败: {stderr}"
            print(error_msg)
            return False, error_msg
        
        # 等待并验证电源状态变化
        print(f"服务器 {ip} {operation_name}命令已发送，开始监控状态变化...")
        return wait_and_verify_power_status(ip, ipmi_port, username, password, action, operation_name, ipmitool_path, startupinfo)

    except FileNotFoundError as e:
        error_msg = str(e)
        print(error_msg)
        return False, error_msg
    except Exception as e:
        error_msg = f"服务器 {ip} 执行过程出现错误: {str(e)}"
        print(error_msg)
        return False, error_msg

if __name__ == "__main__":
    # 检查传入参数的数量
    if len(sys.argv) != 5:
        print("Usage: python ipmi_power_control.py <ip> <ipmi_port> <username> <action>")
        print("Example: python ipmi_power_control.py 192.0.2.10 623 root on")
        print("Actions: on, off, reset")
        sys.exit(1)

    # 从命令行获取参数
    ip = sys.argv[1]
    ipmi_port = int(sys.argv[2])
    username = sys.argv[3]
    password = os.environ.pop("SC_SERVER_PASSWORD", None) or getpass("服务器密码: ")
    action = sys.argv[4].lower()

    # 验证action参数
    if action not in ["on", "off", "reset"]:
        print("Error: Invalid action. Must be one of: on, off, reset")
        sys.exit(1)

    # 执行电源操作
    start_time = datetime.now()
    success, message = power_control_server(ip, ipmi_port, username, password, action)
    end_time = datetime.now()
    
    # 计算执行时间
    execution_time = (end_time - start_time).total_seconds()
    print(f"服务器 {ip} 操作完成，总耗时: {execution_time:.2f}秒")
    
    # 输出结果
    if success:
        sys.exit(0)
    else:
        sys.exit(1) 