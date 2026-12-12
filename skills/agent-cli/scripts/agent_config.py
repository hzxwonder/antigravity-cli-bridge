"""Local settings, CLI discovery, and setup for Agent CLI (Antigravity plugin)."""

import fcntl
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.9 / 3.10 fallback
    tomllib = None


AGENTS = {"claude": "CLAUDE_CODE", "dsh": "DSH", "codex": "CODEX", "pi": "PI"}
NATIVE_KEYS = {
    "claude": ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"),
    "dsh": ("DEEPSEEK_API_KEY",),
    "codex": ("CODEX_API_KEY", "OPENAI_API_KEY"),
    "pi": ("GEMINI_API_KEY", "GOOGLE_API_KEY"),
}
NATIVE_URLS = {
    "claude": "ANTHROPIC_BASE_URL",
    "dsh": "DEEPSEEK_BASE_URL",
    "codex": "OPENAI_BASE_URL",
    "pi": "GOOGLE_GEMINI_BASE_URL",
}
ASSIGNMENT = re.compile(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z_0-9]*)\s*=(.*)")
FIELDS = ("AUTH", "BIN", "BASE_URL", "API_KEY", "DEFAULT_MODEL", "DEFAULT_EFFORT")
KNOWN_KEYS = {f"{prefix}_{field}" for prefix in AGENTS.values() for field in FIELDS}
KNOWN_KEYS.update({"CLAUDE_CODE_KEY_HEADER", "PI_PROVIDER", "PI_PREFER_FOR_GEMINI_SUBAGENT", "PI_PREFER_FOR_GPT"})
PI_THINKING_LEVELS = ("off", "minimal", "low", "medium", "high", "xhigh", "max")
PI_INSTALL_HINT = "npm install -g @earendil-works/pi-coding-agent && pi auth login google-ai-ultra"
PI_OPENAI_LOGIN_HINT = "pi auth login openai --api-key"


def parse_bool_flag(raw, default=True):
    val = str(raw or "").strip().lower()
    if val in ("true", "1", "yes", "y", "on"):
        return True
    if val in ("false", "0", "no", "n", "off"):
        return False
    return default


class AgentError(Exception):
    """A configuration or native CLI error to report to the caller."""


def parse_value(value):
    value = value.strip()
    if value.startswith('"'):
        decoded, end = json.JSONDecoder().raw_decode(value)
        tail = value[end:].strip()
        if tail and not tail.startswith("#"):
            raise ValueError
        return decoded
    if value.startswith("'"):
        match = re.fullmatch(r"'([^']*)'\s*(?:#.*)?", value)
        if not match:
            raise ValueError
        return match[1]
    if value.startswith("#"):
        return ""
    return re.split(r"\s+#", value, maxsplit=1)[0].rstrip()


def read_env(path):
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raw = ""
    values = {}
    for number, line in enumerate(raw.splitlines(), 1):
        match = ASSIGNMENT.fullmatch(line)
        if match and match[1] in KNOWN_KEYS:
            try:
                values[match[1]] = parse_value(match[2])
            except ValueError:
                raise AgentError(f"{path} 第 {number} 行的 {match[1]} 格式无效。") from None
    return raw, values


@contextmanager
def locked(path, nonblocking=False):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(fd, "r+", encoding="utf-8") as handle:
        flags = fcntl.LOCK_EX | (fcntl.LOCK_NB if nonblocking else 0)
        try:
            fcntl.flock(handle, flags)
        except BlockingIOError:
            raise AgentError("这个会话已有一轮调用正在运行。") from None
        yield handle


def write_private(path, text):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def update_env(path, changes):
    with locked(path.with_name(path.name + ".agent-cli.lock")):
        raw, existing = read_env(path)
        lines = raw.splitlines(keepends=True)
        for key, value in changes.items():
            if key in existing and existing[key] == value:
                continue
            definition = f"{key}={json.dumps(value, ensure_ascii=False)}\n"
            matches = [
                index for index, line in enumerate(lines)
                if (match := ASSIGNMENT.fullmatch(line.rstrip("\r\n"))) and match[1] == key
            ]
            if matches:
                lines[matches[-1]] = definition
            else:
                if lines and not lines[-1].endswith("\n"):
                    lines[-1] += "\n"
                lines.append(definition)
        write_private(path, "".join(lines))


