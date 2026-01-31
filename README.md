# 内网信息展示机 (Kiosk Display)

一个使用FastAPI管理Chromium展示本地HTML内容的信息展示系统，专为CachyOS+Plasma+Wayland环境设计。

## 功能特性

- 通过FastAPI后端管理Chromium Kiosk模式
- 支持定时切换展示本地HTML内容
- 使用JavaScript前端控制器实现无缝内容切换（无需重启浏览器）
- 使用History API管理浏览历史
- 使用systemd-inhibit防止屏幕熄灭
- 提供REST API用于远程控制
- 系统状态监控
- Web管理面板，可视化操作所有功能
- 消除Chromium自动化控制提示
- 自动HTTP服务器提供内容文件（解决浏览器安全策略限制）

## 系统要求

- CachyOS (或其他Linux发行版)
- Plasma桌面环境 + Wayland
- Chromium浏览器
- Python 3.13+
- systemd (用于屏幕管理)

## 安装和运行

### 1. 环境准备

确保系统已安装所需依赖：

```bash
# 安装Chromium
sudo pacman -S chromium  # CachyOS/Arch Linux

# 安装uv (Python包管理器)
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. 项目设置

```bash
# 克隆或下载项目
cd /path/to/koisk

# 安装依赖
uv sync
```

### 3. 配置

编辑 `config.yaml` 文件以配置展示内容和参数：

```yaml
# 服务器配置
host: "0.0.0.0"
port: 8000

# 展示内容配置
content_directory: "./static/html"  # 内容目录，相对路径基于此目录
content_list:
  - "/absolute/path/to/your/slides.html"  # 绝对路径
  - "relative_file.html"                  # 相对于content_directory的相対路径
  - "../other_dir/info.html"              # 相对于content_directory的相対路径
display_duration: 30  # 每个内容显示秒数

# Chromium配置
chromium_path: "/usr/bin/chromium"
chromium_args:
  - "--kiosk"
  - "--disable-infobars"
  - "--no-sandbox"
  - "--disable-dev-shm-usage"
  - "--disable-extensions"
  - "--disable-plugins"

# 屏幕管理配置
use_systemd_inhibit: true
systemd_inhibit_args:
  - "--what=sleep:idle:shutdown"
  - "--mode=block"
```

#### 关于HTML文件路径的说明

在 `config.yaml` 中，你可以使用三种方式指定HTML文件路径：

1. **绝对路径**：以 `/` 开头的路径，例如 `/home/user/my-slides/index.html`
2. **相对路径**：相对于 `content_directory` 的路径，例如 `slides.html` 或 `subfolder/presentation.html`
3. **波浪号路径**：以 `~` 开头的路径，例如 `~/my-presentations/index.html`，会被自动展开为用户主目录

当使用相对路径时，系统会将其与 `content_directory` 组合，形成完整路径。例如：
- `content_directory: "/home/user/presentations"`
- `content_list: ["reveal/index.html"]`
- 最终路径将是 `/home/user/presentations/reveal/index.html`

波浪号路径会被自动展开为用户主目录，例如：
- `~/00works/shareslide/reveal/cn399317.html`
- 会被展开为 `/home/user/00works/shareslide/reveal/cn399317.html` (假设用户主目录是 `/home/user`)

**注意**：系统会自动启动一个专用的HTTP服务器来提供这些内容文件，以解决浏览器对 `file://` 协议的安全限制。

### 4. 运行

```bash
# 启动服务
uv run python main.py

# 或使用uv可执行脚本
uv run kiosk
```

服务启动后，将在指定端口上运行API服务器，并启动Chromium Kiosk模式显示内容。

**重要说明**：系统会自动启动两个HTTP服务器：
1. 主服务器（默认端口8000）：提供API和管理界面
2. 内容服务器（动态端口）：专门提供内容文件（解决浏览器对file://协议的安全限制）

Chromium将打开一个特殊的控制器页面（revealdisplay.html），该页面使用JavaScript管理内容切换。

## API 接口

