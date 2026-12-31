# 表头常量
TABLE_HEADERS = [
    "ID", "主机名", "IP 地址", "SSH 端口", "IPMI 端口", "用户名", "密码", "品牌", "系统型号", "获取时间", 
    "服务标签", "温度", "风扇转速", "能耗", "电压", "固件版本", "MAC地址", "电源状态", "CPU 信息", 
    "内存信息", "管理口IP", "硬盘信息"
]

# 表头到数据库列名的映射
HEADER_TO_DB_COLUMN_MAP = {
    "ID": "id",
    "主机名": "hostname",
    "IP 地址": "ip_address",
    "SSH 端口": "ssh_port",
    "IPMI 端口": "ipmi_port",
    "用户名": "username",
    "密码": "password",
    "品牌": "brand",
    "系统型号": "system_model",
    "获取时间": "status_update_time",
    "服务标签": "service_tag",
    "温度": "temperature",
    "风扇转速": "fan_speed",
    "能耗": "power_consumption",
    "电压": "voltage",
    "固件版本": "firmware_version",
    "MAC地址": "mac_address",
    "电源状态": "power_state",
    "CPU 信息": "cpu_info",
    "内存信息": "memory_info",
    "管理口IP": "mgmt_ip",
    "硬盘信息": "disk_info"
}

# 可编辑的列索引
EDITABLE_COLUMNS = [1, 2, 3, 4, 5, 6]  # 这些是对应于 “主机名”, “IP 地址”, “SSH 端口”, “IPMI 端口”, “用户名”, “密码”

# 电源状态列的索引
STATUS_COL = 17

# 定时器间隔（毫秒）
TIMER_INTERVAL = 1000