def json_file(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except ValueError:
        raise AgentError(f"{path} 的 JSON 格式无效。") from None
    if not isinstance(data, dict):
        raise AgentError(f"{path} 的顶层设置须为对象。")
    return data


def dsh_settings():
    home = os.environ.get("DSH_HOME") or os.environ.get("DSH_HOME_DIR") or "~/.dsh"
    path = Path(home).expanduser() / "settings.yaml"
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    try:
        settings = json.loads(raw)
    except ValueError:
        try:
            import yaml
        except ImportError:
            ruby = shutil.which("ruby")
            if not ruby:
                raise AgentError(f"读取 {path} 需要 PyYAML 或本机 Ruby。") from None
            decoded = subprocess.run(
                [ruby, "-ryaml", "-rjson", "-e",
                 "puts JSON.generate(YAML.safe_load(STDIN.read) || {})"],
                input=raw, text=True, encoding="utf-8", capture_output=True, timeout=10,
            )
            if decoded.returncode:
                raise AgentError(f"{path} 的 YAML 格式无法读取。")
            settings = json.loads(decoded.stdout)
        else:
            try:
                settings = yaml.safe_load(raw)
            except yaml.YAMLError:
                raise AgentError(f"{path} 的 YAML 格式无法读取。") from None
    if settings is None:
        return {}
    if not isinstance(settings, dict):
        raise AgentError(f"{path} 的顶层设置须为对象。")
    return settings


def codex_home():
    return Path(os.environ.get("CODEX_HOME") or "~/.codex").expanduser()


def pi_agent_dir():
    return Path(os.environ.get("PI_CODING_AGENT_DIR") or "~/.pi/agent").expanduser()


def pi_auth_file():
    return pi_agent_dir() / "auth.json"


def pi_models_store_file():
    return pi_agent_dir() / "models-store.json"


def default_env_path():
    return Path(__file__).resolve().parents[3] / ".env"


def pi_quota_state_path(env_path=None):
    base = Path(env_path).expanduser().parent if env_path else default_env_path().parent
    return base / ".agent-cli" / "pi-quota.json"


def _load_pi_quota_map(path):
    try:
        data = json_file(path)
    except AgentError:
        return {}
    if isinstance(data.get("providers"), dict):
        return {k: v for k, v in data["providers"].items() if isinstance(v, dict)}
    if isinstance(data.get("provider"), str) and data.get("status"):
        return {data["provider"]: data}
    return {}


def read_pi_quota_state(env_path=None, provider=None):
    path = pi_quota_state_path(env_path)
    providers = _load_pi_quota_map(path)
    target = provider or ("google-ai-ultra" if "google-ai-ultra" in providers else next(iter(providers), None))
    entry = providers.get(target) if target else None
    if isinstance(entry, dict):
        until = entry.get("cooldown_until")
        if isinstance(until, (int, float)) and time.time() < float(until):
            return entry
    return {"status": "ok"}


def record_pi_quota_issue(env_path, provider, status, reason, cooldown_seconds=3600):
    now = int(time.time())
    path = pi_quota_state_path(env_path)
    providers = _load_pi_quota_map(path)
    payload = {
        "provider": provider,
        "service_tier": native.get("service_tier", "") if agent == "codex" else "",
        "status": status,
        "reason": reason,
        "recorded_at": now,
        "cooldown_until": now + max(60, int(cooldown_seconds)),
    }
    providers[provider] = payload
    write_private(path, json.dumps({"providers": providers}, ensure_ascii=False) + "\n")
    return payload


def clear_pi_quota_state(env_path=None, provider=None):
    path = pi_quota_state_path(env_path)
    if provider is None:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        return
    providers = _load_pi_quota_map(path)
    if provider in providers:
        del providers[provider]
        try:
            if providers:
                write_private(path, json.dumps({"providers": providers}, ensure_ascii=False) + "\n")
            else:
                path.unlink(missing_ok=True)
        except OSError:
            pass


def pi_collect_secrets():
    secrets = set()
    try:
        auth = json_file(pi_auth_file())
    except AgentError:
        return secrets
    for entry in auth.values():
        if not isinstance(entry, dict):
            continue
        for key in ("access", "refresh", "key", "apiKey", "token"):
            val = entry.get(key)
            if isinstance(val, str) and len(val) >= 8:
                secrets.add(val)
    return secrets


def pi_google_oauth_provider(provider_override=None):
    try:
        auth = json_file(pi_auth_file())
    except AgentError:
        return "", {}
    if provider_override:
        entry = auth.get(provider_override)
        if isinstance(entry, dict) and entry.get("type") == "oauth":
            return provider_override, entry
        return "", {}
    if isinstance(auth.get("google-ai-ultra"), dict) and auth["google-ai-ultra"].get("type") == "oauth":
        return "google-ai-ultra", auth["google-ai-ultra"]
    for name, entry in auth.items():
        if isinstance(name, str) and name.lower().startswith("google") and isinstance(entry, dict) and entry.get("type") == "oauth":
            return name, entry
    return "", {}


def pi_provider_models(provider):
    if not provider:
        return []
    try:
        store = json_file(pi_models_store_file())
    except AgentError:
        return []
    section = store.get(provider)
    if not isinstance(section, dict):
        return []
    models = section.get("models")
    if not isinstance(models, list):
        return []
    return [item["id"] for item in models if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]]


