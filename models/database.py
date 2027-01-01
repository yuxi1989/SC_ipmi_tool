"""
数据库模块 - 向后兼容的数据库接口
此模块为了保持向后兼容性而保留，实际数据操作通过repository层完成
"""
from models.repository import get_repository
from utils.logger import logger

# 向后兼容的函数接口

def init_db():
    """初始化数据库 - 已由repository自动完成"""
    get_repository()

def create_connection():
    """创建数据库连接 - 已弃用，建议使用repository"""
    logger.warning("create_connection已弃用，建议使用repository")
    import sqlite3
    from models.config import Config
    return sqlite3.connect(Config.DATABASE_FILE)

def create_table():
    """创建服务器表 - 已由repository自动完成"""
    logger.info("创建服务器表（通过repository）")

def update_table_structure():
    """更新表结构 - 已由repository自动完成"""
    logger.info("更新表结构（通过repository）")

def get_servers():
    """获取所有服务器信息"""
    return get_repository().get_all_servers()

def get_server_by_id(server_id):
    """根据ID获取服务器信息"""
    return get_repository().get_server_by_id(server_id)

def add_server(hostname, ip_address, ssh_port, ipmi_port, username, password, 
               brand=None, system_model=None, status_update_time=None, service_tag=None, 
               temperature=None, fan_speed=None, power_consumption=None, voltage=None, 
               firmware_version=None, mac_address=None, power_state=None, cpu_info=None, 
               memory_info=None, mgmt_ip=None, disk_info=None):
    """添加新的服务器记录"""
    server_data = {
        'hostname': hostname,
        'ip_address': ip_address,
        'ssh_port': ssh_port or '',
        'ipmi_port': ipmi_port or '',
        'username': username,
        'password': password,
        'brand': brand or '',
        'system_model': system_model or '',
        'status_update_time': status_update_time or '',
        'service_tag': service_tag or '',
        'temperature': temperature or '',
        'fan_speed': fan_speed or '',
        'power_consumption': power_consumption or '',
        'voltage': voltage or '',
        'firmware_version': firmware_version or '',
        'mac_address': mac_address or '',
        'power_state': power_state or '',
        'cpu_info': cpu_info or '',
        'memory_info': memory_info or '',
        'mgmt_ip': mgmt_ip or '',
        'disk_info': disk_info or ''
    }
    return get_repository().add_server(server_data)

def import_server(fields):
    """导入一行服务器资料并返回处理结果。"""
    return get_repository().import_server(fields)

def update_server(server_id, **kwargs):
    """更新服务器信息"""
    return get_repository().update_server(server_id, **kwargs)

def update_server_field(server_id, column_name, new_value):
    """更新服务器的指定字段"""
    return get_repository().update_server_field(server_id, column_name, new_value)

def delete_server(server_id):
    """删除服务器记录"""
    return get_repository().delete_server(server_id)

def delete_servers(server_ids):
    """在一次事务中删除选中的服务器。"""
    return get_repository().delete_servers(server_ids)

def clear_servers():
    """清空服务器表"""
    return get_repository().clear_all_servers()