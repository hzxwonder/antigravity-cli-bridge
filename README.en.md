<div align="center">

<img src="docs/images/logo.png" alt="Antigravity CLI Bridge Logo" width="96" />

# Antigravity CLI Bridge

**Run OpenAI Codex CLI, Claude Code, and DeepSeek Harness inside Google Gemini Antigravity with a live side-pane MCP App workbench**

[![Antigravity Plugin](https://img.shields.io/badge/Google%20Gemini-Antigravity%20Plugin-4F46E5?style=flat-square&logo=google-gemini&logoColor=white)](https://github.com/hzxwonder/antigravity-cli-bridge)
[![MCP App](https://img.shields.io/badge/MCP%20App-aux__pane%20Workbench-0EA5E9?style=flat-square)](https://github.com/hzxwonder/antigravity-cli-bridge)
[![Agents](https://img.shields.io/badge/CLI-Codex%20%C2%B7%20Claude%20%C2%B7%20DeepSeek-10B981?style=flat-square)](#core-features)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#1-prerequisites)
[![License](https://img.shields.io/badge/License-MIT-64748B?style=flat-square)](LICENSE)

[中文](README.md) | **English** · [1-Prompt Install](#one-sentence-prompt-install) · [Highlights](#why-antigravity-cli-bridge) · [Screenshots](#workbench-screenshots) · [Installation](#installation) · [Usage](#usage-examples)

<br />

<img src="docs/images/banner.png" alt="Antigravity CLI Bridge Banner" width="100%" />

</div>

---

## One-Sentence Prompt Install

Paste this prompt into **Google Gemini Antigravity** to clone the plugin, create `.env`, refresh the MCP server, and inspect your local CLI harnesses:

```text
Clone https://github.com/hzxwonder/antigravity-cli-bridge into ~/.gemini/config/plugins/agent-cli, copy .env.example to .env with mode 600, refresh the agent-cli_workbench MCP server, run status to inspect codex, claude, and dsh, and guide me through any missing login or configuration.
```

---

## Why Antigravity CLI Bridge

| Highlight | What It Delivers |
| --- | --- |
| **Native Antigravity Fit** | Follows Antigravity plugin and MCP App conventions directly. Each conversation keeps its own workbench view and opens changed files natively. You can quote replies into chat or send follow-up turns directly. |
| **Built-In Live Workbench UI** | Opens the `aux_pane` workbench when an external model starts. Renders streaming Markdown replies, collapsible tool logs, token counts, cache hit rates, light/dark themes, and a collapsible three-tier sidebar. |
| **Ready on First Install** | Installs from one Antigravity prompt. Detects installed `codex`, `claude`, and `dsh` binaries, active logins, and local default model settings automatically. |
| **Focused Chat Context** | Streams tool logs and live output into the side-pane workbench. Returns final replies, native session IDs, and key telemetry to the main Antigravity conversation. |

---

## Workbench Screenshots

| Light Mode · Full Cards and Code Copy Bar | Dark Mode · Live Streaming and Timer |
| :---: | :---: |
| ![Light Workbench Full View](docs/images/workbench-full-light.png) | ![Dark Workbench Live View](docs/images/workbench-dark-live.png) |

| Rail Mode · Adaptive Narrow Icon Bar | Modal · Start a New Session in the Side Pane |
| :---: | :---: |
| ![Rail Icon Bar View](docs/images/workbench-rail.png) | ![New Session Modal View](docs/images/workbench-new-session.png) |

---

## Core Features

1. **Model-Prefix Routing**
   - `gpt`, `codex`, `o1`, `o3`, and `o4` route to **OpenAI Codex CLI** (`run codex`).
   - `claude` routes to **Claude Code** (`run claude`).
   - `deepseek` routes to **DeepSeek Harness** (`run dsh`).
   - `gemini` stays native inside **Antigravity**.
2. **Automatic Side-Pane MCP App Workbench**
   - The CLI wrapper writes live events to a private SQLite WAL database.
   - When a run starts, Antigravity opens the `aux_pane` workbench to show streaming Markdown replies, collapsible tool logs, token counts, and cache hit rates.
3. **Strict Per-Conversation Isolation**
   - Each Antigravity conversation (`ANTIGRAVITY_CONVERSATION_ID`) keeps its own workbench view and sidebar layout state.
   - Each conversation opens with its own run list. Use the top scope selector to view an older conversation.
4. **Collapsible and Resizable 3-Tier Sidebar**
   - Drag the divider left past the threshold or click the collapse button to hide the sidebar. Double-click the divider to switch between rail mode and full mode.
   - `58px–108px` (`rail`): Square provider tiles with status dots and index numbers.
   - `109px–205px` (`compact`): Two-line rows with name, status, model, and elapsed time.
   - `>= 206px` (`full`): Full cards with a two-line prompt preview, turn badge, search input, and status filters.
5. **Interactive Workflows**
   - **Incremental DOM updates**: Streaming updates refresh only changed nodes and keep selections and expanded tool logs intact.
   - **One-click actions**: Copy fenced code blocks or open changed files in the Antigravity file viewer. You can also quote replies into chat or send follow-up turns from the workbench.
   - **Session resume and shell review**: `--session-id` enforces the original working directory lock. `--claude-auto-review` gates nontrivial Claude shell commands, and the wrapper redacts secrets from logs and outputs.

---

## Installation

### 1. Prerequisites

- macOS or Linux
- Google Gemini Antigravity with plugin and MCP App support
- Python 3.9 or later
- Optional: `tmux` for `--terminal` log viewing

### 2. Install the Plugin

#### Option A: One-Sentence Prompt in Antigravity (Recommended)

Copy the prompt from **One-Sentence Prompt Install** at the top of this page and send it to Antigravity.

#### Option B: Manual Terminal Install

1. Clone this repository into your Antigravity global plugins folder.

```bash
git clone https://github.com/hzxwonder/antigravity-cli-bridge.git ~/.gemini/config/plugins/agent-cli
```

2. Copy `.env.example` to `.env` and restrict file permissions.

```bash
cp ~/.gemini/config/plugins/agent-cli/.env.example ~/.gemini/config/plugins/agent-cli/.env
chmod 600 ~/.gemini/config/plugins/agent-cli/.env
```

3. Check your local CLIs and defaults.

```bash
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py status
```

4. Restart or refresh `agent-cli_workbench` in Antigravity **MCP Servers** settings, or start a new Antigravity conversation.

---

### 3. Install and Configure Each CLI Harness

Install only the CLIs you plan to call.

#### A. OpenAI Codex CLI (`codex`)

1. Install Codex CLI globally (requires Node.js 18 or later).

```bash
npm install -g @openai/codex@latest
```

2. Choose one authentication method.
   - **ChatGPT account**: Run `codex login` in your terminal and keep `CODEX_AUTH=auto` in `.env`.
   - **API key**: Set `CODEX_AUTH=api` and `CODEX_API_KEY` in `.env`. Add `CODEX_BASE_URL` if you use a custom endpoint.
3. **Default fallback**: When `CODEX_DEFAULT_MODEL` and `CODEX_DEFAULT_EFFORT` are empty in `.env`, the wrapper reads `model` and `model_reasoning_effort` from `~/.codex/config.toml`.

#### B. Claude Code (`claude`)

1. Install Claude Code CLI.

```bash
curl -fsSL https://claude.ai/install.sh | bash
```

You can also install via npm.

```bash
npm install -g @anthropic-ai/claude-code
```

2. Choose one authentication method.
   - **Account login**: Run `claude auth login` in your terminal and keep `CLAUDE_CODE_AUTH=auto` in `.env`.
   - **API key or gateway**: Set `CLAUDE_CODE_AUTH=api`, `CLAUDE_CODE_API_KEY`, and optional `CLAUDE_CODE_BASE_URL` in `.env`. Add `CLAUDE_CODE_KEY_HEADER=bearer` when your gateway uses Bearer authentication (default: `x-api-key`).

#### C. DeepSeek Harness (`dsh`)

1. Install the `dsh` binary with ACP support (`dsh --profile acp`).
2. Choose one authentication method.
   - **Native credentials**: Configure your DeepSeek credentials in `dsh` and keep `DSH_AUTH=auto` in `.env`.
   - **API key**: Set `DSH_AUTH=api`, `DSH_API_KEY`, and optional `DSH_BASE_URL` in `.env`. Use `provider/model` in `DSH_DEFAULT_MODEL` if two providers share the same model name.

---

### 4. Configure `.env` with the Setup Wizard

Run the interactive setup wizard in a local terminal. It hides API key input and saves `.env` with `0600` permissions.

```bash
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py setup
```

To configure a single agent, pass `--agent`.

```bash
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py setup --agent codex
```

| Auth Mode | Behavior |
| --- | --- |
| `auto` | Finds the CLI and uses native login credentials. Switches to `api` when you set `API_KEY` or `BASE_URL`. |
| `account` | Forces Codex and Claude Code to use account login and strips API key environment variables. |
| `api` | Reads the API key and optional base URL from `.env` or matching environment variables. |

---

## Usage Examples

### Natural Requests in Antigravity

Ask Antigravity directly and name the target CLI or model family.

- `Use gpt-5.4 (high) to review the git diff in this repository. Report bugs only.`
- `Ask Claude Code (sonnet) to inspect concurrency locks in src/auth/.`
- `Use DeepSeek to explain the root cause in this error log.`
- `Open the Agent workbench.`

### Direct CLI Invocation

```bash
# Check installed CLIs and resolved defaults
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py status

# Run Codex in read-only sandbox and sync to the workbench
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py run codex \
  --cwd /path/to/project \
  --model gpt-5.4 \
  --effort high \
  --codex-sandbox read-only \
  --workbench \
  --prompt "Review recent changes and list potential bugs."

# Resume an existing native session in the same working directory
python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py run codex \
  --cwd /path/to/project \
  --session-id <NATIVE_SESSION_ID> \
  --workbench \
  --prompt "Apply the fix for item 2."
```

---

## Repository Structure and Local Storage

```text
~/.gemini/config/plugins/agent-cli/
├── plugin.json                        # Antigravity plugin manifest
├── mcp_config.json                    # Registers the agent-cli_workbench MCP App server
├── .env.example                       # Sample configuration template
├── assets/
│   ├── logo.svg                       # Plugin vector icon
│   ├── markdown-it-15.0.3.min.js      # Bundled offline Markdown parser (MIT)
│   └── markdown-it-LICENSE.txt        # markdown-it license text
├── docs/images/
│   ├── logo.png                       # Repository icon (512x512 PNG)
│   ├── banner.png                     # README hero banner and social card
│   └── workbench-*.png                # Live workbench UI screenshots
├── workbench/
│   ├── agent_mcp.py                   # MCP App server (aux_pane and global entrypoints)
│   └── workbench.html                 # Adaptive side-pane workbench UI
└── skills/agent-cli/
    ├── SKILL.md                       # Antigravity routing and invocation contract
    ├── references/setup.md            # Detailed configuration and review guide
    └── scripts/
        ├── agent_cli.py               # Unified CLI wrapper
        ├── agent_config.py            # CLI discovery, status checks, and setup wizard
        ├── agent_progress.py          # Stream parser and tmux viewer
        ├── agent_store.py             # SQLite WAL live session store
        └── claude_review.py           # Interactive shell approval broker for Claude Code
```

- **Local storage**: `.env`, progress logs, and `workbench.sqlite3` stay on your machine with `0600` or `0700` permissions.
- **Secret redaction**: `agent_cli.py` and `agent_progress.py` replace configured keys and tokens with `[redacted]` across outputs, errors, progress logs, and workbench entries.
- **Offline rendering**: The workbench uses the bundled `markdown-it` library to render Markdown.

---

## License

This project uses the [MIT License](LICENSE). The bundled `markdown-it` library uses the MIT license in [assets/markdown-it-LICENSE.txt](assets/markdown-it-LICENSE.txt).