def pi_model_metadata(provider):
    if not provider:
        return {}
    try:
        store = json_file(pi_models_store_file())
    except AgentError:
        return {}
    section = store.get(provider)
    if not isinstance(section, dict):
        return {}
    models = section.get("models")
    if not isinstance(models, list):
        return {}
    return {
        item["id"]: item for item in models
        if isinstance(item, dict) and isinstance(item.get("id"), str) and item["id"]
    }


def pi_provider_auth_check(binary, provider, cwd=None):
    if not binary or not provider:
        return False, None
    try:
        auth = json_file(pi_auth_file())
    except AgentError:
        auth = {}
    entry = auth.get(provider) if isinstance(auth.get(provider), dict) else {}
    try:
        for extra in (["--no-refresh"], []):
            proc = subprocess.run(
                [binary, "auth", "check", "--provider", provider, "--json", *extra],
                cwd=cwd, text=True, encoding="utf-8", errors="replace",
                capture_output=True, timeout=8,
            )
            payload = json.loads(proc.stdout) if proc.stdout.strip() else {}
            if payload.get("status") == "ready":
                return True, payload.get("authType") or entry.get("type")
            if not extra or payload.get("status") == "invalid":
                break
    except (OSError, ValueError, subprocess.TimeoutExpired):
        if entry.get("type") == "oauth":
            expires = entry.get("expires")
            if isinstance(expires, (int, float)) and float(expires) > time.time() * 1000:
                return True, "oauth"
        elif entry.get("type") == "api_key" and entry.get("key"):
            return True, "api_key"
        elif provider == "openai" and os.environ.get("OPENAI_API_KEY"):
            return True, "api_key"
    return False, None


def pi_openai_provider(binary, cwd=None, provider_override=None):
    candidates = (provider_override,) if provider_override else ("openai", "openai-codex", "openai-chatgpt")
    for cand in candidates:
        if not cand:
            continue
        ready, auth_type = pi_provider_auth_check(binary, cand, cwd=cwd)
        if ready:
            return cand, True, auth_type
    return provider_override or "openai", False, None


def is_gpt_model_name(model):
    m = (model or "").strip().lower()
    if m.startswith("openai/"):
        return True
    return m.startswith(("gpt", "o1", "o3", "o4", "codex", "chat-latest"))


def normalize_pi_gpt_model_and_effort(model, effort, available_models, model_meta=None):
    raw_model = (model or "").strip()
    if "/" in raw_model and raw_model.split("/", 1)[0].lower().startswith("openai"):
        raw_model = raw_model.split("/", 1)[1].strip()
    raw_effort = (effort or "").strip().lower()
    if not raw_effort or raw_effort in ("default", "inherit"):
        raw_effort = ""
    by_lower = {item.lower(): item for item in available_models}
    lowered = raw_model.lower()
    if lowered not in by_lower:
        for suffix in PI_THINKING_LEVELS:
            marker = f"-{suffix}"
            if lowered.endswith(marker) and len(raw_model) > len(marker):
                raw_model = raw_model[:-len(marker)]
                lowered = raw_model.lower()
                if not raw_effort:
                    raw_effort = suffix
                break
    if lowered in ("", "default", "inherit", "gpt", "codex"):
        resolved_model = (
            by_lower.get("gpt-5.4")
            or next((item for item in available_models if item.lower().startswith("gpt-5")), None)
            or (available_models[0] if available_models else "gpt-5.4")
        )
    else:
        resolved_model = by_lower.get(lowered, raw_model)
    meta = (model_meta or {}).get(resolved_model) or {}
    if meta.get("reasoning") is False:
        resolved_effort = ""
    else:
        resolved_effort = raw_effort if raw_effort in PI_THINKING_LEVELS else "high"
    return resolved_model, resolved_effort


