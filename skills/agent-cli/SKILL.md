---
name: agent-cli
description: "Call the local Claude Code, DeepSeek Harness (DSH), or OpenAI Codex (codex) CLI from Antigravity with an automatic side-pane MCP App workbench. Use for generation, edits, or reviews that name one of these CLIs or a model starting with claude, deepseek, gpt, codex, o1, o3, or o4, even without a skill mention. Also use to open the Agent workbench, manage CLI authentication, defaults, live progress/tmux monitoring, Claude shell review, and native session resume. A question about a model alone does not invoke it."
---

# Agent CLI (Antigravity Plugin)

Run `python3 <skill-dir>/scripts/agent_cli.py`. Resolve `<skill-dir>` from this file's location (`~/.gemini/config/plugins/agent-cli/skills/agent-cli`). Python 3.9+ on macOS or Linux is sufficient for ordinary calls.

## First use

1. If the agent is already configured, reuse its setup and go straight to the run. Use `status --agent NAME` if its installation, configuration, or defaults are unclear. Read [setup and CLI options](references/setup.md) for missing or conflicting settings.
2. Run `setup` in a local terminal to configure all three agents (`claude`, `dsh`, `codex`). Use `setup --agent NAME` to revisit one. Ask the user to enter API keys in the local wizard or their own `~/.gemini/config/plugins/agent-cli/.env`. Keep keys out of chat, commands, and prompt files.
3. If the desired CLI is missing, identify it from `status`. Complete its own sign-in in Terminal when its account route requires it (`claude auth login`, `codex login`, or DSH credentials).

## Route requests that only name a model

If the user does not name a CLI, match the start of the requested model name or ID, ignoring case:

| Model prefix | CLI |
| --- | --- |
| `deepseek` | DeepSeek Harness (`run dsh`) |
| `claude` | Claude Code (`run claude`) |
| `gpt`, `codex`, `o1`, `o3`, `o4` | OpenAI Codex (`run codex`) |

The prefix selects the CLI only. Pass the requested model's exact ID for that CLI as `--model`. If the user gives a display name instead of an ID, resolve it without changing the requested model. If only a family is named, omit `--model` and use that CLI's configured default. Pass the requested effort separately.

If the user names a CLI, that choice takes precedence. Requests for `gemini` or Antigravity itself stay native in Antigravity (use normal conversation tools or `invoke_subagent`) rather than shelling out through `agent-cli`. Ask when the CLI cannot be inferred or the requested model is ambiguous. If a route fails, report the failure without silently switching models or providers.

## Send one turn (with automatic side-pane workbench)

Use the user's words when they already state the goal. Add only the exact path, the requested outcome, and the boundary. Do not turn a short request into a long brief with prefabricated conclusions, analysis steps, or redundant project context. Only add a skill's absolute path if the target cannot discover the requested skill by name. Keep a request for advice as advice; do not ask the agent to edit.

Example: “我又重新 review 了一版，在 `/absolute/project/fifth/`。帮我给出下一步优化方案，可以从故事包装入手。只给方案，不改稿。”

```bash
python3 -B "<skill-dir>/scripts/agent_cli.py" run codex \
  --cwd "/absolute/project/path" --workbench <<'AGENT_PROMPT'
Review the diff and report any correctness regressions with file locations.
AGENT_PROMPT
```

