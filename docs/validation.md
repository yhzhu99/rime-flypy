# 验证范围与已知边界

配置整理日期：2026-11-13。

## 已执行的本地验证

- Windows 已安装的小狼毫 0.17.4 / librime 1.17.0 加载仓库配置副本，验证左右 Shift 单按都固定英文、原始编码上屏且不重复；长按及 Shift+A 不误切换（含反查方案）。连续 100 次快速输入 `Hello`、切中文输入「你好」、再切英文输入 `X`，延后读取提交结果，均为 `Hello你好X`。另验证字母松键不重复输入、快捷键仍直通、F13 固定中文、Escape 取消编码、Lua 日期翻译器，以及应用会话间的模式同步和上屏内容隔离。这些引擎测试不代替各应用实测。
- Windows 映射合并函数在 PowerShell 7 和 Windows PowerShell 5.1 通过：无旧值、重复应用、保留无关映射、替换指定源键、拒绝畸形数据及重复源键。测试不写注册表。
- Windows API 确认扫描码 `0064` 对应 `VK_F13`，小狼毫源码有对应 F13 翻译；当前电脑注册表包含目标五条映射。
- 公共 YAML、词库/方案/Lua 引用以及 Linux/macOS 的键位一致性检查通过。
- Windows 改用系统自带的 Segoe UI/微软雅黑，配置不再依赖用户字体安装。验证包括字体家族可枚举、字体可加载、分别包含拉丁/中文字形，以及部署后编译配置与服务重启；最终候选窗口外观仍需使用时观察。
- 外观测试覆盖 Windows/macOS 不下载或安装字体、不写字体状态，三平台预览无写入，以及 IBus 只读/锁定设置、并发编辑保护、保存检查和受保护的恢复。
- 新电脑入口的文件部署测试在临时目录执行，覆盖预览无写入、备份与恢复、忽略本机状态文件、重复部署、并发/后续编辑保护、恢复路径越界和配置专用模式不调用系统工具。

## 持续集成

`.github/workflows/validate.yml` 执行三类检查：

1. Windows、Ubuntu、macOS 的 Python 配置及部署行为检查；Windows 另运行映射行为测试和安装器脚本的无写入预览；Windows/macOS 临时 runner 检查系统字体家族及中英文字形，不安装额外字体；Linux 临时 D-Bus 会话实际保存 Sans 16 等 IBus 设置，并用发行版字体及 fontconfig 检查 Sans 的中英文回退。
2. 下载固定版本、校验 SHA-256 的官方 librime 和小狼毫包，仅解压到工作目录，不安装输入法，在临时 Rime 用户目录测试桌面和 iPhone 方案的真实引擎行为。
3. 构建固定提交的 keyd，用 `keyd check` 验证配置语法。不启动 keyd 服务，也不接管 CI 键盘。

## 尚未验证的部分

- Windows 系统映射需要重启；本次没有自动重启，因此未完成物理右 Alt 到实际应用中文上屏的端到端验收。
- 没有在本机或 CI 中执行新电脑安装器的 `-Apply`，也没有通过新入口重新改动当前电脑。官方安装包的散列与解压后引擎由 CI 核对；全新系统安装/启用仍需实际验收。
- Linux 未在桌面会话中验证 keyd → IBus → 应用的完整链路。
- macOS 未在真实 Mac 上启用 Karabiner/鼠须管进行验收。CI 的 macOS 配置检查不等于桌面实测。
- F13 只对当前已选中的 Rime 生效。其他输入源、系统快捷键冲突、不接受输入法事件的窗口及远程桌面可能改变结果，需要按实际环境检查。
- 共用 Lua 同步同一 Rime 服务内各会话的中英文状态，已通过真实多会话引擎验证。macOS/IBus 桌面端仍需确认输入源及焦点事件；不同服务进程、其他用户和系统安全输入框不在该同步范围。

## 实现依据

- [librime 固定语言选择 PR #1015](https://github.com/rime/librime/pull/1015)
- [小狼毫更新内核的讨论 #1692](https://github.com/rime/weasel/issues/1692)
- [小狼毫 F13 键码翻译](https://github.com/rime/weasel/blob/0.17.4/WeaselTSF/KeyEvent.cpp)
- [鼠须管键码翻译](https://github.com/rime/squirrel/blob/master/sources/MacOSKeyCodes.swift)
- [keyd 配置与命令说明](https://github.com/rvaiya/keyd/blob/master/docs/keyd.scdoc)
- [Karabiner Complex Modifications](https://karabiner-elements.pqrs.org/docs/manual/configuration/configure-complex-modifications/)

- [鼠须管全局状态讨论 #145](https://github.com/rime/squirrel/issues/145)：仅移除应用默认模式不足以同步各会话，因此本仓库使用共用 Lua 实现。
