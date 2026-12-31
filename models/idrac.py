import warnings
import re
from models.ssh_utils import create_ssh_client, execute_command, close_ssh_client
from PyQt5 import QtCore
from datetime import datetime

# 忽略特定类型的警告
warnings.filterwarnings(action='ignore', category=DeprecationWarning)

def get_idrac_status(ip, ssh_port, username, password, server_id, hostname, logger=None):
    """
    获取iDRAC状态信息。
    """
    try:
        # 初始化服务器状态
        status = initialize_status()
        status["server_id"] = server_id

        # 定义要执行的命令
        commands = {
            "sys_info": "racadm getsysinfo",
            "sensor_info": "racadm getsensorinfo",
            "hwinventory": "racadm hwinventory"  # 用于获取风扇、CPU、硬盘、内存
        }

        # 顺序执行每个命令并解析结果
        results = {}
        for key, cmd in commands.items():
            try:
                output = execute_ssh_command(ip, ssh_port, username, password, cmd)
                results[key] = output
            except Exception as e:
                if key == "sys_info":
                    raise
                results[key] = ""

        # 解��不同命令的输出
        parse_sys_info(results.get("sys_info", ""), status)
        if status["power_state"].lower() not in ("on", "off"):
            raise ValueError("无法识别 iDRAC 电源状态")
        parse_sensor_info(results.get("sensor_info", ""), status)
        parse_hwinventory_info(results.get("hwinventory", ""), status)

        # 返回解析后的状态
        return status

    except Exception as e:
        return {"server_id": server_id, "error": str(e)}

def initialize_status():
    """
    初始化服务器状态字典。

    Returns:
        dict: 包含默认状态值的字典。
    """
    return {
        "server_id": None,
        "power_state": "Unknown",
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
        "power_consumption": "N/A",
        "voltage": "N/A",
        "cpu_info": "N/A",
        "memory_info": "N/A",
        "mgmt_ip": "N/A",
        "disk_info": "N/A"
    }

def execute_ssh_command(ip, ssh_port, username, password, command):
    """
    通过SSH执行命令并返回结果。

    Args:
        ip (str): 服务器IP地址。
        ssh_port (int): SSH端口号。
        username (str): SSH用户名。
        password (str): SSH密码。
        command (str): 要执行的命令。

    Returns:
        str: 命令输出结果。
    """
    client = create_ssh_client(ip, ssh_port, username, password)
    if client:
        output, error = execute_command(client, command)
        close_ssh_client(client)
        return output if output else error
    else:
        return "Failed to connect to server"

def parse_sys_info(output, status):
    """
    解析系统信息输出并更新状态字典。

    Args:
        output (str): 命令输出。
        status (dict): 状态字典。
    """
    if not output.strip():
        return

    # 提取管理IP地址，只保留IP地址信息
    ip_match = re.search(r"Current IP Address\s+=\s+(\d+\.\d+\.\d+\.\d+)", output)
    if ip_match:
        status["mgmt_ip"] = ip_match.group(1).strip()
    else:
        status["mgmt_ip"] = "N/A"

    # 原有的系统信息解析
    for line in output.splitlines():
        line = line.strip()
        if "Firmware Version" in line:
            status["firmware_version"] = line.split("=", 1)[-1].strip()
        elif "MAC Address" in line and "Embedded NIC MAC Addresses" not in line:
            status["mac_address"] = line.split("=", 1)[-1].strip()
        elif "System Model" in line:
            status["system_model"] = line.split("=", 1)[-1].strip()
            status["brand"] = infer_brand(status["system_model"])
        elif "Service Tag" in line:
            status["service_tag"] = line.split("=", 1)[-1].strip()
        elif line.partition("=")[0].strip().lower() == "power status":
            status["power_state"] = line.split("=", 1)[-1].strip()

def infer_brand(system_model):
    if "PowerEdge" in system_model:
        return "Dell"
    return "Unknown"

def parse_sensor_info(output, status):
    """
    解析传感器信息输出并更新状态字典。

    Args:
        output (str): 命令输出。
        status (dict): 状态字典。
    """
    if not output.strip():
        return

    # 匹配温度传感器的读数
    temperature_pattern = re.compile(r"(System Board Inlet Temp|System Board Exhaust Temp|CPU1 Temp|CPU2 Temp)\s+\w+\s+(\d+)C")
    # 匹配电压信息
    voltage_pattern = re.compile(r"(PS[12] Voltage \d*)\s+\w+\s+(\d+\.\d+)\s*V")
    # 匹配功率消耗
    power_pattern = re.compile(r"System Board Pwr Consumption\s+\w+\s+(\d+)\s*Watts")

    # 解析温度传感器
    for match in temperature_pattern.finditer(output):
        sensor_name = match.group(1)
        temp_value = match.group(2)

        if "Inlet" in sensor_name:
            status["inlet_temp"] = temp_value
        elif "Exhaust" in sensor_name:
            status["exhaust_temp"] = temp_value
        elif "CPU1" in sensor_name:
            status["cpu_temp_1"] = temp_value
        elif "CPU2" in sensor_name:
            status["cpu_temp_2"] = temp_value

    # 解析电压信息
    voltages = []
    for match in voltage_pattern.finditer(output):
        sensor_name = match.group(1)
        voltage_value = match.group(2)
        voltages.append(f"{sensor_name}: {voltage_value}V")

    status["voltage"] = ", ".join(voltages) if voltages else "N/A"

    # 解析功率消耗
    match = power_pattern.search(output)
    if match:
        status["power_consumption"] = f"{match.group(1)} Watts"
    else:
        status["power_consumption"] = "N/A"

