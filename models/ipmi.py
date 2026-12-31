import os
import subprocess
import locale
import time
from models.config import Config
from utils.logger import logger
from utils.exceptions import NetworkError

# 初始化状态字典
def initialize_status():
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
        "mgmt_ip": "N/A",
    }

# 执行IPMI命令并获取输出
def get_ipmi_status(ip, ipmi_port, username, password, server_id, hostname, ui_logger=None):
    """获取IPMI状态信息"""
    start_time = time.time()
    
    logger.info(f"开始查询服务器IPMI状态: ID({server_id}) ({hostname}) {ip}:{ipmi_port}")

    try:
        status = initialize_status()
        status["server_id"] = server_id

        env = dict(os.environ, IPMI_PASSWORD=password)
        base_cmd = [Config.get_ipmitool_path(), "-I", "lanplus", "-H", ip,
                    "-p", str(ipmi_port), "-U", username, "-E",
                    "-N", "2", "-R", str(Config.IPMI_RETRIES)]
        commands = {
            "chassis_status": base_cmd + ["chassis", "status"],
            "sensor_info": base_cmd + ["sdr", "list"],
            "firmware_info": base_cmd + ["mc", "info"],
            "system_info": base_cmd + ["fru"],
            "lan_info": base_cmd + ["lan", "print"],
        }
        results = run_ipmi_commands(commands, env, ui_logger)
        parse_ipmi_results(results, status, ui_logger)

        elapsed_time = time.time() - start_time
        logger.info(f"服务器 ID({server_id}) ({hostname}) 状态查询完成，总耗时: {elapsed_time:.2f}秒")
        if ui_logger:
            ui_logger.log_message.emit(f"服务器 ID({server_id}) ({hostname}) 状态查询完成，总耗时: {elapsed_time:.2f}秒")

        return status

    except Exception as e:
        elapsed_time = time.time() - start_time
        error_msg = f"服务器状态查询失败: ID({server_id}) ({hostname}), 错误: {str(e)}, 总耗时: {elapsed_time:.2f}秒"
        logger.error(error_msg)
        if ui_logger:
            ui_logger.log_message.emit(error_msg)
        
        # 返回错误状态字典而不是抛出异常
        error_status = initialize_status()
        error_status["server_id"] = server_id
        error_status["power_state"] = "查询失败"
        error_status["error"] = str(e)
        return error_status

# 执行所有 IPMI 命令并获取结果
def run_ipmi_commands(commands, env, ui_logger=None):
    """执行IPMI命令组合"""
    results = {}
    encoding = locale.getpreferredencoding()
    
    for key, cmd in commands.items():
        # 为 sensor_info (sdr list) 命令设置更长的超时
        timeout = Config.IPMI_SENSOR_TIMEOUT if key == "sensor_info" else Config.IPMI_TIMEOUT
        retries = Config.IPMI_RETRIES
        
        logger.debug(f"执行IPMI命令: {key}, 超时: {timeout}秒, 重试次数: {retries}")
        
        for attempt in range(retries + 1):
            try:
                if ui_logger and attempt > 0:
                    ui_logger.log_message.emit(f"正在重试 {key} 命令 (第 {attempt + 1} 次)")
                    logger.warning(f"重试IPMI命令: {key} (第 {attempt + 1} 次)")
                
                result = subprocess.check_output(cmd, env=env, stderr=subprocess.STDOUT, timeout=timeout)
                results[key] = result.decode(encoding, errors='replace')
                logger.debug(f"IPMI命令 {key} 执行成功")
                break
                
            except subprocess.CalledProcessError as e:
                # 特殊处理 lan print 命令的错误
                if key == "lan_info" and e.output:
                    output = e.output.decode(encoding, errors='replace')
                    if "IP Address" in output and "MAC Address" in output:
                        results[key] = output
                        logger.debug(f"IPMI命令 {key} 部分成功（有错误但包含有效数据）")
                        break
                
                error_msg = f"{key} 命令失败（退出码 {e.returncode}）"
            except subprocess.TimeoutExpired:
                error_msg = f"{key} 命令超时（{timeout} 秒）"
            except OSError as e:
                error_msg = f"{key} 无法执行：{e}"

            if attempt == retries:
                if key == "chassis_status":
                    raise NetworkError(error_msg)
                logger.warning(error_msg)
                if ui_logger:
                    ui_logger.log_message.emit(error_msg)
            if attempt < retries:
                logger.debug(f"等待1秒后重试IPMI命令: {key}")
                time.sleep(1)
    
    return results