def normalize_pi_model_and_effort(model, effort, available_models):
    raw_model = (model or "").strip()
    if "/" in raw_model and raw_model.split("/", 1)[0].lower().startswith("google"):
        raw_model = raw_model.split("/", 1)[1].strip()
    raw_effort = (effort or "").strip().lower()
    if not raw_effort or raw_effort in ("default", "inherit"):
        raw_effort = ""
    lowered = raw_model.lower()
    if lowered not in [item.lower() for item in available_models]:
        for suffix in PI_THINKING_LEVELS:
            marker = f"-{suffix}"
            if lowered.endswith(marker) and len(raw_model) > len(marker):
                raw_model = raw_model[:-len(marker)]
                lowered = raw_model.lower()
                if not raw_effort:
                    raw_effort = suffix
                break
    by_lower = {item.lower(): item for item in available_models}
    alias_used = False
    if lowered in ("", "default", "inherit", "pro", "gemini-pro"):
        alias_used = True
        resolved_model = (
            by_lower.get("gemini-2.5-pro")
            or next((item for item in reversed(available_models) if "pro" in item.lower()), None)
            or (available_models[-1] if available_models else "gemini-2.5-pro")
        )
    elif lowered in ("flash_lite", "flash-lite"):
        alias_used = True
        resolved_model = (
            by_lower.get("gemini-2.5-flash-lite")
            or next((item for item in available_models if "flash-lite" in item.lower()), None)
            or (available_models[0] if available_models else "gemini-2.5-flash-lite")
        )
    elif lowered in ("flash", "gemini-flash"):
        alias_used = True
        resolved_model = (
            by_lower.get("gemini-2.5-flash")
            or next((item for item in available_models if "flash" in item.lower()), None)
            or (available_models[-1] if available_models else "gemini-2.5-flash")
        )
    else:
        resolved_model = by_lower.get(lowered, raw_model)
    resolved_effort = raw_effort if raw_effort in PI_THINKING_LEVELS else "high"
    return resolved_model, resolved_effort, alias_used


def codex_settings():
    path = codex_home() / "config.toml"
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    if tomllib is not None:
        try:
            data = tomllib.loads(raw)
        except ValueError:
            raise AgentError(f"{path} 的 TOML 格式无效。") from None
        return data if isinstance(data, dict) else {}
    data = {}
    for line in raw.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("["):
            break
        match = ASSIGNMENT.fullmatch(stripped)
        if match and match[1] in ("model", "model_reasoning_effort", "openai_base_url", "model_provider", "service_tier"):
            try:
                data[match[1]] = parse_value(match[2])
            except ValueError:
                pass
    return data


def claude_settings(cwd):
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or "~/.claude").expanduser()
    settings = {}
    for path in (home / "settings.json", cwd / ".claude/settings.json",
                 cwd / ".claude/settings.local.json"):
        layer = json_file(path)
        previous_env = settings.get("env", {})
        layer_env = layer.get("env") or {}
        if not isinstance(layer_env, dict):
            raise AgentError(f"{path} 的 env 设置须为对象。")
        settings.update(layer)
        settings["env"] = {**previous_env, **layer_env}
    return settings


def text_value(value):
    return value if isinstance(value, str) and value.strip() else ""


def find_cli(agent, override):
    if override:
        match = shutil.which(os.path.expanduser(override))
        return os.path.abspath(match) if match else None
    on_path = shutil.which(agent)
    if on_path:
        return os.path.abspath(on_path)
    candidates = [
        Path.home() / ".local/bin",
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
        Path.home() / ".volta/bin",
        Path.home() / ".npm-global/bin",
    ]
    nvm_root = Path.home() / ".nvm/versions/node"
    if nvm_root.is_dir():
        candidates.extend(sorted(nvm_root.glob("*/bin"), reverse=True))
    if agent == "codex":
        candidates.extend([
            Path("/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin"),
            Path("/Applications/Codex.app/Contents/Resources"),
        ])
    for parent in candidates:
        match = shutil.which(str(parent / agent))
        if match:
            return match
    return None


def native_details(agent, cwd):
    if agent == "claude":
        native = claude_settings(cwd)
        native_env = native["env"]
        return {
            "model": os.environ.get("ANTHROPIC_MODEL") or native_env.get("ANTHROPIC_MODEL")
                     or native.get("model") or "sonnet",
            "effort": os.environ.get("CLAUDE_CODE_EFFORT_LEVEL")
                      or native_env.get("CLAUDE_CODE_EFFORT_LEVEL")
                      or native.get("effortLevel") or "medium",
            "keys": [os.environ.get(key) or native_env.get(key) for key in NATIVE_KEYS[agent]],
            "base": os.environ.get(NATIVE_URLS[agent]) or native_env.get(NATIVE_URLS[agent]),
            "api_key_helper": bool(native.get("apiKeyHelper")),
        }
    details = {
        "keys": [os.environ.get(key) for key in NATIVE_KEYS[agent]],
        "base": os.environ.get(NATIVE_URLS[agent]),
    }
    if agent == "dsh":
        native = dsh_settings()
        selector = native.get("agent-default-model") or {}
        adapter = native.get("llm-deepseek") or {}
        if not isinstance(selector, dict) or not isinstance(adapter, dict):
            raise AgentError("DSH 的 agent-default-model 和 llm-deepseek 设置须为对象。")
        provider = selector.get("provider")
        model = selector.get("model")
        if provider and model and provider != "deepseek-official":
            model = f"{provider}/{model}"
        details.update(
            model=model or "deepseek-chat",
            effort=selector.get("reasoningEffort")
            or adapter.get("reasoningEffort") or "high",
        )
    elif agent == "pi":
        provider, _ = pi_google_oauth_provider()
        models = pi_provider_models(provider or "google-ai-ultra")
        default_model = "gemini-2.5-pro" if "gemini-2.5-pro" in models else (models[-1] if models else "gemini-2.5-pro")
        details.update(provider=provider, model=default_model, effort="high", models=models)
    else:
        native = codex_settings()
        details.update(
            model=text_value(native.get("model")),
            effort=text_value(native.get("model_reasoning_effort")) or "medium",
            base=details["base"] or text_value(native.get("openai_base_url")),
            provider=text_value(native.get("model_provider")),
            service_tier=text_value(native.get("service_tier")),
        )
    return details


