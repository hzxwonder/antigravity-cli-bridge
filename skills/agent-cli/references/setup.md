# Agent CLI 配置（Antigravity 插件版）

需要 macOS 或 Linux、Python 3.9+，以及你想调用的 CLI（`claude`、`dsh`、`codex`、`pi`）。配置向导运行在本机终端。各 CLI 自己管理登录和会话，运行时需要访问相应的本机会话目录和服务。

```bash
python3 ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py status
python3 ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py setup
```

## ~/.gemini/config/plugins/agent-cli/.env

下例复用三家的本地认证。Claude 和 DSH 有预填模型和 effort；Codex 在留空时自动继承 `~/.codex/config.toml` 中的 `model` 与 `model_reasoning_effort`（未配置 effort 时回落到 `medium`）。

```dotenv
CLAUDE_CODE_AUTH=auto
CLAUDE_CODE_DEFAULT_MODEL=sonnet
CLAUDE_CODE_DEFAULT_EFFORT=medium

DSH_AUTH=auto
DSH_DEFAULT_MODEL=deepseek-chat
DSH_DEFAULT_EFFORT=high

CODEX_AUTH=auto
CODEX_DEFAULT_MODEL=
CODEX_DEFAULT_EFFORT=

PI_AUTH=auto
PI_PROVIDER=google-ai-ultra
PI_PREFER_FOR_GEMINI_SUBAGENT=auto
PI_PREFER_FOR_GPT=auto
PI_DEFAULT_MODEL=
PI_DEFAULT_EFFORT=high
```

每个前缀（`CLAUDE_CODE`、`DSH`、`CODEX`、`PI`）均支持 `AUTH`、`BIN`、`BASE_URL`、`API_KEY`、`DEFAULT_MODEL` 和 `DEFAULT_EFFORT`。例如 `CODEX_BIN=/path/to/codex`。命令行的 `--model` 和 `--effort` 优先，其次是 `.env` 文件、同名进程环境变量、可识别的原生默认设置，最后才是预填值。

| 模式 | 行为 |
| --- | --- |
| `auto` | 自动找 CLI。沿用原生认证，包括登录态、DSH 本地凭据及 CLI 原有环境变量。填写了该代理的 `API_KEY` 或 `BASE_URL` 时，选择 API 模式。 |
| `account` | Claude 和 Codex 使用自身账号登录态（剥离 API Key 环境变量）。DSH 沿用原生凭据和 provider。可将 skill 的 `API_KEY` 和 `BASE_URL` 留空。 |
| `api` | 从该代理的配置读取 Key 和可选 Base URL。Key 也可以由该 CLI 自己的环境变量提供。 |

- **Claude Code** 的 API endpoint 要兼容 Anthropic Messages。使用 Bearer 认证的网关可加 `CLAUDE_CODE_KEY_HEADER=bearer`，默认是 `x-api-key`。在需要登录时运行 `claude auth login`。
- **DSH** 的 API 模式对应 `deepseek-official` 路由。模型和 effort 必须出现在 DSH ACP 提供的选项里。可用 `provider/model` 消除同名模型歧义。若用 DeepSeek 官方适配器，常见 effort 是 `off`、`low`、`high`、`max`。API 模式会给 DSH 传入本次调用的设置副本。原生 YAML 如需合并，使用本机已有的 PyYAML 或 Ruby 标准库。
- **Codex CLI** 的 `account` 模式复用 `codex login` 保存的 ChatGPT 账号登录态（`~/.codex/auth.json`），并在子进程中清除 `CODEX_API_KEY`、`OPENAI_API_KEY` 与 `OPENAI_BASE_URL`。`api` 模式会传入 `CODEX_API_KEY`（同时同步 `OPENAI_API_KEY`），并在配置了 `CODEX_BASE_URL`（或原生 `OPENAI_BASE_URL` / `config.toml` 的 `openai_base_url`）时通过 `-c openai_base_url=...` 注入自定义端点。推理强度通过 `-c model_reasoning_effort=...` 传递（如 `low`、`medium`、`high`、`xhigh`、`max` 等）。沙盒模式可通过 `--codex-sandbox {read-only,workspace-write,danger-full-access}` 按需覆盖；省略时沿用 Codex 原生默认设置。
- **Pi (`pi` · Google AI Ultra & OpenAI)** 可通过 `npm install -g @earendil-works/pi-coding-agent` 安装，并按需执行 `pi auth login google-ai-ultra`（Google 订阅）和 `pi auth login openai --api-key`（OpenAI Key）。初始化或自然语言切换时通过 `agent_cli.py gemini-route --set-prefer-pi true|false` 与 `agent_cli.py gpt-route --set-prefer-pi true|false` 分别写入 `PI_PREFER_FOR_GEMINI_SUBAGENT` 与 `PI_PREFER_FOR_GPT`。配额冷却按 provider 独立存储在 `.agent-cli/pi-quota.json`，Google 失败时自动回落原生 Antigravity Gemini，OpenAI 失败时自动回落 Codex CLI；可用 `--clear-quota-cooldown` 手动清除。