# 解析所有 IPMI 结果
def parse_ipmi_results(results, status, ui_logger=None):
    """
    解析所有 IPMI 结果
    """
    parse_chassis_status(results.get("chassis_status", ""), status)
    parse_sensor_info(results.get("sensor_info", ""), status)
    parse_firmware_info(results.get("firmware_info", ""), status)
    parse_system_info(results.get("system_info", ""), status)
    parse_lan_info(results.get("lan_info", ""), status, ui_logger)  # 传递 ui_logger 参数

# 解析机箱状态信息
def parse_chassis_status(output, status):
    states = []
    for line in output.splitlines():
        name, sep, value = line.partition(":")
        if sep and name.strip().lower() == "system power":
            states.append(value.strip().upper())
    if len(states) != 1 or states[0] not in ("ON", "OFF"):
        raise NetworkError("无法识别 System Power 状态")
    status["power_state"] = states[0]

# 解析传感器信息
def parse_sensor_info(output, status):
    """
    解析传感器信息
    :param output: ipmitool sensor 命令的输出
    :param status: 状态字典
    """
    temperatures = []
    temp_sensors = []  # 专门存储 "Temp" 传感器
    fan_speeds = []
    voltages = []
    power_consumption = []

    for line in output.splitlines():
        parts = line.split('|')
        if len(parts) >= 3:
            sensor_name = parts[0].strip()
            value = parts[1].strip()
            status_val = parts[2].strip()

            # 跳过无效读数
            if value in ["no reading", "Not Readable", "0x0", "", "na"] or status_val == "ns":
                continue

            # 处理温度
            if "degrees C" in value:
                temp_value = value.split("degrees")[0].strip()
                try:
                    temp_float = float(temp_value)
                    # 处理纯 "Temp" 传感器
                    if sensor_name == "Temp":
                        temp_sensors.append(temp_float)
                    # CPU温度 - 支持多种格式
                    elif any(cpu in sensor_name for cpu in ["CPU0_Temp", "CPU1_Temp", "CPU1 Core Rem", "CPU2 Core Rem"]) or \
                         any(cpu in sensor_name.lower() for cpu in ["cpu 1", "cpu 2"]):
                        temperatures.append((sensor_name, temp_float))
                    # 进气口温度 - 支持多种格式
                    elif any(inlet in sensor_name for inlet in ["Inlet_Temp", "Inlet Temp", "J16_Inlet_Temp"]) or \
                         "front ambient" in sensor_name.lower():
                        status["inlet_temp"] = f"{temp_float:.1f}"
                    # 出气口温度 - 支持多种格式
                    elif any(outlet in sensor_name for outlet in ["Outlet_Temp", "Outlet Temp", "Exhaust Temp", "J16_Exhaust_Temp"]) or \
                         "out ambient" in sensor_name.lower():
                        status["exhaust_temp"] = f"{temp_float:.1f}"
                except ValueError:
                    continue

            # 处理风扇转速
            elif "RPM" in value:
                try:
                    fan_speed = float(value.split("RPM")[0].strip())
                    fan_speeds.append(f"{sensor_name}: {fan_speed:.0f} RPM")
                except ValueError:
                    continue

            # 处理电压
            elif "Volts" in value and any(v in sensor_name for v in ["Voltage 1", "Voltage 2", "PSU1_VIN", "PSU2_VIN"]):
                try:
                    voltage = float(value.split("Volts")[0].strip())
                    voltages.append(f"{sensor_name}: {voltage:.2f}V")
                except ValueError:
                    continue

            # 处理功率
            elif "Watts" in value and any(p in sensor_name for p in ["Pwr Consumption", "Total_Power", "Power"]):
                try:
                    power = float(value.split("Watts")[0].strip())
                    power_consumption.append(f"{sensor_name}: {power:.0f} Watts")
                except ValueError:
                    continue

    # 处理 CPU 温度
    # 首先检查是否有两个 "Temp" 传感器
    if len(temp_sensors) == 2:
        status["cpu_temp_1"] = f"{temp_sensors[0]:.1f}"
        status["cpu_temp_2"] = f"{temp_sensors[1]:.1f}"
    # 如果没有 "Temp" 传感器，则使用其他 CPU 温度
    elif temperatures:
        # 对温度数据进行分类
        cpu1_temps = [t for t in temperatures if any(c in t[0].lower() for c in ["cpu 1", "cpu1", "cpu0"])]
        cpu2_temps = [t for t in temperatures if any(c in t[0].lower() for c in ["cpu 2", "cpu2"])]
        
        if cpu1_temps:
            status["cpu_temp_1"] = f"{cpu1_temps[0][1]:.1f}"
        if cpu2_temps:
            status["cpu_temp_2"] = f"{cpu2_temps[0][1]:.1f}"
        # 如果没有明确的 CPU1/CPU2 区分，则按顺序分配
        elif temperatures:
            temperatures.sort(key=lambda x: x[0])
            if len(temperatures) >= 1:
                status["cpu_temp_1"] = f"{temperatures[0][1]:.1f}"
            if len(temperatures) >= 2:
                status["cpu_temp_2"] = f"{temperatures[1][1]:.1f}"

    # 设置其他状态
    status["fan_speed"] = ", ".join(fan_speeds) if fan_speeds else "N/A"
    status["voltage"] = ", ".join(voltages) if voltages else "N/A"
    status["power_consumption"] = ", ".join(power_consumption) if power_consumption else "N/A"

    # 设置默认值
    if "inlet_temp" not in status or not status["inlet_temp"]:
        status["inlet_temp"] = "N/A"
    if "exhaust_temp" not in status or not status["exhaust_temp"]:
        status["exhaust_temp"] = "N/A"
    if "cpu_temp_1" not in status or not status["cpu_temp_1"]:
        status["cpu_temp_1"] = "N/A"
    if "cpu_temp_2" not in status or not status["cpu_temp_2"]:
        status["cpu_temp_2"] = "N/A"

