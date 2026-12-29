"""One function, ask(), and two interchangeable AIs behind it: Claude Code and Ollama."""
import json
import os
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from . import store


class LLMError(RuntimeError):
    pass


# Set when this app is itself started from inside a Claude Code session.
SESSION_VARS = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT", "CLAUDE_CODE_SESSION_ID")


def ask(system, prompt, schema, timeout=420):
    """Return a dict that follows `schema`."""
    conf = store.settings()
    if conf["provider"] == "ollama":
        return _ollama(conf, system, prompt, schema, timeout)
    return _claude(conf, system, prompt, schema, timeout)


def claude_path():
    found = shutil.which("claude")
    if found:
        return found
    local = Path.home() / ".local" / "bin" / ("claude.exe" if os.name == "nt" else "claude")
    return str(local) if local.exists() else None


def _claude(conf, system, prompt, schema, timeout):
    exe = claude_path()
    if not exe:
        raise LLMError("Claude Code was not found on this computer.")
    # No tools, plugins, MCP servers or saved session: text in, JSON out. A hostile
    # job posting has nothing it could make Claude do.
    argv = [exe, "-p", "--output-format", "json", "--json-schema", json.dumps(schema), "--tools", "",
            "--safe-mode", "--strict-mcp-config", "--no-session-persistence", "--system-prompt", system]
    if conf["claude_model"]:
        argv += ["--model", conf["claude_model"]]
    env = {k: v for k, v in os.environ.items() if k not in SESSION_VARS}
    try:
        run = subprocess.run(argv, input=prompt, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", env=env, cwd=tempfile.gettempdir(), timeout=timeout)
    except subprocess.TimeoutExpired:
        raise LLMError("Claude took too long to answer. Try again.")
    try:
        reply = json.loads(run.stdout)
    except json.JSONDecodeError:
        raise LLMError(f"Claude Code failed: {(run.stderr or run.stdout).strip()[:300] or 'no output'}")
    if reply.get("is_error") or not isinstance(reply.get("structured_output"), dict):
        raise LLMError(f"Claude Code could not answer: {str(reply.get('result') or reply.get('subtype'))[:300]}")
    return reply["structured_output"]


def _ollama(conf, system, prompt, schema, timeout):
    if not conf["ollama_model"]:
        raise LLMError("Choose a local model in Settings first.")
    if urlsplit(conf["ollama_url"]).hostname not in ("127.0.0.1", "localhost", "::1"):
        raise LLMError("The Ollama address must be on this computer.")
    body = {"model": conf["ollama_model"], "stream": False, "format": schema,
            "options": {"temperature": 0.2, "num_ctx": 16384},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    request = urllib.request.Request(conf["ollama_url"].rstrip("/") + "/api/chat", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout * 3) as response:
            return json.loads(json.load(response)["message"]["content"])
    except (urllib.error.URLError, TimeoutError) as exc:
        raise LLMError(f"The local model did not answer. Is Ollama running? ({exc})")
    except (KeyError, json.JSONDecodeError):
        raise LLMError("The local model gave an unusable answer. Try again or use a larger model.")