def agent_config(agent, values, cwd):
    prefix = AGENTS[agent]
    configured = {
        field: values.get(f"{prefix}_{field}", os.environ.get(f"{prefix}_{field}", ""))
        for field in FIELDS
    }
    auth = configured["AUTH"] or "auto"
    if auth not in ("auto", "account", "api"):
        raise AgentError(f"{prefix}_AUTH 请选择 auto、account 或 api。")
    native = native_details(agent, cwd)
    mode = auth
    if auth == "auto":
        mode = "api" if configured["API_KEY"] or configured["BASE_URL"] else "native"
    header = values.get("CLAUDE_CODE_KEY_HEADER") or os.environ.get("CLAUDE_CODE_KEY_HEADER")
    if agent == "claude" and not header:
        header = "bearer" if native["keys"][1] and not native["keys"][0] and not configured["API_KEY"] else "x-api-key"
    resolved_model = configured["DEFAULT_MODEL"] or text_value(native["model"])
    resolved_effort = configured["DEFAULT_EFFORT"] or text_value(native["effort"])
    provider = values.get("PI_PROVIDER") or os.environ.get("PI_PROVIDER") or native.get("provider", "")
    prefer_raw = (
        values.get("PI_PREFER_FOR_GEMINI_SUBAGENT")
        or os.environ.get("PI_PREFER_FOR_GEMINI_SUBAGENT")
        or ""
    ).strip().lower()
    prefer_gpt_raw = (
        values.get("PI_PREFER_FOR_GPT")
        or os.environ.get("PI_PREFER_FOR_GPT")
        or ""
    ).strip().lower()
    return {
        "auth": auth,
        "mode": mode,
        "bin": find_cli(agent, configured["BIN"]),
        "bin_override": configured["BIN"],
        "model": resolved_model,
        "effort": resolved_effort,
        "key": configured["API_KEY"],
        "base": configured["BASE_URL"],
        "header": header,
        "provider": provider,
        "service_tier": native.get("service_tier", "") if agent == "codex" else "",
        "prefer_pi_setting": prefer_raw or "auto",
        "prefer_pi_enabled": parse_bool_flag(prefer_raw, default=True),
        "prefer_pi_gpt_setting": prefer_gpt_raw or "auto",
        "prefer_pi_gpt_enabled": parse_bool_flag(prefer_gpt_raw, default=True),
        "native": native,
        "setup_complete": bool(configured["AUTH"] and resolved_model and resolved_effort),
    }


def parse_url(url, name):
    if not url:
        return ""
    try:
        parsed = urlsplit(url)
        valid = (parsed.scheme in ("https", "http") and parsed.hostname
                 and parsed.username is None and parsed.password is None
                 and not parsed.query and not parsed.fragment and not any(c.isspace() for c in url))
        if valid:
            return url.rstrip("/")
    except ValueError:
        pass
    raise AgentError(f"{name} 须为 HTTP(S) Base URL，地址中不要放凭据或查询参数。")


def api_connection(agent, config):
    prefix = AGENTS[agent]
    keys = config["native"]["keys"]
    if config["base"] and not config["key"]:
        keys = [os.environ.get(name) for name in NATIVE_KEYS[agent]]
    key = config["key"] or next((value for value in keys if value), "")
    if not isinstance(key, str) or not key.strip() or any(char.isspace() for char in key):
        raise AgentError(f"请在本机终端为 {prefix} 配置有效的 API Key。")
    base = config["base"] or (config["native"]["base"] if not config["key"] else "") or ""
    return key, parse_url(base, f"{prefix}_BASE_URL")


