# GPT & Gemini Subagent Routing (`pi` + `codex` / native AGY)

## 1. Per-Session `ask_question` Gate (Once Before First GPT or Gemini Use)

In every Antigravity session, **before the first GPT call** (`gpt*`, `o1/o3/o4`, `codex`) or the **first Gemini subagent call**:

1. Run pre-flight checks for the family being invoked:
   ```bash
   python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py gpt-route --model <model> --effort <effort>
   python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py gemini-route --model <model> --effort <effort>
   ```
2. **When both `pi` and the alternative backend are ready** (`gpt-route`: `pi_ready` + `codex_available`; `gemini-route`: `pi_ready` + native AGY), call **`ask_question` ONCE per session** (combine both questions if both GPT and Gemini are about to be used) with the saved default first as `(Recommended)`:
   - **GPT**: `Pi Agent（OpenAI API，异常自动退回 Codex）` vs `Codex CLI（原生 codex exec）`
   - **Gemini subagent**: `Pi Agent（Google 订阅，额度不足自动退回原生 AGY）` vs `Antigravity 原生 Gemini subagent`
3. Reuse the user's answer for the rest of the session without asking repeatedly.
4. Skip `ask_question` only when the user explicitly named a CLI (`codex` or `pi`) in their request, when only one backend is available, or for main-session Gemini replies, `browser`, `image-generator`, and subagents strictly needing Antigravity host/MCP tools (`paper_factory_*`, `learning_*`, `ask_question`).

## 2. Natural-Language Default Switching Anytime

Whenever the user asks in natural language to change default GPT or Gemini routing (e.g. "以后 GPT 默认用 Pi/Codex", "Gemini 默认用原生/用 Pi"), persist immediately and confirm in 1 sentence:
- GPT default: `python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py gpt-route --set-prefer-pi true|false`
- Gemini default: `python3 -B ~/.gemini/config/plugins/agent-cli/skills/agent-cli/scripts/agent_cli.py gemini-route --set-prefer-pi true|false`

## 3. Runtime Execution & Auto-Fallback

- Use `agent_cli.py run pi --model <resolved_model> --effort <resolved_effort> --cwd <cwd> --workbench` (resume via `--session-id`), `agent_cli.py run codex ...`, or native `invoke_subagent`.
- If `run pi` emits `fallback_to: "codex"` (GPT) or `fallback_to: "native_agy"` (Gemini), immediately fall back to `run codex` or native `invoke_subagent` without retrying exhausted quota.