def parse_hwinventory_info(output, status):
    """
    解析racadm hwinventory命令的输出，并更新状态字典

    Args:
        output (str): 命令输出。
        status (dict): 状态字典。
    """
    if not output.strip():
        return

    parse_fan_info(output, status)
    parse_cpu_info(output, status)
    parse_memory_info(output, status)
    parse_disk_info(output, status)

def parse_fan_info(output, status):
    """解析风扇信息并更新状态字典，仅显示PWM值"""
    pwms = []
    # 更新正则表达式，确保匹配风扇的PWM值
    fan_pattern = re.compile(r"InstanceID: Fan\.Embedded\.\d+.*?PWM = (\d+%)", re.S)

    for match in fan_pattern.finditer(output):
        pwm_value = match.group(1).strip()
        pwms.append(pwm_value)
        print(f"Debug: 解析到的风扇PWM值: {pwm_value}")  # 打印解析到的PWM值

    # 将所有PWM值显示为一个字符串
    status['fan_speed'] = ', '.join(pwms) if pwms else "N/A"
    print(f"Debug: 最终风扇PWM状态: {status['fan_speed']}")
def parse_cpu_info(output, status):
    """解析CPU信息并更新状态字典"""
    cpu_pattern = re.compile(r"Model = (Intel\(R\).+?CPU.+?@ [\d\.]+GHz)\s+", re.S)
    cpus = {}
    
    for match in cpu_pattern.finditer(output):
        model = match.group(1).strip()
        cpus[model] = cpus.get(model, 0) + 1
    
    if cpus:
        lines = []
        for model, count in cpus.items():
            lines.append(f"{model}，数量: {count}")
        status['cpu_info'] = '\n'.join(lines)
    else:
        status['cpu_info'] = "N/A"

def parse_memory_info(output, status):
    """解析内存信息并更新状态字典"""
    memory_info = []
    memory_pattern = re.compile(r"InstanceID: DIMM\.Socket\.(\w\d+).*?Size = (\d+ MB).*?Speed = (\d+ MHz)", re.S)

    for match in memory_pattern.finditer(output):
        slot = match.group(1)
        size = match.group(2)
        speed = match.group(3)
        memory_info.append(f"{slot}:{size}  {speed}")
    
    status['memory_info'] = '\n'.join(memory_info) if memory_info else "N/A"
def parse_disk_info(output, status):
    """解析硬盘信息并更新状态字典"""
    disks = []
    # 调整正则表达式以匹配新的硬盘信息格式
    disk_pattern = re.compile(
        r"\[InstanceID: Disk\.Bay\.\d+:.*?\]\s+"
        r".*?SerialNumber = (.+?)\s+"
        r".*?Manufacturer = (.+?)\s+"
        r".*?Model = (.+?)\s+"
        r".*?SizeInBytes = (\d+ Bytes)\s+"
        r".*?Slot = (\d+)\s+",
        re.S
    )

    for match in disk_pattern.finditer(output):
        serial_number = match.group(1).strip()
        manufacturer = match.group(2).strip()
        model = match.group(3).strip()
        size_bytes = match.group(4).strip()
        slot = match.group(5).strip()
        size_gb = convert_bytes_to_gb(size_bytes)
        # 使用 Model 作为硬盘型号显示���Manufacturer 信息可选
        disks.append(f"Slot {slot}: {model} {size_gb}GB     {serial_number}")

    status['disk_info'] = '\n'.join(disks) if disks else "N/A"

def convert_bytes_to_gb(size_bytes):
    """
    将字节大小转换为GB并保留两位小数

    Args:
        size_bytes (str): 字节大小字符串

    Returns:
        str: GB大小的字符串
    """
    try:
        bytes_value = int(size_bytes.replace(' Bytes', '').replace(',', '').strip())
        gb_value = bytes_value / (1024 ** 3)
        return f"{gb_value:.2f}"
    except ValueError:
        return "Unknown"