- `GET /` - Web管理面板（可视化操作界面）
- `GET /api/status` - 获取系统状态
- `POST /api/content/switch` - 手动切换内容（记录切换请求，实际切换由前端JavaScript处理）
- `POST /api/config/update` - 更新配置（需要重启服务才能生效）
- `POST /api/schedule/update` - 更新内容列表和显示时长（已弃用）
- `POST /api/kiosk/restart` - 重启Kiosk浏览器
- `POST /api/screen/wake` - 唤醒屏幕
- `POST /api/service/stop` - 停止服务（关闭Kiosk和清理资源）
- `POST /api/service/restart` - 重启整个服务
- `POST /api/schedule/enable` - 启用调度（由前端JavaScript处理）
- `POST /api/schedule/disable` - 禁用调度（由前端JavaScript处理）

**注意**：内容切换功能现在主要由前端JavaScript控制器（revealdisplay.html）处理，API主要用于记录切换请求和状态管理。

## Web管理面板

访问 `http://<your-ip>:<port>/` 可以使用可视化管理面板，支持：
- 实时系统状态监控（CPU、内存、磁盘使用率）
- Kiosk浏览器运行状态
- 当前显示内容信息
- 调度状态（当前内容、剩余时间等）
- 内容编排：可以为每个内容文件单独设置播放时间
- 编辑内容列表：增删改内容文件和播放时间
- 更新配置：保存到yaml文件并通知前端更新
- 重启Kiosk浏览器
- 唤醒屏幕
- 停止/重启整个服务

## 系统架构

### 新架构概述

系统现在采用前后端分离的架构：

1. **FastAPI后端**：
   - 提供API服务和管理界面
   - 启动专用的内容HTTP服务器
   - 控制Chromium浏览器实例

2. **内容HTTP服务器**：
   - 专门提供内容文件（HTML、CSS、JS等）
   - 解决浏览器对`file://`协议的安全限制
   - 由FastAPI后端自动启动和管理

3. **revealdisplay.html前端控制器**：
   - 位于Chromium浏览器中
   - 使用iframe显示内容
   - 通过JavaScript实现内容切换
   - 使用History API管理浏览历史
   - 实现定时切换和循环播放功能

### 内容切换工作原理

1. FastAPI后端将内容列表和显示时长作为URL参数传递给revealdisplay.html
2. revealdisplay.html解析URL参数获取内容列表
3. JavaScript控制器按设定的时间间隔自动切换内容
4. 切换通过更改iframe的src属性实现
5. History API用于管理浏览历史，支持浏览器前进后退功能

## 使用场景

此项目适用于将旧笔记本电脑改造成信息展示机，例如：
- 办公室公告板
- 商店产品展示
- 会议日程展示
- 数据仪表板

## 故障排除

### 常见问题

1. **Chromium启动失败**
   - 检查Chromium是否已正确安装
   - 确认 `chromium_path` 配置正确

2. **内容切换失败**
   - 确认HTML文件路径存在且可访问
   - 检查文件权限

3. **屏幕自动熄灭**
   - 确认systemd-inhibit正常工作
   - 检查 `systemd_inhibit_args` 配置

4. **浏览器安全策略错误**
   - 确认内容文件可通过HTTP服务器访问
   - 检查浏览器控制台是否有跨域或安全策略错误

### 日志查看

运行服务时，会输出详细的日志信息，可用于排查问题：
- FastAPI服务器日志显示在控制台
- 内容HTTP服务器日志也会输出到控制台
- Chromium浏览器控制台日志可通过开发者工具查看

## 注意事项

- 确保配置文件中的HTML路径正确
- 在Wayland环境下，systemd-inhibit用于防止屏幕熄灭，参数为 `--what=sleep:idle:shutdown`
- 可根据需要调整Chromium启动参数以优化性能
- 如果systemd-inhibit不可用，系统会自动使用备用方法防止屏幕熄灭
- 内容切换功能现在由前端JavaScript控制器处理，无需重启浏览器
- Chromium顶部的自动化控制提示已被消除
- 系统会自动启动专用的HTTP服务器来提供内容文件，以解决浏览器安全策略限制