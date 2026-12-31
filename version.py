# version.py
SOFTWARE_VERSION = "SC_IPMI_TOOL v0.21 - Developer: zhuxiaoyu"

# 更新内容
UPDATE_CONTENT = """
版本更新和功能改进：

v0.21:
- 修复线程安全问题，解决macOS上GUI组件在工作线程中创建导致的崩溃
- 改进异常处理机制，增加主线程检查避免跨线程GUI操作
- 优化IPMI状态查询功能，确保总是返回有效的状态信息
- 移除Dell SSH启用IPMI管理员功能，简化代码结构
- 修复STATUS_COL常量定义错误，确保状态正确显示
- 增强错误信号机制，改进用户错误反馈体验
- 统一配置管理，增加设备特定的IPMI电源操作配置
- 重构数据访问层，添加统一的日志系统

v0.20:
- 优化导出逻辑bug
"""