## Antigravity 侧栏工作台（MCP App）

插件内置 `agent-cli_workbench` MCP App 服务（`workbench/agent_mcp.py`），在 Antigravity 右侧边栏（`aux_pane`）和左侧栏全局入口（`global`）提供 **Agent 工作台**：

- **零常驻守护进程**：`agent_cli.py` 与 MCP App 通过私有 SQLite WAL 数据库（`~/.gemini/config/plugins/agent-cli/.agent-cli/workbench.sqlite3`，权限 `0600`）实时同步，不需要开机自启服务或本地 HTTP 端口。
- **自动弹出与聚焦**：在 Antigravity 对话中执行 `agent_cli.py run ... --workbench`（默认开启）后，脚本会立即输出 `workbench` 事件；主代理随后调用 `agent_cli_open_workbench(scope, session_id)` 即可在右侧边栏自动展开并实时流式渲染 Markdown 回复、折叠工具日志、Token 用量与运行状态。
- **侧栏直接追问与引用**：在工作台底部输入框可直接向当前 Agent 会话续聊（自动复用其原生 `session_id`），也可以一键将某条回复「引用到对话」或复制原生 `session_id`。
- **更新后重启服务**：若升级过插件脚本，可在 **MCP Servers** 设置中重启 `agent-cli_workbench`。

## 会话

| Agent | 新会话 | 按 ID 续接 |
| --- | --- | --- |
| Claude Code | `--print` 和新的 `--session-id` | `--resume ID` |
| DSH | `dsh --profile acp` 的 `session/new` | 同一 CLI 的 `session/resume` |
| Codex CLI | `codex exec --json --cd DIR` | `codex exec resume --json ID`（同原工作目录） |
| Pi (Gemini) | `pi -p --mode json --provider google-ai-ultra` | `--session-id ID`（同原工作目录） |

续接时使用创建会话的工作目录和原生终端配置。会话由各自 CLI 保存。脚本会在 `~/.gemini/config/plugins/agent-cli/.agent-cli/<agent>/` 记录已成功调用的会话 ID 和工作目录，避免误用不同目录续接。

## Claude Code 自动模式与命令审查

需要 Claude 实际运行 Shell 时，在用户授权的工作目录中用 `run claude --cwd /path/to/working-copy --claude-auto-review`。脚本传入 Claude 原生 `--permission-mode auto`，并在本轮临时设置里要求 Bash / PowerShell 命令先过审。普通文件工具仍走 Claude 自己的权限。只有 `pwd`、`ls -la` 等少数完整、无复合操作的只读命令直接通过。未能确认进入 auto 时停止，不改用更宽权限。

异步启动并定期通过 `manage_task`（`status`）查看标准错误日志。收到 `agent-cli-approval` 时核对完整命令、工作目录、重定向、子命令、脚本内容与用户授权。用单独的命令提交审查：

```sh
python3 ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py review --socket /path/from-event/check.sock <<'DECISION'
{"ticket":"<ticket from the event>","decision":"allow"}
DECISION
```

拒绝用 `"deny"`。票据只消费一次，默认 120 秒过期；无决定时该命令不执行。

## Live progress and terminals

Agent CLI 默认不限制一轮的总运行时间（省略 `--timeout` 或传 `--timeout 0`）。需要手动结束时，取消启动该轮的后台任务（`manage_task` `kill`）。`--terminal` 仍可在独立的 `agent-cli-progress` tmux 服务中开启终端查看窗口：

```bash
tmux -L agent-cli-progress attach -t '=agent-cli-<run>'
```
