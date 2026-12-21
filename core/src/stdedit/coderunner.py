"""coderunner.py — integrated run/compile with clickable diagnostics.

Commands come from built-in defaults plus ``~/.config/stdedit/run.json``.
Workspace files are never read as configuration: executing a checked-out
``run.json`` would violate the no-untrusted-workspace-commands rule.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
from pathlib import Path
from typing import Callable, Optional

from . import terminal

CONFIG_DIR = Path.home() / ".config" / "stdedit"
CONFIG_FILE = CONFIG_DIR / "run.json"

# language -> (run template, compile template or None)
DEFAULT_COMMANDS = {
    "python": ("python3 -u {file}", None),
    "javascript": ("node {file}", None),
    "typescript": ("node {file}", None),
    "rust": ("cargo run --quiet --manifest-path {manifest}", "cargo build --manifest-path {manifest}"),
    "c": ("{out}", "gcc -Wall {file} -o {out}"),
    "cpp": ("{out}", "g++ -Wall {file} -o {out}"),
    "go": ("go run {file}", None),
    "java": ("java -cp {dir} {main}", "javac {file}"),
    "shell": ("bash {file}", None),
    "ruby": ("ruby {file}", None),
    "php": ("php {file}", None),
}

_DIAG = re.compile(
    r"(?P<path>[^\s:]+\.[A-Za-z0-9]+):(?P<line>\d+)(?::(?P<col>\d+))?:\s*"
    r"(?P<msg>(?:error|warning|Error|Warning|note)[^\n]*)")
_TRACEBACK = re.compile(r'File "([^"]+)", line (\d+)')


def load_config() -> dict:
    """Load user overrides. Only the home config is trusted."""
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError, ValueError):
        return {}


def _template(language: str, mode: str, config: dict) -> Optional[str]:
    commands = config.get("commands") if isinstance(config.get("commands"), dict) else {}
    key = language or "plaintext"
    if key in commands:
        value = commands[key]
        if isinstance(value, dict):
            value = value.get(mode)
        if isinstance(value, str):
            return value
    spec = DEFAULT_COMMANDS.get(key)
    if spec is None:
        return None
    return spec[0] if mode == "run" else spec[1]


def command_for(path: str, language: str, mode: str = "run", config: Optional[dict] = None,
                which: Callable[[str], Optional[str]] = shutil.which):
    """Return (argv, cwd, env, reason). argv is None when toolchain is absent."""
    config = config if config is not None else load_config()
    template = _template(language, mode, config)
    if not template:
        return None, None, {}, f"No {mode} command for {language or 'this file'}"
    directory = os.path.dirname(os.path.abspath(path))
    name = os.path.splitext(os.path.basename(path))[0]
    values = {
        "file": shlex.quote(os.path.abspath(path)),
        "dir": shlex.quote(directory),
        "out": shlex.quote(os.path.join(directory, name)),
        "manifest": shlex.quote(os.path.join(directory, "Cargo.toml")),
        "main": name,
    }
    try:
        argv = shlex.split(template.format(**values))
    except (KeyError, ValueError) as exc:
        return None, None, {}, f"Bad run command: {exc}"
    if not argv or which(argv[0]) is None:
        return None, None, {}, f"Toolchain '{argv[0] if argv else ''}' not found"
    env = dict(config.get("env")) if isinstance(config.get("env"), dict) else {}
    return argv, directory, env, ""


def parse_errors(output: str) -> list[dict]:
    """Extract compiler/interpreter locations for clickable navigation."""
    found: list[dict] = []
    seen = set()
    for match in _DIAG.finditer(output):
        path = match.group("path")
        line = int(match.group("line"))
        key = (path, line, match.group("msg")[:40])
        if key in seen:
            continue
        seen.add(key)
        found.append({"path": path, "line": line,
                      "col": int(match.group("col") or 1),
                      "message": match.group("msg").strip()})
    for path, line in _TRACEBACK.findall(output):
        key = (path, int(line), "")
        if key in seen:
            continue
        seen.add(key)
        found.append({"path": path, "line": int(line), "col": 1,
                      "message": "Traceback frame"})
    return found


class Runner:
    """Owns the integrated run tab; stop kills the whole process group."""

    def __init__(self, ui: terminal.TerminalUI, config: Optional[dict] = None,
                 which: Callable[[str], Optional[str]] = shutil.which) -> None:
        self.ui = ui
        self.config = config if config is not None else load_config()
        self._which = which
        self.tab: Optional[terminal._Tab] = None

    def run(self, path: str, language: str, mode: str = "run") -> tuple[bool, str]:
        argv, cwd, env, reason = command_for(
            path, language, mode, self.config, self._which)
        if argv is None:
            return False, reason
        self.stop()
        self.tab = self.ui.new_tab(argv=argv, cwd=cwd, env=env,
                                   title=f"{mode}: {os.path.basename(path)}")
        if self.tab is None:
            return False, "Could not start run process"
        return True, f"Running {os.path.basename(path)} — {' '.join(argv)}"

    def compile(self, path: str, language: str) -> tuple[bool, str]:
        return self.run(path, language, mode="compile")

    def stop(self) -> bool:
        if self.tab is None:
            return False
        self.tab.session.close()
        self.tab = None
        return True

    def restart(self, path: str, language: str) -> tuple[bool, str]:
        return self.run(path, language)

    def alive(self) -> bool:
        return self.tab is not None and self.tab.session.alive()

    def errors(self) -> list[dict]:
        if self.tab is None:
            return []
        return parse_errors(self.tab.session.output())
