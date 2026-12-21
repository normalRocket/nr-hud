# NR HUD

> 本人：因为我完全不懂代码所以这是一个除了ui设计全是vibe coding的项目 仓库也由我的agent（deepseek）维护 所以表现可能不会特别理想 请特别注意

一个面向《星际公民》（Star Citizen）的第三方遥测 HUD：把游戏内置的 Game Telemetry gRPC 数据画成两套可选风格的屏幕 HUD，并支持头部追踪。

当前版本：**v0.3.11**

> 非官方项目，与 Cloud Imperium Games（CIG）无关。《星际公民》及相关名称、商标归其各自所有者所有。

## 示例图

- 冷战 HUD：`examples/01_hud_modern.png`
- 星际公民 3.2x（经典）HUD：`examples/02_hud_legacy.png`
- 手机横屏仪表盘（局域网广播页）：`examples/03_mobile_dashboard.png`

## 特性

- **两套 HUD**
  - **冷战 HUD**（`modern`）：米格-29 风格绿色磷光排版，盾量 / 速度 / 加力 / 高度竖条、航向带、左右两列竖排无框告警字、G 值 / 峰值 / G-SAFE、FLARE / CHAFF 余量、加力输出圆环。
  - **星际公民 3.2x（经典）**（`legacy`）：黄绿单色，弯曲网格变形，滑动速度刻度尺，加力条 / 储量百分比，高度 / 过载 / G-SAFE，氢油 / 量子油，锁定灯 / FLARE / CHAFF。
  - 两套风格的尺寸、X/Y 偏移、主题色独立保存；面板内 R/G/B 实时改色、透明度、FOV 等可调。
- **GPU 合成层**：窗口用 GLFW + OpenGL 全屏透明置顶窗。HUD 内容 20 Hz 栅格化成纹理，平移与滚转 60 Hz 只在顶点着色器里改矩阵，不重画内容；`WS_EX_LAYERED | WS_EX_TRANSPARENT` 鼠标穿透。
  - 若 OpenGL 初始化失败，会自动退回原来的 Tk 透明窗后备方案。
- **头部追踪**：只读 opentrack 的 FreeTrack 2.0 Enhanced 共享内存（`FT_SharedMem`），可调垂直 FOV、平滑时间常数、三轴反转。
- **自动隐藏**：游戏暂停菜单（`game.menu_open`）打开时隐藏；前台窗口进程不是配置的游戏进程（默认 `StarCitizen.exe`，可在面板里改）时隐藏。
- **调整时不被挡**：前台是 NR HUD 自己（控制面板）时不会隐藏 HUD，方便对照着调位置和大小。
- **断线保留最后一帧**：遥测断开时 SSE 会立即推送断线状态；横屏仪表盘保留最后收到的画面，BOOST 位置改为 4 Hz 闪烁的 `SIGNAL LOST`，高度尺窗口上方显示垂直速度，重新连上后自动恢复。
- **局域网 HTML 广播**：内置 HTTP 服务，提供 `/api/state` 与 `/events`（SSE），页面标题 `TELEMETRY RELAY`。手机竖屏/桌面沿用信息卡片页；手机横屏自动切换成 SVG 仪表盘（顶部位置/用户/余额(缩写)/船型/ETA/距离，液晶分段速度条与 BOOST 条、量子/氢气分段竖条、左侧起落架/大灯/ESP/耦合/巡航状态、右侧会滑动的高度带（当前高度固定在正中）/FLARE/G 值/G-SAFE/CHAFF、加大加宽的单排 10 个警告灯分两组无标题）。仪表盘配色跟随当前 HUD 风格颜色自动派生。
- **演示预览**：不需要启动游戏即可用假数据预览 HUD。
- **单文件 exe**：C# 小启动器内嵌 PyInstaller onedir 包，首次运行解到 `%LOCALAPPDATA%\NRHUD\app-<版本>`；配置优先用启动器旁边的 `config.json`，没有就用 `%LOCALAPPDATA%\NRHUD\config.json`，升级版本不会丢口令和设置。

## 环境要求

- Windows 10 / 11（64 位）
- Python 3.10+（开发与测试使用 Python 3.13）
- 仅使用源码运行时需要安装依赖；用打包好的 exe 不需要 Python
- 游戏：在 `Options → Comms → Game Telemetry` 开启遥测，并把面板里的遥测地址、口令填成游戏显示的值
- 头部追踪（可选）：opentrack，输出协议选 **FreeTrack 2.0 Enhanced**

## 从源码运行

```powershell
# 在仓库根目录
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

第一次运行会在 `main.py` 旁生成 `config.json`。遥测口令可以在控制面板里填，也可以写进 `config.json` 的 `passphrase`。

单文件 `NRHUD.exe`：启动器同目录如果有 `config.json` 就优先用它；没有的话用 `%LOCALAPPDATA%\NRHUD\config.json`（写不进去时是 exe 旁的 `NRHUD_data\config.json`），这样换新版本不会把配置和口令弄丢；第一次升级时会自动从旧 `app-*` 目录里找最新的 `config.json` 迁过去。打包脚本优先用仓库下的 `.venv\Scripts\python.exe`，没有才退回 PATH 里的 `python`。

## 打包

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\build.ps1
```

