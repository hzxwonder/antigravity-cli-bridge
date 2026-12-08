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
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.9 / 3.10 fallback
    tomllib = None


AGENTS = {"claude": "CLAUDE_CODE", "dsh": "DSH", "codex": "CODEX"}
NATIVE_KEYS = {
    "claude": ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"),
    "dsh": ("DEEPSEEK_API_KEY",),
    "codex": ("CODEX_API_KEY", "OPENAI_API_KEY"),
}
NATIVE_URLS = {
    "claude": "ANTHROPIC_BASE_URL",
    "dsh": "DEEPSEEK_BASE_URL",
    "codex": "OPENAI_BASE_URL",
}
ASSIGNMENT = re.compile(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z_0-9]*)\s*=(.*)")
FIELDS = ("AUTH", "BIN", "BASE_URL", "API_KEY", "DEFAULT_MODEL", "DEFAULT_EFFORT")
KNOWN_KEYS = {f"{prefix}_{field}" for prefix in AGENTS.values() for field in FIELDS}
KNOWN_KEYS.add("CLAUDE_CODE_KEY_HEADER")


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
        if match and match[1] in ("model", "model_reasoning_effort", "openai_base_url", "model_provider"):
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
            model=model or "deepseek-flash",
            effort=selector.get("reasoningEffort")
            or adapter.get("reasoningEffort") or "high",
        )
    else:
        native = codex_settings()
        details.update(
            model=text_value(native.get("model")),
            effort=text_value(native.get("model_reasoning_effort")) or "medium",
            base=details["base"] or text_value(native.get("openai_base_url")),
            provider=text_value(native.get("model_provider")),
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


def native_status(agent, config, cwd):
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
    if agent == "codex":
        auth_file = codex_home() / "auth.json"
        result["native_auth"] = (
            "cli-missing" if not binary else
            "environment" if any(native["keys"]) else
            "auth-store-present" if auth_file.is_file() else "login-or-key-needed"
        )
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
        info = native_status(agent, config, cwd)
        print(f"\n{agent} · {info['bin'] or '未找到 CLI'} · {info['native_auth']}")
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
