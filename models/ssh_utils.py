import re
import warnings
from cryptography.utils import CryptographyDeprecationWarning

# 忽略 CryptographyDeprecationWarning 警告
warnings.filterwarnings("ignore", category=CryptographyDeprecationWarning)

import paramiko
import os
import time
from models.config import Config
from utils.logger import logger
from utils.exceptions import NetworkError, handle_network_operation

class SSHConnection:
    def __init__(self):
        self.client = None
        self.shell = None

    @handle_network_operation("SSH连接")
    def connect(self, ip, ssh_port, username, password):
        """创建并返回一个SSH客户端，已连接到指定的IP地址和端口"""
        logger.info(f"尝试连接SSH服务器: {ip}:{ssh_port}, 用户: {username}")
        
        self.client = paramiko.SSHClient()
        self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        
        try:
            # 建立连接
            self.client.connect(
                ip, 
                port=ssh_port, 
                username=username, 
                password=password, 
                allow_agent=False, 
                look_for_keys=False,
                timeout=Config.SSH_TIMEOUT,
                banner_timeout=Config.SSH_BANNER_TIMEOUT
            )
            
            # 创建交互式shell
            self.shell = self.client.invoke_shell()
            time.sleep(2)  # 等待shell准备就绪
            
            # 清除初始输出
            if self.shell.recv_ready():
                self.shell.recv(4096).decode('utf-8', errors='ignore')

            logger.info(f"SSH连接成功: {ip}:{ssh_port}")
            return True
            
        except paramiko.AuthenticationException as e:
            error_msg = f"SSH认证失败: {ip}:{ssh_port}, 用户: {username}"
            logger.error(error_msg)
            raise NetworkError(error_msg, "SSH认证", e)
            
        except paramiko.SSHException as e:
            error_msg = f"SSH连接失败: {ip}:{ssh_port}, 错误: {str(e)}"
            logger.error(error_msg)
            raise NetworkError(error_msg, "SSH连接", e)
            
        except Exception as e:
            error_msg = f"SSH连接时发生未知错误: {ip}:{ssh_port}, 错误: {str(e)}"
            logger.error(error_msg)
            raise NetworkError(error_msg, "SSH连接", e)

    def execute_command(self, command, timeout=None):
        """在已连接的SSH客户端上执行命令，并返回输出"""
        if timeout is None:
            timeout = Config.SSH_TIMEOUT
            
        if not self.shell:
            error_msg = "SSH Shell未连接"
            logger.error(error_msg)
            return None, error_msg

        logger.debug(f"执行SSH命令: {command}")
        
        try:
            # 发送命令
            self.shell.send(command + '\n')
            time.sleep(1)  # 等待命令执行

            # 读取响应
            output = ""
            start_time = time.time()
            while True:
                if self.shell.recv_ready():
                    chunk = self.shell.recv(4096).decode('utf-8', errors='ignore')
                    output += chunk

                if re.search(r"(?:^|[\r\n])/[^\s<>]+->\s*\Z", output):  # Dell iDRAC 提示符
                    break

                if time.time() - start_time > timeout:
                    error_msg = f"SSH命令超时: {command}"
                    logger.warning(error_msg)
                    return None, "Command timeout"

                time.sleep(0.1)

            # 检查错误
            if "Error:" in output:
                error_msg = f"SSH命令执行错误: {output}"
                logger.error(error_msg)
                return None, output

            logger.debug(f"SSH命令执行成功: {command}")
            return output, ""
            
        except Exception as e:
            error_msg = f"SSH命令执行异常: {command}, 错误: {str(e)}"
            logger.error(error_msg)
            return None, str(e)

    def close(self):
        """关闭SSH连接"""
        try:
            if self.shell:
                self.shell.close()
                self.shell = None
            if self.client:
                self.client.close()
                self.client = None
            logger.info("SSH连接已关闭")
        except Exception as e:
            logger.error(f"关闭SSH连接时出错: {e}")

    def __del__(self):
        """析构函数，确保连接被关闭"""
        self.close()

# 向后兼容的函数
def create_ssh_client(ip, ssh_port, username, password):
    """创建SSH连接的便捷函数"""
    ssh = SSHConnection()
    if ssh.connect(ip, ssh_port, username, password):
        return ssh
    return None

def execute_command(client, command):
    """执行命令的便捷函数"""
    if isinstance(client, SSHConnection):
        return client.execute_command(command)
    return None, "Invalid SSH client"

def close_ssh_client(client):
    """关闭连接的便捷函数"""
    if isinstance(client, SSHConnection):
        client.close()