- Choose exactly one CLI using `run claude`, `run dsh`, or `run codex`. Pass the work directory supplied by the workflow as `--cwd`, otherwise use the requested project directory. Pass the model and effort the user names. If omitted, let the CLI wrapper resolve them from its per-agent defaults (for Codex, this falls back to `~/.codex/config.toml`). Check `status` when a default is missing.
- For Codex CLI (`run codex`), omit `--codex-sandbox` by default so Codex uses its configured sandbox policy. When the user explicitly asks for read-only analysis or workspace edits, you may pass `--codex-sandbox read-only` or `--codex-sandbox workspace-write` accordingly. Never pass `danger-full-access` unless the user explicitly authorizes it.
- Pass `--session-id ID` only when the user requests that specific session, including an unambiguous reference to an earlier ID. Pass the same CLI and original working directory. Every call with no requested session ID creates a fresh conversation. Treat a resume failure as a failure and report it.
- Pass only the context the delegated task needs. Use stdin or `--prompt-file` for multiline prompts. Read the returned JSON and pass the native `session_id` back to the user along with the outcome. Surface available usage fields when the user is checking cache or token consumption.
- **Live side-pane workbench (`--workbench`, default ON in Antigravity)**:
  1. Launch `agent_cli.py run ... --workbench` with `WaitMsBeforeAsync: 2500`–`3000` (and `NotificationTimeoutSeconds` for long tasks). Within ~50ms, the wrapper registers the run in the local SQLite store and prints `agent-cli-progress {"event": "workbench", "scope": "...", "session_id": "...", "auto_open": ...}` on stderr.
  2. Unless the user explicitly asked to run silently in the background (`--no-workbench`), **immediately call the MCP App tool `agent_cli_open_workbench`** on server `agent-cli_workbench` with `{"scope": "<scope>", "session_id": "<session_id>"}` as soon as the `workbench` event appears (do NOT wait for the LLM run to finish!). Each Antigravity conversation (`scope = ANTIGRAVITY_CONVERSATION_ID`) has its own isolated workbench view — never mix runs from other conversations.
  3. If the user asks only to open the Agent workbench (e.g. “打开 Agent 工作台”), do not start a run — call `agent_cli_open_workbench` with `{"scope": "<current Conversation ID>"}` so the workbench binds strictly to the current Antigravity session.
  4. Use `--progress --no-workbench` only when the user explicitly asks not to sync to the side-pane workbench. Add `--terminal` when the user also wants a separate tmux viewer.
- External CLIs require network access, native credential/session directories (`~/.claude`, `~/.dsh`, `~/.codex`), and write access to `~/.gemini/config/plugins/agent-cli/.agent-cli/`. Follow Antigravity's sandbox execution rules: try sandboxed first if unsure; if blocked by network, credentials, or state writes, re-run only the single `agent_cli.py run ...` command with `BypassSandbox: true` (keeping `toolSummary` identical) rather than combining preparation steps into an unsandboxed chain. If approval is denied, report the blocker without attempting a workaround.
- For an authorized Claude Code task that needs active Shell work, use `--claude-auto-review` on the first call and keep the invoking Antigravity turn monitoring it. This keeps the Shell available in native `auto` mode: only a narrow set of simple read-only commands can skip Antigravity review. Check the background task's stderr via `manage_task` (`status`) while waiting (or use `NotificationTimeoutSeconds` / `schedule` rather than busy polling), and inspect every `agent-cli-approval` request before allowing a single exact action. Deny unsafe or uncertain actions; get the user's authorization for actions outside the agreed scope. Use the [approval flow](references/setup.md#claude-code-自动模式与命令审查); do not enable bypass mode, approve all Bash, or route around a refusal. Omit this flag for text-only requests and unattended runs with no reviewer.
- Let long turns finish and inspect the exit status. By default there is no wrapper run deadline. Do not add or carry over a positive `--timeout` unless the user explicitly requests a time limit for the current task; omit it or use `--timeout 0` for no limit. Only retry automatically after fixing a confirmed failure before the provider started. If the provider may have received the prompt, do not automatically resend it. Respect each CLI's permission mode and the scope of the user's requested edits.
- In the final reply, use the completed Agent's user-visible `output` to summarize what it produced, found, or recommended in one or two sentences. If multiple Agents ran, label each summary with its model. Link relevant deliverables when available, and retain the status, elapsed time, and native `session_id` if available. Do not present unverified Agent claims as independently checked. If a run fails or is cancelled, report the blocker and label any available output as partial. The summary does not replace requested verbatim output or a user-specified format, and does not change the full output in the side-pane workbench.

### Hand off an Antigravity skill

If the target CLI can discover the skill in its own or shared skills directory (for example `~/.codex/skills/` or `~/.agents/skills/` for Codex, `~/.claude/skills/` for Claude Code), use the exact skill name and the requested mode without repeating its installation path or instructions. If the skill only lives in `~/.gemini/config/skills/` or `~/.gemini/config/plugins/` and the target cannot discover it by name, give the verified absolute path to its readable `SKILL.md` and ask it to load that file. Do not guess paths or claim a skill was used if the target cannot read it.

When Paper Factory provides a reviewer handoff prompt, send it unchanged. It already decides when the path is needed.
