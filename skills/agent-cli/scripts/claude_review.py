"""Route Claude Code shell permission prompts to the calling Antigravity turn."""

import json
import secrets
import shlex
import socket
import sys
import threading
import time
from pathlib import Path
from socketserver import StreamRequestHandler, ThreadingUnixStreamServer


REVIEW_TIMEOUT = 120
LIMIT = 32_768
SHELL_TOOLS = {"Bash", "PowerShell"}
READ_ONLY = {"pwd", "true", "ls", "ls -l", "ls -la", "ls -al"}
DENY = {"behavior": "deny", "message": "Shell request not approved by Antigravity. Do not bypass the review."}


def exchange(path, data, timeout):
    with socket.socket(socket.AF_UNIX) as conn:
        conn.settimeout(timeout)
        conn.connect(str(path))
        conn.sendall((json.dumps(data) + "\n").encode())
        with conn.makefile("rb") as reader:
            return json.loads(reader.readline(LIMIT))


class ReviewHandler(StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(5)
        try:
            data = json.loads(self.rfile.readline(LIMIT))
            result = self.server.broker.handle(data)
            self.wfile.write((json.dumps(result) + "\n").encode())
        except (OSError, ValueError, TypeError):
            pass


class ReviewBroker:
    def __init__(self, directory, cwd, session_id, secret_values):
        self.path = directory / "check.sock"
        self.cwd = cwd
        self.session_id = session_id
        self.secret_values = secret_values
        self.lock = threading.Lock()
        self.pending = {}
        self.reviewed = {}
        self.closed = False

    def __enter__(self):
        self.server = ThreadingUnixStreamServer(str(self.path), ReviewHandler)
        self.server.daemon_threads = True
        self.server.broker = self
        self.path.chmod(0o600)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        with self.lock:
            self.closed = True
            for ready, decision, _ in self.pending.values():
                decision[:] = [False]
                ready.set()
        self.server.shutdown()
        self.server.server_close()

    def settings(self):
        script = Path(__file__).resolve()
        command = shlex.join([sys.executable, "-B", str(script), str(self.path)])
        hook = [{
            "matcher": "Bash|PowerShell",
            "hooks": [{"type": "command", "command": command, "timeout": REVIEW_TIMEOUT + 10}],
        }]
        return {
            "permissions": {"ask": ["Bash", "PowerShell"]},
            "hooks": {"PreToolUse": hook, "PermissionRequest": hook},
        }

    def handle(self, data):
        if not isinstance(data, dict):
            return DENY
        if data.get("action") == "decision":
            ticket, decision = data.get("ticket"), data.get("decision")
            if isinstance(ticket, str) and decision in ("allow", "deny"):
                with self.lock:
                    pending = self.pending.pop(ticket, None)
                    if pending is not None and time.monotonic() < pending[2] and not self.closed:
                        ready, selected, _ = pending
                        selected.append(decision == "allow")
                        ready.set()
                        return {"accepted": True}
            return {"accepted": False}
        event, name, supplied = data.get("hook_event_name"), data.get("tool_name"), data.get("tool_input")
        if (event not in ("PreToolUse", "PermissionRequest") or
                data.get("session_id") != self.session_id or data.get("permission_mode") != "auto" or
                not isinstance(name, str) or name not in SHELL_TOOLS or not isinstance(supplied, dict) or
                not isinstance(data.get("cwd"), str)):
            return DENY
        cwd = Path(data["cwd"]).resolve()
        command = supplied.get("command")
        if not cwd.is_relative_to(self.cwd) or not isinstance(command, str) or not command.strip():
            return DENY
        serialized = json.dumps(supplied, ensure_ascii=False, sort_keys=True)
        if any(value in serialized or json.dumps(value, ensure_ascii=False)[1:-1] in serialized
               for value in self.secret_values):
            return DENY
        if supplied.get("dangerouslyDisableSandbox"):
            return DENY
        match = (name, str(cwd), serialized)
        if event == "PermissionRequest":
            with self.lock:
                expires = self.reviewed.pop(match, 0)
                return {"behavior": "allow"} if not self.closed and expires > time.monotonic() else DENY
        read_only = name == "Bash" and command.strip() in READ_ONLY and not supplied.get("run_in_background")
        if read_only or self.request_decision(name, cwd, supplied):
            with self.lock:
                if not self.closed:
                    now = time.monotonic()
                    self.reviewed = {key: expiry for key, expiry in self.reviewed.items() if expiry > now}
                    self.reviewed[match] = now + REVIEW_TIMEOUT
                    return {"behavior": "allow"}
        return DENY

    def request_decision(self, name, cwd, supplied):
        ticket, ready, decision = secrets.token_urlsafe(32), threading.Event(), []
        with self.lock:
            if self.closed:
                return False
            self.pending[ticket] = (ready, decision, time.monotonic() + REVIEW_TIMEOUT)
        try:
            print("agent-cli-approval " + json.dumps({
                "tool": name, "cwd": str(cwd), "input": supplied, "socket": str(self.path), "ticket": ticket,
                "expires_in": REVIEW_TIMEOUT,
            }), file=sys.stderr, flush=True)
            ready.wait(REVIEW_TIMEOUT)
        finally:
            with self.lock:
                self.pending.pop(ticket, None)
        return decision == [True]


def answer(path):
    value = json.loads(sys.stdin.read(LIMIT))
    result = exchange(path, {"action": "decision", "ticket": value["ticket"], "decision": value["decision"]}, 5)
    if not result.get("accepted"):
        raise ValueError("审批票据已过期、已使用或不属于这次运行。")


if __name__ == "__main__":
    decision = DENY
    event = "PreToolUse"
    try:
        value = json.loads(sys.stdin.read(LIMIT))
        request = {name: value.get(name) for name in ("hook_event_name", "session_id", "permission_mode",
                   "tool_name", "tool_input", "cwd")}
        event = request["hook_event_name"]
        decision = exchange(sys.argv[1], request, REVIEW_TIMEOUT + 5)
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    if event == "PermissionRequest":
        result = {"hookEventName": event, "decision": decision}
    else:
        result = {"hookEventName": "PreToolUse",
                  "permissionDecision": "ask" if decision["behavior"] == "allow" else "deny"}
        if decision["behavior"] == "deny":
            result["permissionDecisionReason"] = DENY["message"]
    print(json.dumps({"hookSpecificOutput": result}))
