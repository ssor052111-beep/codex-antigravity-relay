# Codex Antigravity Relay

在 Windows 和 Linux 上，把同一个项目的任务从 Codex 接到 Antigravity，也可以反向接力。选中已保存的本地会话，Relay 会把最后一条请求、近期对话和 Git 状态整理到剪贴板。切到另一个工具，在同一项目的新对话里粘贴即可继续。

Hand off a coding task between Codex and Antigravity on Windows or Linux. Pick a saved local session, copy its context, and paste it into the other agent.

[Windows 快速开始](#windows) · [Linux 安装](#linux) · [最新预览版](https://github.com/ssor052111-beep/codex-antigravity-relay/releases)

![Windows 演示：选择 Codex 会话并查看生成的交接内容](docs/windows-handoff-demo.gif)

演示使用 Windows 会话选择器和模拟会话，最后一幕为示例粘贴界面。

[下载 39 秒中文有声演示（MP4）](https://github.com/ssor052111-beep/codex-antigravity-relay/releases/download/v0.2.0/relay-douyin-yunxi.mp4)

## 安装

### Linux

需要 Linux、Python 3.8 或更新版本、Git，以及和桌面会话匹配的剪贴板工具。图形会话选择器使用 `zenity`，桌面通知使用可选的 `notify-send`。

在 Ubuntu 或 Debian 的 X11 桌面，可安装这些依赖：

```sh
sudo apt install python3 git zenity xclip libnotify-bin
```

在 Wayland 桌面安装 `wl-clipboard` 以提供 `wl-copy`。目前实测环境是 Linux GNOME/X11，Wayland 支持尚未实测。

从 GitHub 仓库首页选择 **Code → Download ZIP** 并解压，也可以用该页面的 HTTPS 地址克隆仓库。进入下载的目录后运行：

```sh
chmod +x agent-relay
./agent-relay --help
```

### Windows

需要 Windows 10/11、Python 3.8 或更新版本（需包含标准库 `tkinter`，官方安装包默认自带）以及 Git。剪贴板、图形会话选择器与桌面通知均通过系统原生能力实现，无需额外安装第三方依赖。

克隆或下载解压仓库后，在 PowerShell 中运行：

```powershell
python .\agent-relay --help
```

## 第一次交接

下面以项目目录为例（Linux 如 `/home/you/projects/demo`，Windows 如 `C:\Users\you\projects\demo`），换成你已经在 Codex 中打开并有本地会话的项目目录。

Linux：

```sh
./agent-relay /home/you/projects/demo --pick --print
```

Windows（PowerShell）：

```powershell
python .\agent-relay "C:\Users\you\projects\demo" --pick --print
```

在列表里选择原来的 Codex 会话。终端会显示交接预览。去掉 `--print` 就会复制到剪贴板。在 Antigravity 打开同一个项目和 Git 工作树，将交接内容粘贴到新对话并发送。

反向操作时，在命令后加上 `--source antigravity`，然后把内容粘贴到 Codex。部分 Antigravity 会话没有工作目录信息，请在选择窗口确认会话标题和目标目录。

## 绑定快捷键

### Linux（GNOME）

在 GNOME 打开 **设置 → 键盘 → 查看和自定义快捷键 → 自定义快捷键**，分别添加两个命令。把命令里的脚本和项目路径换成自己的绝对路径，并为每个方向设置一个空闲的组合键。

**Codex → Antigravity**

```sh
"/home/you/tools/agent-relay/agent-relay" "/home/you/projects/demo" --source codex --pick --notify
```

**Antigravity → Codex**

```sh
"/home/you/tools/agent-relay/agent-relay" "/home/you/projects/demo" --source antigravity --pick --notify
```

### Windows（内置全局快捷键 / 桌面快捷方式）

仓库内置了无控制台黑框的全局快捷键监听入口 `agent-relay-hotkey.pyw`，默认绑定两个快捷键：
- **`Ctrl + Alt + 7`**：Codex → Antigravity
- **`Ctrl + Alt + 8`**：Antigravity → Codex

在 PowerShell 启动后台快捷键监听（可加入 Windows 启动项开机自启）：

```powershell
pythonw .\agent-relay-hotkey.pyw "C:\Users\you\projects\demo"
```

如需自定义按键，也可传入 `--codex-hotkey` 和 `--antigravity-hotkey`（如 `ctrl+alt+9`）。

如果不希望后台常驻监听，也可以用 `agent-relay.pyw` 创建两个桌面快捷方式，在快捷方式 **属性 → 快捷键** 里设置 `Ctrl + Alt + 7` 和 `Ctrl + Alt + 8`：
- **Codex → Antigravity**：`pythonw.exe "C:\path\to\codex-antigravity-relay\agent-relay.pyw" "C:\Users\you\projects\demo" --source codex --pick --notify`
- **Antigravity → Codex**：`pythonw.exe "C:\path\to\codex-antigravity-relay\agent-relay.pyw" "C:\Users\you\projects\demo" --source antigravity --pick --notify`

日常使用时，按快捷键、选会话、切到另一个 Agent 粘贴。上次成功复制的会话会排在列表最前。每条快捷键绑定一个项目目录，可以为常用项目分别配置。

## 交接内容和历史回查

一次交接包含最后一条用户请求、最近十条消息、当前 Git 状态，以及从较早用户消息中选出的初始请求和最多六条可能涉及约束或决定的原话。筛选依赖措辞。遇到前后冲突的要求时，核对后续消息。

交接末尾带有本地回查命令。接手的 Agent 可以把其中的“关键词”换成具体词，搜索所选会话。搜索返回最近十二条命中的片段。例如：

```sh
./agent-relay /home/you/projects/demo --source antigravity --list
./agent-relay /home/you/projects/demo --source antigravity --session SESSION_ID --print
./agent-relay /home/you/projects/demo --source antigravity --session SESSION_ID --search '登录接口'
```

Codex 的记录来自 `${CODEX_HOME:-~/.codex}/sessions`。Antigravity 的记录来自 `~/.gemini/antigravity/conversation_summaries.db` 的本地搜索索引，也可用 `AGENT_RELAY_ANTIGRAVITY_DB` 指定数据库路径。若提示索引尚未包含最新请求，等 Antigravity 更新索引后重试。

Agent Relay 在本地运行，无需 API 密钥。粘贴的内容可能包含项目路径和私有对话，发送前可以在接收方输入框检查。当前支持 Codex 和 Antigravity 中已保存的消息，工具输出和模型内部上下文缓存不在交接范围内。

## 卸载

删除自己添加的桌面快捷键，然后移除下载的项目目录。若要清除上次会话选择记录：
- Linux：删除 `${XDG_STATE_HOME:-~/.local/state}/agent-relay`
- Windows：删除 `%LOCALAPPDATA%\agent-relay`

## 测试

Linux：

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

Windows（PowerShell）：

```powershell
python -B -m unittest discover -s tests -v
```

测试覆盖会话选择、取消、索引滞后、会话日志写入中断、早期约束提取和关键词回查，使用临时仓库和模拟会话数据。

## 许可证

[MIT](LICENSE)
