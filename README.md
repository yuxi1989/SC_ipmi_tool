# SC_ipmi_tool

使用 SSH 和 IPMI 查看服务器状态、管理电源及调整风扇转速的桌面工具。项目源码采用 AGPL-3.0-or-later，详见 [LICENSE](LICENSE)。

## 从源码运行

使用 Python 3.12，在虚拟环境中执行：

```bash
python -m pip install -r requirements.txt
python main.py
```

IPMI 功能调用本机安装的 `ipmitool`。将其加入 `PATH`，或将环境变量 `SC_IPMITOOL_PATH` 设为可执行文件的绝对路径，然后启动应用。Windows 请使用与当前系统兼容的版本，并按提供方的说明安装其运行库。服务器列表、Excel 导入导出及 SSH 功能可以独立使用。外部工具的来源和许可见 [第三方依赖说明](THIRD_PARTY.md)。

## 凭据与升级

安装 `requirements.txt` 中的依赖后启动应用。首次打开旧数据库时，应用会在事务内加密已有密码，并把该数据库的密钥保存在当前用户的系统凭据库。凭据库需要可用并已解锁。迁移失败可解锁后重试。单独复制迁移后的 SQLite 文件到其他账号或电脑时，还需要原密钥才能读取密码。

Excel 导出仅包含服务器资料。导入按 IP 地址和 IPMI 端口匹配服务器，空端口按 623 匹配。Excel 中的 ID 是来源数据库的编号。相同记录跳过，字段变化则更新；同一地址和端口已对应多条本地记录时，该行计为失败。空行计入跳过。缺少密码或密码为空时保留已有凭据，新服务器可在“修改服务器”中补填密码。旧版含密码的工作簿仍可导入。升级前导出的文件、日志和备份可能仍含明文凭据。

内置脚本从子进程环境变量 `SC_SERVER_PASSWORD` 读取密码。手动启动脚本时按提示输入密码。自定义脚本也应使用这个变量。

## 离线回归测试

```bash
python -m unittest discover -v
```

## macOS 客户端

在 macOS 上使用当前 Python 环境运行 `python -m PyInstaller --clean --noconfirm main.spec`，产物为 `dist/SC IPMI Tool.app`。Apple Silicon 上的原生 Python 环境构建 arm64 客户端。解压后可将应用拖入“应用程序”。打包客户端将服务器列表、日志和设置保存在 `~/Library/Application Support/SC_IPMI_TOOL/`；Windows 客户端使用 `%LOCALAPPDATA%\SC_IPMI_TOOL\`。旧版数据库需要与其系统凭据库密钥配合使用。

## Windows 打包

在 Windows x64 安装 64 位 Python 3.12，在仓库根目录打开 PowerShell，执行：

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -v
.\.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm main.spec
```

构建完成后，运行 `dist\main\main.exe`。分发时复制整个 `dist\main` 目录，其中包含 Python 和 Qt 运行库、脚本、图标及设备配置。构建输入相对于 `main.spec` 定位。若从其他目录调用，请传入 spec 的完整路径，并用 `--distpath` 指定输出目录。

### 生成安装包

安装 Inno Setup 6，并确认其 `Languages` 目录包含 `ChineseSimplified.isl`。用 Inno Setup 打开仓库根目录下的 `SC_IPMI_TOOL.iss` 并编译；若 `ISCC.exe` 已加入 PATH，也可以运行：

```powershell
ISCC.exe .\SC_IPMI_TOOL.iss
```

安装器从仓库的 `dist\main` 取文件，将 `SC_IPMI_TOOL_Installer_<版本>.exe` 写到仓库根目录。