def pi_google_subscription_status(binary, env_path=None, cwd=None, provider_override=None,
                                  requested_model=None, requested_effort=None,
                                  prefer_enabled=True, prefer_setting="auto"):
    result = {
        "agent": "pi",
        "family": "gemini",
        "route": "native_agy",
        "prefer_pi": False,
        "pi_ready": False,
        "prefer_setting": prefer_setting,
        "reason": "pi_not_installed",
        "pi_bin": binary,
        "install_hint": PI_INSTALL_HINT,
        "provider": None,
        "google_subscription_logged_in": False,
        "quota_status": "unknown",
        "cooldown_until": None,
        "model": requested_model or None,
        "effort": requested_effort or None,
        "available_models": [],
    }
    if not binary:
        return result
    provider, _ = pi_google_oauth_provider(provider_override)
    if not provider:
        result["reason"] = "pi_google_subscription_not_logged_in"
        result["quota_status"] = "not_logged_in"
        return result
    result["provider"] = provider
    available_models = pi_provider_models(provider)
    result["available_models"] = available_models

    auth_ready, auth_type = pi_provider_auth_check(binary, provider, cwd=cwd)
    if not auth_ready or (auth_type and auth_type != "oauth"):
        result["reason"] = "pi_google_subscription_not_logged_in"
        result["quota_status"] = "not_ready"
        return result
    result["google_subscription_logged_in"] = True

    quota_state = read_pi_quota_state(env_path, provider=provider)
    if quota_state.get("status") != "ok":
        result["reason"] = quota_state.get("reason") or quota_state["status"]
        result["quota_status"] = quota_state["status"]
        result["cooldown_until"] = quota_state.get("cooldown_until")
        return result
    result["quota_status"] = "ok"

    resolved_model, resolved_effort, _ = normalize_pi_model_and_effort(
        requested_model or "pro", requested_effort or "high", available_models,
    )
    result["model"] = resolved_model
    result["effort"] = resolved_effort
    if available_models and resolved_model not in available_models:
        result["reason"] = "model_not_on_pi_google_plan"
        return result

    result["pi_ready"] = True
    if not prefer_enabled:
        result["reason"] = "pi_disabled_by_user_config"
        return result

    result["route"] = "pi"
    result["prefer_pi"] = True
    result["reason"] = "pi_google_subscription_ready"
    return result


def pi_gpt_status(binary, codex_bin=None, env_path=None, cwd=None, provider_override=None,
                  requested_model=None, requested_effort=None,
                  prefer_enabled=True, prefer_setting="auto"):
    resolved_codex = codex_bin if codex_bin is not None else find_cli("codex", None)
    result = {
        "agent": "pi",
        "family": "gpt",
        "route": "codex",
        "prefer_pi": False,
        "pi_ready": False,
        "prefer_setting": prefer_setting,
        "reason": "pi_not_installed",
        "pi_bin": binary,
        "codex_bin": resolved_codex,
        "codex_available": bool(resolved_codex),
        "install_hint": PI_INSTALL_HINT,
        "openai_login_hint": PI_OPENAI_LOGIN_HINT,
        "provider": None,
        "openai_configured": False,
        "openai_auth_type": None,
        "quota_status": "unknown",
        "cooldown_until": None,
        "model": requested_model or None,
        "effort": requested_effort or None,
        "available_models": [],
    }
    if not binary:
        return result
    provider, ready, auth_type = pi_openai_provider(binary, cwd=cwd, provider_override=provider_override)
    result["provider"] = provider
    result["openai_auth_type"] = auth_type
    available_models = pi_provider_models(provider)
    model_meta = pi_model_metadata(provider)
    result["available_models"] = available_models
    if not ready:
        result["reason"] = "pi_openai_not_configured"
        result["quota_status"] = "not_configured"
        return result
    result["openai_configured"] = True

    quota_state = read_pi_quota_state(env_path, provider=provider)
    if quota_state.get("status") != "ok":
        result["reason"] = quota_state.get("reason") or quota_state["status"]
        result["quota_status"] = quota_state["status"]
        result["cooldown_until"] = quota_state.get("cooldown_until")
        return result
    result["quota_status"] = "ok"

    resolved_model, resolved_effort = normalize_pi_gpt_model_and_effort(
        requested_model or "gpt-5.4", requested_effort or "high", available_models, model_meta=model_meta,
    )
    result["model"] = resolved_model
    result["effort"] = resolved_effort
    if available_models and resolved_model not in available_models:
        result["reason"] = "model_not_on_pi_openai"
        return result

    result["pi_ready"] = True
    if not prefer_enabled:
        result["reason"] = "pi_disabled_by_user_config"
        return result

    result["route"] = "pi"
    result["prefer_pi"] = True
    result["reason"] = "pi_openai_ready"
    return result


