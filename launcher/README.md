# Apotheosis Fluent 启动器

一个《杀戮尖塔》风格的桌面启动器：暗色尖塔夜景、余烬与星点背景；可切换浅色羊皮纸/晨曦主题。
界面使用 [PyQt-Fluent-Widgets](https://github.com/zhiyiYo/PyQt-Fluent-Widgets) 的 PyQt6 版本
（`PyQt6-Fluent-Widgets 1.11.3`，导入名 `qfluentwidgets`），所有 Fluent 控件和背景画都是本目录新增的。

![首页 · 暗色尖塔背景](docs/home-dark.png)

浅色模式使用羊皮纸/晨曦背景与深色墨线尖塔：

![首页 · 浅色羊皮纸主题](docs/home-light.png)

搜索与模型页会实时显示 full 搜索缺少的环境，并保留 NumPy 搜索的全部调参：

![搜索与模型 · 暗色主题](docs/search-dark.png)

## 打开方式

- 双击项目根目录的 **`launch-gui.cmd`**。
- 如果窗口打不开，运行 **`run-launcher-debug.cmd`**：它使用带控制台的 Python，会显示 Python 异常。
- 界面库位于 `launcher_libs/`；缺失或损坏时运行一次 **`setup-launcher.cmd`** 重新安装。
  不需要系统 Python、uv 或额外的虚拟环境，启动器本身也使用项目的 `runtime\python\pythonw.exe`。

启动器本身不启动游戏；点击底部的 **启动 Apotheosis** 才会运行真实的 `sts_bridge.play`。
实际命令始终显示在“运行日志”页，点击前就能预览。

## 可以设置什么

| 页面 | 内容 |
| --- | --- |
| **开始** | 进阶 A0–A20、种子（留空随机/生成随机）、Your play / Autoplay、`--delay`、完整流程 / 仅 Act1 / 到 Act3 结束、窗口大小（预设或自定义 WxH），以及六项状态摘要 |
| **恢复对局** | `--resume RUN_DIR --floor N`、`--after-fight`、`--resume-save FILE`；自动扫描 `runs/bridge` 的最近运行并列出原版游戏存档入口 |
| **搜索与模型** | `--search`（off / combat / all / full / 自定义类型表达式）、`--search-device`、所有 NumPy 搜索调参、Torch 目录/recipe/Torch Python；实时显示 full 搜索缺少的环境 |
| **历史路线 UI** | `--history-route` 开关与 `.run` 路径；列出最近 50 条铁甲战士标准对局，一键填入其种子、进阶并启用地图路线 |
| **环境路径** | `game.json` 的 `game_jar`、`java`、`modthespire`、`basemod`、`communicationmod`，可选 `rngfix`、`bridge_mod`、`launcher`、`game_dir`；启动 Agent 的 Python；`SELFSTS_*` 环境变量覆盖 |
| **高级参数** | `--mode`、`--policy`、`--actions`、`--model`、`--policy-seed`、`--character`、`--seed-long`、`--name`、`--timeout`、`--fps`、`--pause`、`--hud`、`--hud-procs`、`--rng-fix`、`--predict` / `--predict-auto`、`--advisor`、`--recover`、`--refusal-resync`、`--recover-check*`、各种 BooleanOptional 开关，以及“跳过手柄 DirectInput 初始化（兼容补丁）” |
| **运行日志** | 完整命令预览（含环境变量）、复制命令、实时 stdout/stderr、文件日志；停止会结束整个游戏进程树 |

启动器覆盖的是 `python -m sts_bridge.launch`（由 `sts_bridge.play` 进入）当前帮助里列出的全部 59 个选项；
部分选项是二选一/互斥的，所以按使用场景分散在不同页面。`--full-run` 与 `--advisor` 也会显式发送，便于命令预览一目了然。
`sts_bridge.play` 仍负责它原有的默认策略 `--policy net` 与随机种子逻辑；启动器传入的参数会覆盖对应默认值。
对于恢复模式，种子/进阶/流程范围按项目规则不发送，而由存档决定。

## 实用的行为

- **默认配置**：A20、随机种子、Your play（网络给建议，可按 P 交接）、1 秒自动操作间隔、完整流程至心脏、搜索 off、历史路线 UI off。
- **状态校验**：种子格式、数值范围、16:9 窗口、种子/路线匹配、恢复模式的互斥项、是否找到完整搜索所需文件等会在底部给出提示；有错误时不会启动。 
- **自动识别**：环境路径页的“自动识别游戏与模组”会运行项目自带的 `setup_game.py`，并重新填充路径。
- **存储**：普通参数存到项目根目录的 `launcher_config.json`；游戏路径写到 `game.json`；每次启动日志写入 `launcher_logs/launch-*.log`。
- **主题**：默认暗色（尖塔夜景）；高级参数 → 界面外观可切换浅色（羊皮纸晨曦）或跟随系统。
- **关闭保护**：游戏/Agent 运行中不能关闭启动器；先点“停止”（Windows 用 `taskkill /T /F` 结束整棵进程树），或等待 `sts_bridge.play` 退出。
- **环境变量覆盖**：`SELFSTS_GAME_JSON`、`SELFSTS_GAME_DIR`、`SELFSTS_MOD_JAR`、`SELFSTS_LAUNCH_JAR`、`SELFSTS_LANGUAGE` 都会附加到这次启动的子进程环境，不修改系统环境。

## DirectInput / kotlin.jar 故障与完整性标签

2026-12-24 排查到的两个现象——游戏窗口激活后报
`Win32InputManager::Win32InputManager >> Not able to init DirectX8 Input!`，
以及 ModTheSpire 报 `Failed to unpack /kotlin.jar (拒绝访问)`——有同一个原因：
项目所在的 `D:\文档\program\github` 文件夹被设置了 **Low Mandatory Level**
（强制完整性标签）。启动器用的 `runtime\python.exe` 继承了 Low，运行后进程只有
Low 完整性；它启动的游戏 Java 也是 Low，既写不了普通 `%TEMP%\ModTheSpire`，
也无法成功初始化 DirectInput（直接调用 `DirectInput8Create` 返回 `0x80004005`）。

修复：以管理员运行项目根目录的 **`fix-permissions.cmd`**（会自动请求 UAC），
它只把项目及其工作区文件夹的完整性标签设为 Medium。也可以手动运行：

```powershell
icacls "D:\文档\program\github" /setintegritylevel "(OI)(CI)M"
```

修复后，`icacls runtime\python\python.exe` 应显示 Medium。此时
`DirectInput8Create` 返回 0，游戏日志恢复 `[CONTROLLER] Utilizing DirectInput`
和正常的 `%TEMP%\ModTheSpire\kotlin.jar` 解包，不需要修改 Windows 文件或重装游戏。

可选的兼容补丁：高级参数页有“跳过手柄 DirectInput 初始化（兼容补丁）”开关，
默认关闭。开启时启动器设 `SELFSTS_SKIP_CONTROLLER=1`，`launch.py` 给 JVM 加
`-Dselfsts.skipcontroller=1`；SelfStsBridge 27 的 `ControllerBypass` 在首帧前把
`CInputHelper.initializedController` 设为 true，跳过 `Controllers.getControllers()`
的本地调用。键盘和鼠标不受影响，开启时游戏手柄不可用。它只是保险：
完整性标签修复后，关闭该开关的普通 DirectInput 路径也已实测成功。

## Full 搜索说明

`--search full` 需要两部分（当前项目目录默认没有预装）：

1. 安装了 torch 的独立解释器（默认 `.venv-torch\Scripts\python.exe`），例如在项目目录运行：
   `UV_PROJECT_ENVIRONMENT=.venv-torch uv sync --group bridge-torch`
2. `models\torch\` 里的 `pi3c10.pt`、`Wp3c10.pt`、`vp_c10.pt`（从 Releases 下载），以及已有的 `recipe_full.json`。

“搜索与模型”页的状态区和“查看 Full 搜索准备方法”按钮会说明还缺哪些文件；没准备好时启动器会阻止选择 full 的启动。
NumPy 的 `combat` / `all` / 自定义表达式不需要 torch。

## 自测

```powershell
runtime\python\python.exe -m unittest launcher.tests.test_core -v
```

测试覆盖默认推荐参数、帮助里全部 59 个选项的可生成性、种子/路线/恢复/搜索/窗口校验等。
`launcher_config.json` 与截图预览在正常使用中不会写回项目源码。