脚本用 `--onedir` 打包到 `dist\NRHUD\`，压缩成 `dist\NRHUD-win64.zip`，再用系统自带的 `csc.exe` 把 `packaging\launcher.cs` 编译成单文件 `dist\NRHUD.exe`（内嵌上面这个 zip）。发布单文件时发 `dist\NRHUD.exe` 即可：它首次运行会把内容解到 `%LOCALAPPDATA%\NRHUD\app-<版本>`，之后直接启动里面的 `NRHUD.exe`，不依赖 PyInstaller 的临时目录；如果该位置写不进去，就退到 exe 同级的 `NRHUD_data\app-<版本>`。也可以直接发 zip，解压整个文件夹后运行。

可选字体：把仪表盘字体放到 `hud\assets\font.otf`，打包时会一起带进 exe 并通过 `/font.otf` 提供给网页；仓库默认不带这个字体文件。

等价命令：

```powershell
python -m PyInstaller --noconfirm --onedir --noconsole --name NRHUD `
  --distpath "$PWD\dist" --workpath "$PWD\build_tmp_onedir" --specpath "$PWD\build_tmp_onedir" `
  --collect-all grpc --collect-all google.protobuf --collect-all glfw --collect-all moderngl `
  --paths "$PWD" "$PWD\main.py"
```

产物是 `dist\NRHUD\NRHUD.exe`（旁边有 `_internal` 文件夹），把 `config.json` 放在 exe 同目录即可。不要用 `--onefile` + `--runtime-tmpdir` 的本机绝对路径——它会被写死进 bootloader，换到别的电脑会报错；有些机器的 TEMP 解压也会失败，`--onedir` 没有这些问题。

## 使用说明

1. 启动游戏并开启 Game Telemetry。
2. 运行 `NRHUD.exe`（或 `python main.py`）。
3. 在控制面板里填遥测地址（默认 `127.0.0.1:2942`）、口令，点击连接。
4. 勾选「启用 HUD 覆盖」；进入驾驶座后 HUD 会出现。也可以勾选「演示预览」先看假数据效果。
5. 头瞄：启动 opentrack 并选择 FreeTrack 2.0 Enhanced；面板里调 FOV、轴反转与平滑。

### 常用配置项（`config.json`）

| 键 | 说明 |
|---|---|
| `telemetry_target` / `passphrase` | 游戏遥测地址与口令（口令不要提交到版本库） |
| `game_process` | 游戏可执行文件名（默认 `StarCitizen.exe`）；前台不是它时隐藏 HUD |
| `hud_style` | `modern`（冷战 HUD）或 `legacy`（经典 3.2x） |
| `coldwar_scale` / `coldwar_offset_x` / `coldwar_offset_y` | 冷战 HUD 的尺寸与偏移 |
| `legacy_scale` / `legacy_offset_x` / `legacy_offset_y` | 经典 HUD 的尺寸与偏移 |
| `hud_color` / `legacy_color` | 两套 HUD 的主题基色（`#rrggbb`） |
| `hud_opacity` | HUD 整体透明度 0.1–1.0 |
| `hud_curvature` | 经典 HUD 的弯曲强度 0–1 |
| `fov` | 头部追踪用垂直 FOV（度） |
| `headtrack_enabled` / `head_sign_yaw` / `head_sign_pitch` / `head_sign_roll` | 头部追踪总开关与三轴方向 |
| `hud_smooth` | 头部数据一阶指数平滑时间常数（秒），0 为关闭 |
| `http_port` | 局域网 HTML 广播端口 |

## 已知限制

- Game Telemetry API 不提供的信息不会显示在 HUD 上：例如热诱齐射数量、武器弹药余量、目标距离 / 相对速度等。
- 经典 3.2x 风格右侧的武器弹药绿框因此没有实现。
- HUD 图形用 Pillow 栅格化，直线、多边形没有额外抗锯齿（与原 Tk 版观感接近）。
- 头部追踪数据不做角度滤波（仅做时间平滑），人不在镜头前时 opentrack 数据可能饱和。
- 局域网广播没有鉴权，只在可信局域网里开启。

## 项目结构

```
main.py            控制面板、App、60 Hz 快循环、20 Hz 慢刷新
hud/
  overlay.py       HudRenderer / LegacyHudRenderer / Tk 后备 / OverlayWindow
  gl_renderer.py   PillowCanvas、GLPresenter（GLFW + OpenGL 合成层）
  telemetry.py     gRPC 遥测客户端与 Store
  headtrack.py     FreeTrack 共享内存读取与头部到 HUD 的变换
  foreground.py    前台窗口进程名检测（非游戏进程时隐藏 HUD）
  http_server.py   HTTP / SSE 广播
  webui.py         广播网页
  demo.py          演示假数据
sc/
  game/telemetry/v1/   由 protobuf 生成的 Python gRPC 桩代码
preview.py         用 Tk 窗口快速预览一帧 HUD
selftest_overlay.py 短暂显示透明 HUD 并测 CPU 占用
build.ps1          PyInstaller 打包脚本
packaging/launcher.cs  单文件启动器源码（内嵌 onedir 压缩包）
```

## 许可

[MIT](LICENSE)