def native_status(agent, config, cwd, env_path=None):
    binary = config["bin"]
    native = config["native"]
    result = {
        "agent": agent, "bin": binary, "version": None, "auth_mode": config["mode"],
        "native_auth": "unknown", "has_key_in_env_or_settings": bool(config["key"] or any(native["keys"])),
        "has_base_url": bool(config["base"] or native["base"]),
        "default_model": config["model"] or None, "default_effort": config["effort"] or None,
        "setup_complete": config["setup_complete"],
    }
    if agent == "dsh":
        dsh_home = os.environ.get("DSH_HOME") or os.environ.get("DSH_HOME_DIR") or "~/.dsh"
        credential_file = Path(dsh_home).expanduser() / ".credentials.yaml"
        result["native_auth"] = (
            "environment" if any(native["keys"]) else
            "credential-store-present" if credential_file.is_file() else "cli-checks-credentials"
        )
    elif agent == "codex":
        auth_file = codex_home() / "auth.json"
        result["native_auth"] = (
            "cli-missing" if not binary else
            "environment" if any(native["keys"]) else
            "auth-store-present" if auth_file.is_file() else "login-or-key-needed"
        )
    elif agent == "pi":
        pi_route = pi_google_subscription_status(
            binary, env_path=env_path, cwd=cwd, provider_override=config.get("provider") or None,
            requested_model=config.get("model"), requested_effort=config.get("effort"),
            prefer_enabled=config.get("prefer_pi_enabled", True),
            prefer_setting=config.get("prefer_pi_setting", "auto"),
        )
        gpt_route = pi_gpt_status(
            binary, env_path=env_path, cwd=cwd,
            prefer_enabled=config.get("prefer_pi_gpt_enabled", True),
            prefer_setting=config.get("prefer_pi_gpt_setting", "auto"),
        )
        result.update({
            "google_provider": pi_route["provider"],
            "google_subscription_logged_in": pi_route["google_subscription_logged_in"],
            "quota_status": pi_route["quota_status"],
            "google_quota_status": pi_route["quota_status"],
            "cooldown_until": pi_route["cooldown_until"],
            "models": pi_route["available_models"],
            "prefer_pi_setting": config.get("prefer_pi_setting", "auto"),
            "prefer_pi_gemini_setting": config.get("prefer_pi_setting", "auto"),
            "prefer_pi_for_gemini_subagent": pi_route["prefer_pi"],
            "openai_provider": gpt_route["provider"],
            "openai_configured": gpt_route["openai_configured"],
            "openai_auth_type": gpt_route["openai_auth_type"],
            "openai_quota_status": gpt_route["quota_status"],
            "openai_cooldown_until": gpt_route["cooldown_until"],
            "openai_model_count": len(gpt_route["available_models"]),
            "prefer_pi_gpt_setting": config.get("prefer_pi_gpt_setting", "auto"),
            "prefer_pi_for_gpt": gpt_route["prefer_pi"],
            "install_hint": PI_INSTALL_HINT,
            "openai_login_hint": PI_OPENAI_LOGIN_HINT,
            "setup_complete": bool(
                config["setup_complete"]
                or config.get("prefer_pi_setting") == "false"
                or ((pi_route["google_subscription_logged_in"] or gpt_route["openai_configured"]) and config["model"] and config["effort"])
            ),
            "native_auth": (
                "cli-missing" if not binary else
                "google-subscription+openai" if (pi_route["google_subscription_logged_in"] and gpt_route["openai_configured"]) else
                "google-subscription-oauth" if pi_route["google_subscription_logged_in"] else
                f"openai-{gpt_route['openai_auth_type']}" if gpt_route["openai_configured"] else
                "environment" if any(native["keys"]) else "login-or-key-needed"
            ),
        })
    if not binary:
        return result
    try:
        version = subprocess.run(
            [binary, "--version"], cwd=cwd, text=True, encoding="utf-8", errors="replace",
            capture_output=True, timeout=6,
        )
        match = re.search(r"\b\d+\.\d+\.\d+(?:[-+][a-zA-Z0-9.]+)?", version.stdout)
        if version.returncode == 0 and match:
            result["version"] = match[0]
        if agent == "claude":
            status = subprocess.run(
                [binary, "auth", "status", "--json"], cwd=cwd, capture_output=True, timeout=8,
            )
            native_auth = json.loads(status.stdout)
            if native_auth.get("loggedIn"):
                result["native_auth"] = "configured"
            else:
                result["native_auth"] = "login-or-key-needed"
        elif agent == "codex":
            status = subprocess.run(
                [binary, "login", "status"], cwd=cwd, text=True, encoding="utf-8",
                errors="replace", capture_output=True, timeout=8,
            )
            text = (status.stdout + "\n" + status.stderr).lower()
            if status.returncode == 0:
                if "chatgpt" in text:
                    result["native_auth"] = "chatgpt-account"
                elif "api key" in text:
                    result["native_auth"] = "api-key"
                else:
                    result["native_auth"] = "configured"
            else:
                result["native_auth"] = "environment" if any(native["keys"]) else "login-or-key-needed"
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return result