# 解析固件信息
def parse_firmware_info(output, status):
    for line in output.splitlines():
        if "Firmware Revision" in line:
            status["firmware_version"] = line.split(":")[-1].strip()

# 解析系统信息
def parse_system_info(output, status):
    for line in output.splitlines():
        if "Product Manufacturer" in line:
            status["brand"] = line.split(":")[-1].strip()
        elif "Product Name" in line:
            status["system_model"] = line.split(":")[-1].strip()
        elif "Product Serial" in line:
            status["service_tag"] = line.split(":")[-1].strip()
# 修正的 parse_lan_info 函数已整合
def parse_lan_info(output, status, ui_logger=None):
    """
    解析LAN信息以提取MAC地址和IP地址
    :param output: IPMI输出内容
    :param status: 状态字典
    :param ui_logger: UI日志记录器
    """
    try:
        for line in output.splitlines():
            # 提取 IP 地址
            if "IP Address" in line and "Source" not in line:
                parts = line.split(":", 1)
                if len(parts) == 2:
                    ip = parts[1].strip()
                    if ip and ip not in ["0.0.0.0"]:
                        status["mgmt_ip"] = ip
                        logger.debug(f"解析到管理IP: {ip}")
            
            # 提取 MAC 地址
            if "MAC Address" in line:
                parts = line.split(":", 1)
                if len(parts) == 2:
                    mac = parts[1].strip()
                    if mac and "00:00:00:00:00:00" not in mac:
                        status["mac_address"] = mac
                        logger.debug(f"解析到MAC地址: {mac}")
                        
    except Exception as e:
        error_msg = f"解析 lan print 输出时发生错误: {str(e)}"
        logger.error(error_msg)
        if ui_logger:
            ui_logger.log_message.emit(error_msg)
        status["mgmt_ip"] = "N/A"
        status["mac_address"] = "N/A"
    
    # 如果没有找到有效的值，使用默认值
    if "mgmt_ip" not in status or not status["mgmt_ip"]:
        status["mgmt_ip"] = "N/A"
    if "mac_address" not in status or not status["mac_address"]:
        status["mac_address"] = "N/A"