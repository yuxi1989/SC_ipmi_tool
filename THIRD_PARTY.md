# 第三方依赖

## ipmitool

IPMI 查询、电源控制和 IPMI 风扇控制通过子进程调用用户安装的 ipmitool。公开源码和默认打包配置均不包含 ipmitool 可执行文件或其配套的 Cygwin、OpenSSL、zlib DLL。用户可以通过系统包管理器或已知来源的发行包单独安装。

ipmitool 的源码和许可证由上游维护。Windows 发行包可能附带不同的运行库；如果自行重新分发，请按所选发行包的版本、组成和随附许可核对相关要求。[ipmitool 上游源码](https://github.com/ipmitool/ipmitool) · [上游 COPYING](https://github.com/ipmitool/ipmitool/blob/master/COPYING) · [Cygwin 许可说明](https://cygwin.com/licensing.html)

## Python 和 Qt

Python 包由使用者根据 [requirements.txt](requirements.txt) 安装，各依赖适用其自身许可。制作二进制发行版时，请按实际构建环境核对随包分发的 Python、Qt、PyQt5 和其他库的版本、许可证及随附声明。
