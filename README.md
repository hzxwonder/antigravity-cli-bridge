<div align="center">

<img src="docs/images/logo.png" alt="Antigravity CLI Bridge Logo" width="96" />

# Antigravity CLI Bridge

**在 Google Gemini Antigravity 中直连 OpenAI Codex CLI、Claude Code 与 DeepSeek Harness，自带实时侧边栏工作台（MCP App）**

[![Antigravity Plugin](https://img.shields.io/badge/Google%20Gemini-Antigravity%20Plugin-4F46E5?style=flat-square&logo=google-gemini&logoColor=white)](https://github.com/hzxwonder/antigravity-cli-bridge)
[![MCP App](https://img.shields.io/badge/MCP%20App-aux__pane%20Workbench-0EA5E9?style=flat-square)](https://github.com/hzxwonder/antigravity-cli-bridge)
[![Agents](https://img.shields.io/badge/CLI-Codex%20%C2%B7%20Claude%20%C2%B7%20DeepSeek-10B981?style=flat-square)](#核心能力)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#1-环境前置要求)
[![License](https://img.shields.io/badge/License-MIT-64748B?style=flat-square)](LICENSE)

**中文** | [English](README.en.md) · [一句话安装](#一句话-prompt-安装) · [为什么选它](#为什么用-antigravity-cli-bridge) · [工作台预览](#工作台界面预览) · [安装教程](#安装教程) · [使用示例](#使用示例)

<br />

<img src="docs/images/banner.png" alt="Antigravity CLI Bridge Banner" width="100%" />

</div>

---

## 一句话 Prompt 安装

将下面这句话直接发给 **Google Gemini Antigravity**，即可自动完成克隆、初始化与本机 CLI 状态检查：

```text
请从 https://github.com/hzxwonder/antigravity-cli-bridge 克隆仓库到 ~/.gemini/config/plugins/agent-cli，复制 .env.example 为 .env 并设为 600 权限，刷新 agent-cli_workbench MCP 服务，然后运行 status 检查本机 codex、claude 和 dsh 的安装与登录状态并引导我完成配置。
```

---

## 为什么用 Antigravity CLI Bridge

| 特色 | 说明 |
| --- | --- |
| **完全适配 Antigravity** | 原生遵循 Antigravity 插件与 MCP Apps 规范。每个对话拥有独立工作台视图；支持点击变更文件直达原生文件预览、一键引用回复回对话，以及在侧栏原位继续追问。 |
| **自带实时工作台界面** | 调用外部模型时自动展开右侧 `aux_pane`。内建流式 Markdown 渲染、折叠工具日志、Token 用量与缓存命中率统计、深浅双主题，以及可收起和拖拽缩放的三档自适应侧栏。 |
| **随装随用** | 发送顶部一句话 Prompt 即可自动完成部署与环境体检。自动发现本机已安装的 `codex`、`claude`、`dsh` 及其原生登录态和默认模型配置，开箱即跑。 |
| **简洁省上下文** | 外部代理的实时流式输出与详细工具调用过程留在右侧工作台展示；Antigravity 主对话只接收精简的最终回复、Native Session ID 与核心耗时状态。 |

---

## 工作台界面预览

| 浅色模式 · 完整详情卡 + 代码复制栏 | 深色模式 · 运行中实时流式输出与计时 |
| :---: | :---: |
| ![浅色工作台完整视图](docs/images/workbench-full-light.png) | ![深色工作台实时运行视图](docs/images/workbench-dark-live.png) |

| 极简图标栏（拖拽至窄宽度自动切换） | 侧栏直接新建 Agent 会话 |
| :---: | :---: |
| ![极简图标栏视图](docs/images/workbench-rail.png) | ![新建会话弹窗视图](docs/images/workbench-new-session.png) |

---

## 核心能力

1. **按模型前缀自动路由**
   - `gpt`、`codex`、`o1`、`o3`、`o4` → 调用 **OpenAI Codex CLI**（`run codex`）
   - `claude` → 调用 **Claude Code**（`run claude`）
   - `deepseek` → 调用 **DeepSeek Harness**（`run dsh`）
   - `gemini` → 由 **Antigravity** 原生处理
2. **自动展开侧边栏工作台（MCP App）**
   - 通过私有 SQLite WAL 数据库同步实时运行状态。
   - 调用启动后，Antigravity 自动打开侧边栏 `aux_pane`，实时显示 Markdown 回复、折叠工具日志、Token 用量与缓存命中率。
3. **严格按对话隔离**
   - 每个 Antigravity 对话（`ANTIGRAVITY_CONVERSATION_ID`）绑定独立工作台视图与独立侧栏宽度偏好。
   - 每个新对话默认展示自身运行记录。使用顶部下拉框可切换查看历史对话。
4. **可收缩与拖拽缩放的三档自适应侧边栏**
   - 点击收起按钮或向左拖到底可收起侧边栏。双击分割线可在极简图标栏与完整详情卡之间切换。
   - `58px–108px`（`rail`）：方形品牌图标瓷贴 + 呼吸状态点 + 序号。
   - `109px–205px`（`compact`）：两行紧凑列表（名称、状态、模型与耗时）。
   - `>= 206px`（`full`）：完整卡片（含两行 Prompt 预览、轮次徽章、搜索框与状态筛选）。
5. **高效率协作交互**
   - **增量渲染**：流式更新仅刷新变动节点，保留选中文本与已展开的工具面板。
   - **一键操作**：代码块带语言栏与「复制代码」按钮；文件变更卡片点击后直接调用 Antigravity 原生文件视图打开；支持「引用到对话」与侧栏底部直接续聊。
   - **原生会话续接与命令审查**：`--session-id` 校验原始工作目录锁；Claude Code 支持 `--claude-auto-review` 命令逐条过审；输出与日志自动脱敏密钥。

---

## 安装教程

### 1. 环境前置要求

- 操作系统：macOS 或 Linux
- 宿主：Google Gemini Antigravity（支持插件与 MCP Apps）
- Python：3.9 或更高版本
- 可选：`tmux`（用于 `--terminal` 独立终端查看日志）

### 2. 安装插件

#### 方式 A：在 Antigravity 中一句话安装（推荐）

复制本页顶部的「一句话 Prompt」发送给 Antigravity，按提示完成即可。

#### 方式 B：在终端手动安装

1. 克隆仓库到 Antigravity 全局插件目录：

```bash
git clone https://github.com/hzxwonder/antigravity-cli-bridge.git ~/.gemini/config/plugins/agent-cli
```

2. 创建私有配置文件并收紧权限：

```bash
cp ~/.gemini/config/plugins/agent-cli/.env.example ~/.gemini/config/plugins/agent-cli/.env
chmod 600 ~/.gemini/config/plugins/agent-cli/.env
```

3. 校验本地环境：

```bash
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py status
```

4. 如你在当前 Antigravity 窗口中安装，请在 **MCP Servers** 设置中刷新或重启 `agent-cli_workbench`（或新开一个 Antigravity 对话即可自动加载）。

---

### 3. 安装与配置各家 CLI Harness

按需安装你要使用的本机 CLI。

#### A. OpenAI Codex CLI（`codex`）

1. 全局安装 Codex CLI（需要 Node.js 18+）：

```bash
npm install -g @openai/codex@latest
```

2. 登录或配置认证（二选一）：
   - **ChatGPT 账号模式**：在终端运行 `codex login` 完成授权，`.env` 保持 `CODEX_AUTH=auto`。
   - **API Key 模式**：在 `~/.gemini/config/plugins/agent-cli/.env` 中设置 `CODEX_AUTH=api` 与 `CODEX_API_KEY`（如使用中转或自定义端点，补充 `CODEX_BASE_URL`）。
3. **默认模型继承**：当 `.env` 中的 `CODEX_DEFAULT_MODEL` 与 `CODEX_DEFAULT_EFFORT` 留空时，插件自动读取 `~/.codex/config.toml` 中的 `model` 与 `model_reasoning_effort`。

#### B. Claude Code（`claude`）

1. 安装 Claude Code CLI：

```bash
curl -fsSL https://claude.ai/install.sh | bash
```

或使用 npm 安装：

```bash
npm install -g @anthropic-ai/claude-code
```

2. 登录或配置认证（二选一）：
   - **官方账号模式**：在终端运行 `claude auth login` 完成登录，`.env` 保持 `CLAUDE_CODE_AUTH=auto`。
   - **API Key / 网关模式**：在 `.env` 中设置 `CLAUDE_CODE_AUTH=api`、`CLAUDE_CODE_API_KEY` 与可选 `CLAUDE_CODE_BASE_URL`。若网关使用 Bearer Token 鉴权，补充 `CLAUDE_CODE_KEY_HEADER=bearer`（默认为 `x-api-key`）。

#### C. DeepSeek Harness（`dsh`）

1. 按 DeepSeek Harness（ACP）官方说明安装 `dsh` 二进制，确保支持 `dsh --profile acp`。
2. 登录或配置认证（二选一）：
   - **原生凭据模式**：通过 `dsh` 本机向导完成模型与凭据配置，`.env` 保持 `DSH_AUTH=auto`。
   - **API Key 模式**：在 `.env` 中设置 `DSH_AUTH=api`、`DSH_API_KEY` 与可选 `DSH_BASE_URL`（支持在 `DSH_DEFAULT_MODEL` 中使用 `provider/model` 区分同名模型）。

---

### 4. 配置 `.env` 与运行交互向导

交互式配置向导会在本地终端以隐藏输入方式写入 `.env`，并自动设为 `0600` 权限：

```bash
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py setup
```

只重新配置某一个代理：

```bash
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py setup --agent codex
```

| 认证模式 | 行为说明 |
| --- | --- |
| `auto` | 自动查找 CLI 并沿用原生登录态。填写了该代理的 `API_KEY` 或 `BASE_URL` 时自动切换为 `api` 模式。 |
| `account` | Codex 与 Claude Code 强制使用各自账号登录态，并自动剥离环境中的 API Key 变量。 |
| `api` | 强制从 `.env` 或对应环境变量读取 Key 与 Base URL。 |

---

## 使用示例

### 在 Antigravity 对话中自然调用

安装后，直接在 Antigravity 对话里说出需求与模型即可：

- `用 gpt-5.4 (high) 帮我 review 当前项目的改动，只给建议不改文件`
- `让 Claude Code (sonnet) 检查 src/auth/ 的并发安全问题`
- `用 DeepSeek 帮我分析这个报错日志的根因`
- `打开 Agent 工作台`

### 命令行直接测试

```bash
# 查看三家 CLI 状态与当前默认配置
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py status

# 调用 Codex（只读沙盒并同步侧边栏工作台）
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py run codex \
  --cwd /path/to/project \
  --model gpt-5.4 \
  --effort high \
  --codex-sandbox read-only \
  --workbench \
  --prompt "Review recent changes and list potential bugs."

# 按原生 Session ID 续接同一工作目录的会话
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py run codex \
  --cwd /path/to/project \
  --session-id <NATIVE_SESSION_ID> \
  --workbench \
  --prompt "Apply the fix for item 2."
```

---

## 目录结构与本地存储

```text
~/.gemini/config/plugins/agent-cli/
├── plugin.json                        # Antigravity 插件清单
├── mcp_config.json                    # 注册 agent-cli_workbench MCP App 服务
├── .env.example                       # 环境变量示例模板
├── assets/
│   ├── logo.svg                       # 插件矢量图标
│   ├── markdown-it-15.0.3.min.js      # 本地离线 Markdown 渲染器（MIT）
│   └── markdown-it-LICENSE.txt        # markdown-it 开源许可
├── docs/images/
│   ├── logo.png                       # 仓库图标（512×512 PNG）
│   ├── banner.png                     # README 头图与展示卡片
│   └── workbench-*.png                # 工作台实拍界面截图
├── workbench/
│   ├── agent_mcp.py                   # MCP App 服务端（aux_pane & global）
│   └── workbench.html                 # 自适应侧边栏工作台 UI
└── skills/agent-cli/
    ├── SKILL.md                       # Antigravity 路由与调用规范
    ├── references/setup.md            # 详细配置与审查机制参考
    └── scripts/
        ├── agent_cli.py               # CLI 统一调用入口
        ├── agent_config.py            # 配置发现、认证检测与 setup 向导
        ├── agent_progress.py          # 流式事件解析与 tmux 监控
        ├── agent_store.py             # SQLite WAL 实时状态存储
        └── claude_review.py           # Claude Code 命令逐条审查代理
```

- **本机私有存储**：`.env`、进度日志与 `workbench.sqlite3` 保存在本机插件目录，权限设为 `0600` / `0700`。
- **密钥自动脱敏**：`agent_cli.py` 与 `agent_progress.py` 会将已配置的 Key 与 Token 在输出、错误详情、进度日志与工作台记录中统一替换为 `[redacted]`。
- **离线渲染**：工作台前端使用随包内置的 `markdown-it` 渲染 Markdown。

---

## 开源许可

本项目基于 [MIT License](LICENSE) 开源。内置的 `markdown-it` 遵循 [assets/markdown-it-LICENSE.txt](assets/markdown-it-LICENSE.txt)（MIT）。
