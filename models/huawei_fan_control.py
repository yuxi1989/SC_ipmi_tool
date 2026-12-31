"""
华为服务器风扇控制模块
提供安全的SSH连接和风扇控制功能，避免GUI相关问题
"""
import warnings
from cryptography.utils import CryptographyDeprecationWarning
import paramiko
import time
from typing import Tuple
from utils.logger import logger
from utils.exceptions import NetworkError, handle_network_operation
from models.config import Config

# 忽略 CryptographyDeprecationWarning
warnings.filterwarnings("ignore", category=CryptographyDeprecationWarning)


class HuaweiFanController:
    """华为服务器风扇控制器"""
    
    def __init__(self):
        self.ssh_timeout = Config.SSH_TIMEOUT
        self.command_timeout = 15
    
    def _create_ssh_client(self, ip: str, ssh_port: int, username: str, password: str) -> paramiko.SSHClient:
        """创建SSH客户端连接"""
        try:
            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            
            # 连接参数
            connect_kwargs = {
                'hostname': ip,
                'port': ssh_port,
                'username': username,
                'password': password,
                'timeout': self.ssh_timeout,
                'allow_agent': False,
                'look_for_keys': False
            }
            
            # 对于老旧的华为服务器，可能需要特殊的SSH配置
            transport = paramiko.Transport((ip, ssh_port))
            transport.connect(username=username, password=password)
            
            # 手动添加旧版的密钥交换算法（华为服务器兼容性）
            transport._preferred_kex = (
                'diffie-hellman-group14-sha1',
                'diffie-hellman-group-exchange-sha1',
                'diffie-hellman-group1-sha1'
            )
            
            client._transport = transport
            logger.info(f"SSH连接成功: {ip}:{ssh_port}")
            return client
            
        except Exception as e:
            error_msg = f"SSH连接失败: {ip}:{ssh_port}, 错误: {str(e)}"
            logger.error(error_msg)
            raise NetworkError(error_msg, "SSH连接", e)
    
    def _execute_command(self, client: paramiko.SSHClient, command: str, timeout: int = None) -> Tuple[str, str]:
        """通过交互式shell执行命令并清理冗余输出"""
        if timeout is None:
            timeout = self.command_timeout
            
        try:
            shell = client.invoke_shell()
            shell.settimeout(timeout)
            
            logger.debug(f"执行华为服务器命令: {command}")
            
            # 发送命令
            shell.send(command + '\n')
            time.sleep(3)  # 增加等待时间，确保命令执行完成
            
            # 读取命令输出
            output = ""
            for _ in range(3):
                if shell.recv_ready():
                    output += shell.recv(1024).decode('utf-8', errors='replace')
                time.sleep(1)
            
            # 清理冗余的命令回显和目录警告信息
            lines = output.splitlines()
            clean_output = [
                line.strip() for line in lines
                if not (line.startswith(command) or 
                       "Could not chdir to home directory" in line or 
                       "iBMC:/" in line or 
                       line.strip() == "")
            ]
            
            result_output = "\n".join(clean_output)
            logger.debug(f"命令执行结果: {result_output}")
            
            shell.close()
            return result_output, ""
            
        except Exception as e:
            error_msg = f"命令执行失败: {command}, 错误: {str(e)}"
            logger.error(error_msg)
            return "", error_msg
    
    @handle_network_operation("华为风扇控制")
    def set_fan_speed(self, ip: str, ssh_port: int, username: str, password: str, fan_level: int = 40) -> Tuple[bool, str]:
        """
        通过SSH调整华为服务器的风扇转速
        
        :param ip: 服务器IP
        :param ssh_port: SSH端口
        :param username: 用户名
        :param password: 密码
        :param fan_level: 风扇速度百分比 (20-100)
        :return: (是否成功, 详细信息)
        """
        logger.info(f"开始设置华为服务器风扇转速: {ip}:{ssh_port}, 目标速度: {fan_level}%")
        
        # 验证风扇速度范围
        if fan_level < 20:
            fan_level = 20
            logger.warning("风扇速度过低，自动调整为20%")
        elif fan_level > 100:
            fan_level = 100
            logger.warning("风扇速度过高，自动调整为100%")
        
        client = None
        try:
            # 1. 创建SSH连接
            client = self._create_ssh_client(ip, ssh_port, username, password)
            
            # 2. 验证当前风扇模式
            logger.info("检查当前风扇模式...")
            command = "ipmcget -d faninfo"
            output, error = self._execute_command(client, command)
            
            if error:
                error_msg = f"检查风扇模式时出错: {error}"
                logger.error(error_msg)
                return False, error_msg
            
            logger.debug(f"当前风扇信息: {output}")
            
            # 3. 设置风扇模式为手动
            logger.info("设置风扇模式为手动...")
            command = "ipmcset -d fanmode -v 1 100000000"
            output, error = self._execute_command(client, command)
            
            if error:
                error_msg = f"设置风扇模式为手动时出错: {error}"
                logger.error(error_msg)
                return False, error_msg
            
            # 4. 设置风扇速率比
            logger.info(f"设置风扇转速为 {fan_level}%...")
            command = f"ipmcset -d fanlevel -v {fan_level}"
            output, error = self._execute_command(client, command)
            
            if error:
                error_msg = f"设置风扇转速时出错: {error}"
                logger.error(error_msg)
                return False, error_msg
            
            # 5. 验证设置结果
            logger.info("验证风扇设置结果...")
            time.sleep(2)  # 等待设置生效
            
            command = "ipmcget -d faninfo"
            output, error = self._execute_command(client, command)
            
            if error:
                error_msg = f"验证风扇设置时出错: {error}"
                logger.warning(error_msg)
                # 验证失败不一定是致命错误，继续执行
            
            success_msg = f"华为服务器 {ip} 风扇转速设置成功: {fan_level}%"
            logger.info(success_msg)
            
            if output:
                success_msg += f"\n验证结果: {output}"
            
            return True, success_msg
            
        except NetworkError:
            raise
        except Exception as e:
            error_msg = f"设置华为服务器风扇转速时发生异常: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
            
        finally:
            if client:
                try:
                    client.close()
                    logger.debug("SSH连接已关闭")
                except Exception as e:
                    logger.warning(f"关闭SSH连接时出错: {e}")
    
    def get_fan_info(self, ip: str, ssh_port: int, username: str, password: str) -> Tuple[bool, str]:
        """
        获取华为服务器风扇信息
        
        :param ip: 服务器IP
        :param ssh_port: SSH端口  
        :param username: 用户名
        :param password: 密码
        :return: (是否成功, 风扇信息)
        """
        logger.info(f"获取华为服务器风扇信息: {ip}:{ssh_port}")
        
        client = None
        try:
            # 创建SSH连接
            client = self._create_ssh_client(ip, ssh_port, username, password)
            
            # 获取风扇信息
            command = "ipmcget -d faninfo"
            output, error = self._execute_command(client, command)
            
            if error:
                error_msg = f"获取风扇信息时出错: {error}"
                logger.error(error_msg)
                return False, error_msg
            
            logger.info("风扇信息获取成功")
            return True, output
            
        except NetworkError:
            raise
        except Exception as e:
            error_msg = f"获取华为服务器风扇信息时发生异常: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
            
        finally:
            if client:
                try:
                    client.close()
                except Exception as e:
                    logger.warning(f"关闭SSH连接时出错: {e}")


# 全局华为风扇控制器实例
huawei_fan_controller = HuaweiFanController()
