"""
IPMI电源控制模块
提供智能的电源操作和状态验证功能
"""
import subprocess
import time
import platform
import json
import os
from typing import Tuple, Dict, Optional
from models.config import Config
from utils.logger import logger



class IPMIPowerController:
    """IPMI电源控制器类"""
    
    def __init__(self):
        self.device_profiles = self._load_device_profiles()
    
    def _load_device_profiles(self) -> Dict:
        """加载设备配置文件"""
        try:
            config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'device_profiles.json')
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f:
                    profiles = json.load(f)
                logger.debug("设备配置文件加载成功")
                return profiles
            else:
                logger.warning("设备配置文件未找到，使用默认配置")
        except Exception as e:
            logger.error(f"加载设备配置文件失败: {e}")
        
        # 返回默认配置
        return {
            "device_profiles": {
                "default": {
                    "power_wait_times": {"on": 15, "off": 10, "reset": 20},
                    "max_retries": 5,
                    "check_interval": 3
                }
            }
        }
    
    def _detect_device_type(self, brand: str = "") -> str:
        """根据品牌信息检测设备类型"""
        if not brand:
            return "default"
        
        brand_lower = brand.lower()
        
        # 获取品牌关键词映射
        brand_keywords = self.device_profiles.get("auto_detection", {}).get("brand_keywords", {})
        
        for device_type, keywords in brand_keywords.items():
            for keyword in keywords:
                if keyword in brand_lower:
                    logger.debug(f"检测到设备类型: {device_type} (基于品牌: {brand})")
                    return device_type
        
        logger.debug(f"未识别的设备品牌: {brand}，使用默认配置")
        return "default"
    
    def _get_device_config(self, device_type: str = "default") -> Dict:
        """获取设备配置"""
        profiles = self.device_profiles.get("device_profiles", {})
        config = profiles.get(device_type, profiles.get("default", {}))
        
        # 合并默认配置以确保所有必要参数存在
        default_config = {
            "power_wait_times": {"on": 15, "off": 10, "reset": 20},
            "max_retries": 5,
            "check_interval": 3
        }
        
        for key, value in default_config.items():
            if key not in config:
                config[key] = value
        
        return config
        
    def _get_startup_info(self):
        """获取Windows启动信息以隐藏命令行窗口"""
        if platform.system() == "Windows":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE
            return startupinfo
        return None
    
    def _build_command(self, ip: str, ipmi_port: int, username: str, cmd_type: str) -> list:
        """构建IPMI命令"""
        base_command = [
            Config.get_ipmitool_path(),
            "-I", "lanplus",
            "-H", ip,
            "-p", str(ipmi_port),
            "-U", username,
            "-E",
            "-N", "1",
            "-R", "2",  # 增加重试次数
            "-C", "3",
            "power", cmd_type
        ]
        return base_command
    
    def _execute_command(self, command: list, password: str, timeout: int = 30) -> Tuple[bool, str, str]:
        """执行IPMI命令"""
        try:
            process = subprocess.run(
                command, env=dict(os.environ, IPMI_PASSWORD=password), timeout=timeout,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                universal_newlines=True,
                startupinfo=self._get_startup_info()
            )
            stdout, stderr = process.stdout, process.stderr
            
            success = process.returncode == 0
            return success, stdout.strip(), stderr.strip()
            
        except subprocess.TimeoutExpired:
            logger.error(f"IPMI命令超时: {' '.join(command)}")
            return False, "", f"命令执行超时 ({timeout}秒)"
        except Exception as e:
            logger.error(f"IPMI命令执行异常: {str(e)}")
            return False, "", str(e)
    
    def get_power_status(self, ip: str, ipmi_port: int, username: str, password: str) -> Tuple[bool, str]:
        """获取当前电源状态"""
        logger.info(f"获取服务器电源状态: {ip}:{ipmi_port}")
        
        command = self._build_command(ip, ipmi_port, username, "status")
        success, stdout, stderr = self._execute_command(command, password)
        
        if not success:
            error_msg = f"获取电源状态失败: {stderr}"
            logger.error(error_msg)
            return False, error_msg
        
        status = stdout.strip().lower()
        if status not in ("chassis power is on", "chassis power is off"):
            return False, "无法识别电源状态响应"
        logger.info(f"当前电源状态: {status}")
        return True, status
    
    def _wait_with_progress(self, action: str, wait_time: int):
        """带进度显示的等待"""
        logger.info(f"等待 {wait_time} 秒让设备完成{action}操作...")
        
        for i in range(wait_time):
            if i % 5 == 0:  # 每5秒显示一次进度
                remaining = wait_time - i
                logger.debug(f"等待中... 剩余 {remaining} 秒")
            time.sleep(1)
    
    def _verify_power_status(self, ip: str, ipmi_port: int, username: str, password: str, 
                           expected_status: str, operation_name: str, device_config: Dict) -> Tuple[bool, str]:
        """验证电源状态是否达到预期"""
        max_retries = device_config.get("max_retries", Config.IPMI_POWER_MAX_RETRIES)
        check_interval = device_config.get("check_interval", Config.IPMI_POWER_CHECK_INTERVAL)
        
        for retry in range(max_retries):
            try:
                logger.debug(f"第 {retry + 1}/{max_retries} 次检查电源状态...")
                
                success, current_status = self.get_power_status(ip, ipmi_port, username, password)
                
                if not success:
                    if retry < max_retries - 1:
                        logger.warning(f"状态检查失败，{check_interval}秒后重试...")
                        time.sleep(check_interval)
                        continue
                    else:
                        return False, f"状态检查失败，已重试{max_retries}次"
                
                # 检查是否达到预期状态
                if current_status == f"chassis power is {expected_status}":
                    success_msg = f"{operation_name}操作成功！状态已确认为: {current_status}"
                    logger.info(success_msg)
                    return True, success_msg
                
                # 状态未达到预期，继续等待
                if retry < max_retries - 1:
                    logger.debug(f"状态未达到预期({expected_status})，{check_interval}秒后再次检查...")
                    time.sleep(check_interval)
                
            except Exception as e:
                logger.warning(f"状态检查过程出错 (尝试 {retry + 1}/{max_retries}): {str(e)}")
                if retry < max_retries - 1:
                    time.sleep(check_interval)
        
        # 所有重试都失败
        error_msg = f"{operation_name}命令已执行，但经过{max_retries}次检查后状态仍未达到预期"
        logger.error(error_msg)
        return False, error_msg
    
    def control_power(self, ip: str, ipmi_port: int, username: str, password: str, action: str, brand: str = "") -> Tuple[bool, str]:
        """
        控制服务器电源
        
        :param ip: 服务器IP
        :param ipmi_port: IPMI端口
        :param username: 用户名
        :param password: 密码
        :param action: 操作类型 ('on', 'off', 'reset')
        :param brand: 服务器品牌（可选，用于优化等待时间）
        :return: (是否成功, 详细信息)
        """
        logger.info(f"开始执行电源{action}操作: {ip}:{ipmi_port}")
        
        # 验证操作类型
        valid_actions = ['on', 'off', 'reset']
        if action not in valid_actions:
            error_msg = f"无效的操作类型: {action}，支持的操作: {valid_actions}"
            logger.error(error_msg)
            return False, error_msg
        
        operation_name = {"on": "开机", "off": "关机", "reset": "重启"}[action]
        try:
            # 1. 检测设备类型并获取配置
            device_type = self._detect_device_type(brand)
            device_config = self._get_device_config(device_type)
            
            if device_type != "default":
                logger.info(f"检测到设备类型: {device_type}，使用专用配置")
            
            # 2. 获取当前电源状态
            success, current_status = self.get_power_status(ip, ipmi_port, username, password)
            if not success:
                return False, f"无法获取当前电源状态: {current_status}"
            
            # 3. 判断是否需要执行操作

            
            # 检查当前状态与目标操作的兼容性
            if action == "on" and current_status == "chassis power is on":
                return True, f"服务器已经处于开机状态: {current_status}"
            elif action == "off" and current_status == "chassis power is off":
                return True, f"服务器已经处于关机状态: {current_status}"
            elif action == "reset" and current_status == "chassis power is off":
                return False, f"服务器处于关机状态，无法执行重启操作: {current_status}"
            
            # 4. 执行电源操作命令
            logger.info(f"执行{operation_name}命令...")
            command = self._build_command(ip, ipmi_port, username, action)
            success, stdout, stderr = self._execute_command(command, password, timeout=Config.IPMI_POWER_TIMEOUT)
            
            if not success:
                error_msg = f"{operation_name}命令执行失败: {stderr}"
                logger.error(error_msg)
                return False, error_msg
            
            logger.info(f"{operation_name}命令已发送")
            
            # 5. 使用设备特定的等待时间
            wait_time = device_config.get("power_wait_times", {}).get(action, 15)
            logger.info(f"使用{device_type}设备配置，等待时间: {wait_time}秒")
            self._wait_with_progress(operation_name, wait_time)
            
            # 6. 验证电源状态变化
            expected_status = "on" if action in ["on", "reset"] else "off"
            return self._verify_power_status(ip, ipmi_port, username, password, expected_status, operation_name, device_config)
            
        except Exception as e:
            error_msg = f"执行{operation_name}操作时发生异常: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    
    def batch_control_power(self, servers: list, action: str) -> Dict[str, Tuple[bool, str]]:
        """
        批量控制服务器电源
        
        :param servers: 服务器列表，每个元素为(ip, ipmi_port, username, password)的元组
        :param action: 操作类型
        :return: 每台服务器的操作结果字典
        """
        logger.info(f"开始批量电源{action}操作，服务器数量: {len(servers)}")
        
        results = {}
        for i, (ip, ipmi_port, username, password) in enumerate(servers, 1):
            logger.info(f"处理第 {i}/{len(servers)} 台服务器: {ip}")
            
            try:
                success, message = self.control_power(ip, ipmi_port, username, password, action)
                results[ip] = (success, message)
                
                # 批量操作时在每台服务器之间稍作停顿
                if i < len(servers):
                    time.sleep(2)
                    
            except Exception as e:
                error_msg = f"处理服务器{ip}时发生异常: {str(e)}"
                logger.error(error_msg)
                results[ip] = (False, error_msg)
        
        success_count = sum(1 for success, _ in results.values() if success)
        logger.info(f"批量操作完成，成功: {success_count}/{len(servers)}")
        
        return results


# 全局IPMI电源控制器实例
power_controller = IPMIPowerController()
