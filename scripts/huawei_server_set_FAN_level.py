import sys
from getpass import getpass
import os
import warnings
from cryptography.utils import CryptographyDeprecationWarning
import paramiko
import time

# 忽略 CryptographyDeprecationWarning
warnings.filterwarnings("ignore", category=CryptographyDeprecationWarning)

def create_ssh_client(ip, ssh_port, username, password):
    """创建SSH客户端连接"""
    try:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        transport = paramiko.Transport((ip, ssh_port))

        # 尝试连接并设置超时时间
        transport.connect(username=username, password=password)

        # 手动添加旧版的密钥交换算法
        transport._preferred_kex = (
            'diffie-hellman-group14-sha1',
            'diffie-hellman-group-exchange-sha1',
            'diffie-hellman-group1-sha1'
        )

        client._transport = transport
        return client
    except Exception as e:
        print(f"[ERROR] SSH连接失败: {e}")
        sys.exit(1)

def execute_command(client, command, timeout=10):
    """通过交互式shell执行命令并清理冗余输出"""
    try:
        shell = client.invoke_shell()
        shell.settimeout(timeout)

        # 发送命令
        shell.send(command + '\n')
        time.sleep(3)  # 增加等待时间，确保命令执行完成

        # 读取命令输出
        output = ""
        for _ in range(3):
            if shell.recv_ready():
                output += shell.recv(1024).decode()
            time.sleep(1)

        # 清理冗余的命令回显和目录警告信息
        lines = output.splitlines()
        clean_output = [
            line.strip() for line in lines
            if not (line.startswith(command) or "Could not chdir to home directory" in line or "iBMC:/" in line or line.strip() == "")
        ]
        return "\n".join(clean_output), ""
    except Exception as e:
        print(f"[ERROR] 命令执行失败: {e}")
        sys.exit(1)

def close_ssh_client(client):
    """关闭SSH客户端连接"""
    if client:
        client.close()

def set_fan_speed(ip, ssh_port, username, password, fan_level=40):
    """通过SSH调整华为服务器的风扇转速"""
    print(f"[INFO] 开始设置华为服务器风扇转速: {ip}:{ssh_port}")
    print(f"[INFO] 目标风扇速度: {fan_level}%")
    
    client = create_ssh_client(ip, ssh_port, username, password)
    if not client:
        print(f"[ERROR] SSH连接失败: {ip}:{ssh_port}")
        sys.exit(1)

    try:
        print("[INFO] 检查当前风扇模式...")
        # 验证当前风扇模式
        command = "ipmcget -d faninfo"
        output, error = execute_command(client, command, timeout=15)
        if error:
            print(f"[ERROR] 检查风扇模式时出错: {error}")
            sys.exit(1)
        
        print(f"[INFO] 当前风扇信息: {output}")

        print("[INFO] 设置风扇模式为手动...")
        # 设置风扇模式为手动
        command = "ipmcset -d fanmode -v 1 100000000"
        output, error = execute_command(client, command, timeout=15)
        if error:
            print(f"[ERROR] 设置风扇模式为手动时出错: {error}")
            sys.exit(1)

        # 设置风扇速率比（注意：最低为20）
        if fan_level < 20:
            fan_level = 20
            print(f"[WARNING] 风扇速度过低，自动调整为20%")
        
        print(f"[INFO] 设置风扇转速为 {fan_level}%...")
        command = f"ipmcset -d fanlevel -v {fan_level}"
        output, error = execute_command(client, command, timeout=15)
        if error:
            print(f"[ERROR] 设置风扇转速时出错: {error}")
            sys.exit(1)

        print("[INFO] 验证风扇设置结果...")
        time.sleep(2)  # 等待设置生效
        
        # 验证设置结果
        command = "ipmcget -d faninfo"
        output, error = execute_command(client, command, timeout=15)
        if error or not output.strip():
            print(f"[ERROR] 设置命令已发送，但未取得风扇回读：{error or '设备返回空响应'}")
            sys.exit(1)
        print(f"[INFO] 目标风扇转速：{fan_level}%，设备回读：\n{output}")

    finally:
        close_ssh_client(client)

# 修改部分：从命令行获取参数
if __name__ == "__main__":
    if len(sys.argv) not in (4, 5):
        print("Usage: python huawei_server_set_FAN_level.py <ip> <ssh_port> <ssh_username> [fan_level]")
        sys.exit(1)

    ip = sys.argv[1]
    ssh_port = int(sys.argv[2])
    ssh_username = sys.argv[3]
    ssh_password = os.environ.pop("SC_SERVER_PASSWORD", None) or getpass("服务器密码: ")
    fan_level = int(sys.argv[4]) if len(sys.argv) > 4 else 40

    set_fan_speed(ip, ssh_port, ssh_username, ssh_password, fan_level)