def ask(label, default=""):
    hint = f" [{default}]" if default else " [稍后填写]"
    return input(label + hint + " > ").strip() or default


def setup(path, agents, cwd):
    if not sys.stdin.isatty():
        raise AgentError("请在本机终端运行 setup。")
    _, values = read_env(path)
    changes = {}
    for agent in agents:
        prefix = AGENTS[agent]
        config = agent_config(agent, values, cwd)
        info = native_status(agent, config, cwd, env_path=path)
        print(f"\n{agent} · {info['bin'] or '未找到 CLI'} · {info['native_auth']}")
        if agent == "pi":
            if not info["bin"]:
                install_ans = ask(
                    "本机尚未安装 Pi CLI。是否计划安装并启用 Pi（用于让 Gemini subagent / GPT 优先走 Pi，不可用时自动退回）？(y/n)",
                    "n",
                ).lower()
                if install_ans not in ("y", "yes", "是"):
                    changes["PI_PREFER_FOR_GEMINI_SUBAGENT"] = "false"
                    changes["PI_PREFER_FOR_GPT"] = "false"
                    print("已跳过 Pi，Gemini 将使用 Antigravity 原生，GPT 将使用 Codex CLI。")
                    continue
                print("请在本机终端安装 Pi 并按需登录：")
                print("  npm install -g @earendil-works/pi-coding-agent")
                print("  pi auth login google-ai-ultra")
                print("  pi auth login openai --api-key")
            elif not info.get("google_subscription_logged_in"):
                print("检测到已安装 Pi，Google 订阅尚未登录；如需 Gemini 走 Pi 请运行 `pi auth login google-ai-ultra`。")
            prefer_default = "y" if config.get("prefer_pi_enabled", True) else "n"
            prefer_ans = ask(
                "当 Pi 已登录 Google 订阅且额度正常时，Gemini subagent 是否优先使用 Pi（否则自动退回 Antigravity 原生）？(y/n)",
                prefer_default,
            ).lower()
            changes["PI_PREFER_FOR_GEMINI_SUBAGENT"] = "true" if prefer_ans in ("y", "yes", "是") else "false"
            if info.get("openai_configured"):
                gpt_default = "y" if config.get("prefer_pi_gpt_enabled", True) else "n"
                gpt_ans = ask(
                    f"检测到 Pi 已配置 OpenAI 凭据（{info.get('openai_auth_type') or 'configured'}，共 {info.get('openai_model_count', 0)} 个模型），GPT 模型是否默认优先使用 Pi（否则优先使用 Codex CLI）？(y/n)",
                    gpt_default,
                ).lower()
                changes["PI_PREFER_FOR_GPT"] = "true" if gpt_ans in ("y", "yes", "是") else "false"
            else:
                changes["PI_PREFER_FOR_GPT"] = config.get("prefer_pi_gpt_setting") if config.get("prefer_pi_gpt_setting") in ("true", "false") else "false"
        if agent == "codex" and not info["default_model"]:
            print("留空将沿用 ~/.codex/config.toml 中的默认模型；需要登录账号可运行 codex login。")
        mode = ask("认证模式（auto / account / api）", config["auth"])
        while mode not in ("auto", "account", "api"):
            mode = ask("请输入 auto、account 或 api", config["auth"])
        changes[f"{prefix}_AUTH"] = mode
        if mode == "api":
            base = ask("Base URL，回车使用已有值或官方默认", config["base"])
            parse_url(base, f"{prefix}_BASE_URL")
            changes[f"{prefix}_BASE_URL"] = base
            if config["key"] or any(config["native"]["keys"]):
                key_hint = "回车沿用已有 Key"
            else:
                key_hint = "回车可稍后填写"
            key = getpass.getpass(f"API Key（{key_hint}） > ").strip()
            if key:
                changes[f"{prefix}_API_KEY"] = key
        changes[f"{prefix}_DEFAULT_MODEL"] = ask("默认模型", config["model"])
        changes[f"{prefix}_DEFAULT_EFFORT"] = ask("默认 effort", config["effort"])
    update_env(path, changes)
    print(f"\n已保存 {path}")
