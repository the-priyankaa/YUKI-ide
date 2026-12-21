"""stdlib-only Language Server Protocol client.

No third-party packages. Servers are started on demand from a configuration
table, spoken to over JSON-RPC on stdin/stdout by daemon threads, and stopped
after an idle timeout. Missing servers are a normal no-op: the editor keeps
its local suggestions and never blocks.
"""
from __future__ import annotations

import json
import os
import queue
import shlex
import shutil
import subprocess
import threading
import time
from concurrent.futures import Future
from pathlib import Path

DEBOUNCE = 0.25
IDLE_TIMEOUT = 300.0
REQUEST_TIMEOUT = 1.0

# Add a language by adding one entry here. Each candidate is a command line;
# the first executable found on PATH wins.
SERVERS = {
    "rust": {"language_id": "rust", "commands": [["rust-analyzer"]],
             "roots": ["Cargo.toml"]},
    "python": {"language_id": "python",
               "commands": [["pyright", "--stdio"], ["pylsp"]],
               "roots": ["pyproject.toml", "setup.py", "requirements.txt"]},
    "javascript": {"language_id": "javascript",
                   "commands": [["typescript-language-server", "--stdio"]],
                   "roots": ["package.json"]},
    "typescript": {"language_id": "typescript",
                   "commands": [["typescript-language-server", "--stdio"]],
                   "roots": ["package.json", "tsconfig.json"]},
    "c": {"language_id": "c", "commands": [["clangd"]],
          "roots": ["compile_commands.json", "CMakeLists.txt"]},
    "cpp": {"language_id": "cpp", "commands": [["clangd"]],
            "roots": ["compile_commands.json", "CMakeLists.txt"]},
    "java": {"language_id": "java", "commands": [["jdtls"]],
             "roots": ["pom.xml", "build.gradle"]},
    "go": {"language_id": "go", "commands": [["gopls"]],
           "roots": ["go.mod"]},
}

_find_cache = {}
_find_lock = threading.Lock()


def reset_detection_cache() -> None:
    with _find_lock:
        _find_cache.clear()


def _resolve_command(language, command=None):
    if command:
        parts = shlex.split(command) if isinstance(command, str) else list(command)
        if parts and shutil.which(parts[0]):
            return parts
    spec = SERVERS.get(language)
    if not spec:
        return None
    for parts in spec["commands"]:
        with _find_lock:
            found = _find_cache.get(parts[0])
            if found is None:
                found = shutil.which(parts[0])
                _find_cache[parts[0]] = found or False
        if found:
            return list(parts)
    return None


def detect_server(language, command=None):
    """Return ``(command, language_id)`` for an installed server, or None."""
    parts = _resolve_command(language, command)
    if not parts:
        return None
    return parts, SERVERS.get(language, {}).get("language_id", language)


def file_uri(path):
    return Path(os.path.abspath(os.path.expanduser(path))).as_uri()


def uri_path(uri):
    """Convert a ``file:`` LSP URI back to a local path, or None."""
    if not str(uri).startswith("file:"):
        return None
    try:
        from urllib.parse import unquote, urlparse
        return os.path.realpath(unquote(urlparse(str(uri)).path))
    except (ValueError, TypeError):
        return None


def encode_message(message) -> bytes:
    body = json.dumps(message, ensure_ascii=False).encode("utf-8")
    return (f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)


def read_message(stream):
    """Read one LSP frame. Returns None at EOF."""
    length = None
    while True:
        line = stream.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        if line.lower().startswith(b"content-length:"):
            try:
                length = int(line.split(b":", 1)[1].strip())
            except ValueError:
                return None
    if length is None:
        return None
    body = stream.read(length)
    if len(body) != length:
        return None
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def utf16_offset(line, index):
    """Convert a Python character column to a UTF-16 code-unit column."""
    return len(line[:index].encode("utf-16-le")) // 2


def py_column(line, units):
    """Convert a UTF-16 code-unit column to a Python character column."""
    encoded = line.encode("utf-16-le")
    return len(encoded[:units * 2].decode("utf-16-le", "ignore"))


def _text_of(content):
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return str(content.get("value", ""))
    if isinstance(content, list):
        return "\n".join(_text_of(part) for part in content)
    return ""


def completion_labels(response):
    items = (response or {}).get("items", response or [])
    if not isinstance(items, list):
        return []
    labels = []
    for item in items:
        if isinstance(item, dict):
            label = item.get("label") or item.get("insertText")
            if label:
                labels.append(str(label))
    return labels


def hover_text(response):
    return _text_of((response or {}).get("contents", "")).strip()


def signature_text(response):
    sigs = (response or {}).get("signatures", [])
    if not sigs:
        return ""
    sig = sigs[0]
    label = sig.get("label", "")
    doc = _text_of(sig.get("documentation", ""))
    return (label + "\n" + doc).strip() if doc else str(label)


def location_items(response):
    """Normalize definition/references responses to ``(uri, line, char)``."""
    if isinstance(response, dict):
        response = [response]
    if not isinstance(response, list):
        return []
    out = []
    for item in response:
        if not isinstance(item, dict):
            continue
        if "targetUri" in item:  # DocumentLink
            uri = item.get("targetUri")
            pos = item.get("range", {}).get("start", {})
        else:
            uri = item.get("uri")
            pos = (item.get("range") or item.get("targetSelectionRange")
                   or {}).get("start", {})
        if uri:
            out.append((str(uri), int(pos.get("line", 0)),
                        int(pos.get("character", 0))))
    return out


def workspace_edits(response):
    """Return edits for one document from a WorkspaceEdit response.

    Formatting replies are a bare list of TextEdit, so accept both shapes.
    """
    if isinstance(response, list):
        return [e for e in response if isinstance(e, dict) and "range" in e]
    if not isinstance(response, dict):
        return []
    changes = response.get("changes") or {}
    edits = []
    for items in changes.values():
        edits.extend(items)
    for change in response.get("documentChanges") or []:
        if isinstance(change, dict) and change.get("edits"):
            edits.extend(change["edits"])
    return [e for e in edits if isinstance(e, dict) and "range" in e]


def code_action_titles(response):
    if not isinstance(response, list):
        return []
    return [str(a.get("title", "Fix")) for a in response
            if isinstance(a, dict) and a.get("edit")]


def code_action_edits(response, index=0):
    if not isinstance(response, list):
        return []
    actions = [a for a in response if isinstance(a, dict) and a.get("edit")]
    if 0 <= index < len(actions):
        return workspace_edits(actions[index]["edit"])
    return []


def apply_edits(text, edits):
    """Apply LSP text edits to *text*; newest positions first."""
    out = str(text)
    ordered = sorted(
        edits,
        key=lambda e: (e.get("range", {}).get("start", {}).get("line", 0),
                       e.get("range", {}).get("start", {}).get("character", 0)),
        reverse=True,
    )
    for edit in ordered:
        rng = edit.get("range") or {}
        start, end = rng.get("start", {}), rng.get("end", {})
        lines = out.split("\n")
        sl, sc = int(start.get("line", 0)), int(start.get("character", 0))
        el, ec = int(end.get("line", 0)), int(end.get("character", 0))
        if sl >= len(lines) or el >= len(lines):
            continue
        if sl == el:
            lines[sl] = lines[sl][:sc] + str(edit.get("newText", "")) + lines[sl][ec:]
        else:
            lines[sl] = lines[sl][:sc] + str(edit.get("newText", "")) + lines[el][ec:]
            del lines[sl + 1:el + 1]
        out = "\n".join(lines)
    return out


def diagnostic_counts(diagnostics):
    errors = warnings = 0
    for diag in diagnostics or []:
        severity = diag.get("severity", 1)
        if severity == 1:
            errors += 1
        elif severity in (2, 3):
            warnings += 1
    return errors, warnings


def location_label(item, root_dir):
    uri, line, char = item
    path = uri_path(uri) or str(uri)
    try:
        rel = os.path.relpath(path, root_dir)
    except (ValueError, OSError):
        rel = path
    display = rel if not rel.startswith("..") else path
    return f"{display}:{line + 1}:{char + 1}"


class Client:
    """One server process. All I/O happens on daemon threads."""

    def __init__(self, command, language_id, root, uri, text, diagnostics_cb):
        self.command = list(command)
        self.language_id = language_id
        self.root = os.path.abspath(root)
        self.uri = uri
        self.diagnostics_cb = diagnostics_cb
        self.diagnostics = []
        self.version = 0
        self.last_active = time.monotonic()
        self._id = 0
        self._lock = threading.Lock()
        self._futures = {}
        self._queue = queue.Queue()
        self._stop = threading.Event()
        self.proc = None
        try:
            self.proc = subprocess.Popen(
                self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, cwd=self.root if os.path.isdir(self.root) else None,
            )
        except (OSError, ValueError):
            self._stop.set()
            return
        threading.Thread(target=self._writer, name="stdedit-lsp-write", daemon=True).start()
        threading.Thread(target=self._reader, name="stdedit-lsp-read", daemon=True).start()
        self.call("initialize", {
            "processId": os.getpid(),
            "rootUri": file_uri(self.root),
            "capabilities": {"textDocument": {"publishDiagnostics": {}}},
        })
        self.notify("initialized", {})
        self.notify("textDocument/didOpen", {
            "textDocument": {"uri": uri, "languageId": language_id,
                             "version": 0, "text": text},
        })

    def _writer(self):
        while not self._stop.is_set():
            message = self._queue.get()
            if message is _STOP:
                return
            try:
                self.proc.stdin.write(encode_message(message))
                self.proc.stdin.flush()
            except (OSError, ValueError, BrokenPipeError):
                return

    def _reader(self):
        while not self._stop.is_set():
            try:
                message = read_message(self.proc.stdout)
            except (OSError, ValueError):
                break
            if message is None:
                break
            mid = message.get("id")
            method = message.get("method")
            if method and mid is not None:
                self.notify("window/_lspReply", {"id": mid, "error": "unsupported"})
            elif mid is not None:
                with self._lock:
                    future = self._futures.pop(mid, None)
                if future is not None and not future.done():
                    if "error" in message:
                        future.set_exception(RuntimeError(str(message["error"])))
                    else:
                        future.set_result(message.get("result"))
            elif method == "textDocument/publishDiagnostics":
                params = message.get("params") or {}
                if params.get("uri") == self.uri:
                    self.diagnostics = params.get("diagnostics") or []
                    if self.diagnostics_cb:
                        self.diagnostics_cb(self.uri, self.diagnostics)

    def call(self, method, params):
        if self._stop.is_set() or self.proc is None:
            future = Future()
            future.set_result(None)
            return future
        with self._lock:
            self._id += 1
            mid = self._id
            future = Future()
            self._futures[mid] = future
        self.last_active = time.monotonic()
        self._queue.put({"jsonrpc": "2.0", "id": mid, "method": method,
                         "params": params})
        return future

    def notify(self, method, params):
        if self._stop.is_set() or self.proc is None:
            return
        self.last_active = time.monotonic()
        self._queue.put({"jsonrpc": "2.0", "method": method, "params": params})

    def change(self, text):
        self.version += 1
        self.notify("textDocument/didChange", {
            "textDocument": {"uri": self.uri, "version": self.version},
            "contentChanges": [{"text": text}],
        })

    def close(self):
        if self._stop.is_set():
            return
        try:
            self.call("shutdown", None).result(timeout=0.2)
        except Exception:
            pass
        self.notify("exit", None)
        self._queue.put(_STOP)
        self._stop.set()
        try:
            self.proc.terminate()
            self.proc.wait(timeout=0.5)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass
        with self._lock:
            futures = list(self._futures.values())
            self._futures.clear()
        for future in futures:
            if not future.done():
                future.set_result(None)


_STOP = object()


class Manager:
    """Lazy, config-driven LSP manager used by the TUI."""

    def __init__(self, root_dir=".", diagnostics_cb=None, command=None):
        self.root_dir = os.path.abspath(root_dir)
        self.command = command
        self.diagnostics_cb = diagnostics_cb
        self._clients = {}
        self._lock = threading.RLock()
        self._pending = {}
        self._stop = threading.Event()
        try:
            self.override = os.environ.get("STDEDIT_LSP")
        except Exception:
            self.override = None
        self._tick_started = False

    def _start_tick(self):
        with self._lock:
            if self._tick_started or self._stop.is_set():
                return
            self._tick_started = True
        threading.Thread(target=self._tick, name="stdedit-lsp-tick", daemon=True).start()

    def enabled(self):
        return (self.override or "").strip().lower() not in ("0", "off", "false", "no")

    def open(self, filename, language, text):
        if not self.enabled() or not filename:
            return False
        with self._lock:
            if filename in self._clients:
                return True
        detected = detect_server(language, self.command or self.override)
        if not detected:
            return False
        command, language_id = detected
        client = Client(command, language_id, self.root_dir,
                        file_uri(filename), text, self.diagnostics_cb)
        if client.proc is None:
            return False
        with self._lock:
            self._clients[filename] = client
        self._start_tick()
        return True

    def change(self, filename, text):
        with self._lock:
            client = self._clients.get(filename)
            if client is None:
                return
            self._pending[filename] = (text, time.monotonic() + DEBOUNCE)

    def _tick(self):
        while not self._stop.wait(0.05):
            now = time.monotonic()
            with self._lock:
                for path, (text, due) in list(self._pending.items()):
                    if now >= due:
                        client = self._clients.get(path)
                        self._pending.pop(path, None)
                        if client is not None:
                            client.change(text)
                for path, client in list(self._clients.items()):
                    if now - client.last_active > IDLE_TIMEOUT:
                        self._clients.pop(path, None)
                        threading.Thread(target=client.close, daemon=True).start()

    def diagnostics(self, filename):
        with self._lock:
            client = self._clients.get(filename)
            return list(client.diagnostics) if client else []

    def _request(self, filename, method, params):
        with self._lock:
            client = self._clients.get(filename)
        if client is None:
            future = Future()
            future.set_result(None)
            return future
        return client.call(method, params)

    def completion(self, filename, line, char):
        return self._request(filename, "textDocument/completion", {
            "textDocument": {"uri": file_uri(filename)},
            "position": {"line": line, "character": char},
        })

    def hover(self, filename, line, char):
        return self._request(filename, "textDocument/hover", {
            "textDocument": {"uri": file_uri(filename)},
            "position": {"line": line, "character": char},
        })

    def definition(self, filename, line, char):
        return self._request(filename, "textDocument/definition", {
            "textDocument": {"uri": file_uri(filename)},
            "position": {"line": line, "character": char},
        })

    def references(self, filename, line, char):
        return self._request(filename, "textDocument/references", {
            "textDocument": {"uri": file_uri(filename)},
            "position": {"line": line, "character": char},
            "context": {"includeDeclaration": True},
        })

    def rename(self, filename, line, char, new_name):
        return self._request(filename, "textDocument/rename", {
            "textDocument": {"uri": file_uri(filename)},
            "position": {"line": line, "character": char},
            "newName": new_name,
        })

    def signature_help(self, filename, line, char):
        return self._request(filename, "textDocument/signatureHelp", {
            "textDocument": {"uri": file_uri(filename)},
            "position": {"line": line, "character": char},
        })

    def formatting(self, filename):
        return self._request(filename, "textDocument/formatting", {
            "textDocument": {"uri": file_uri(filename)},
            "options": {"tabSize": 4, "insertSpaces": True},
        })

    def code_action(self, filename):
        diagnostics = self.diagnostics(filename)
        return self._request(filename, "textDocument/codeAction", {
            "textDocument": {"uri": file_uri(filename)},
            "range": {"start": {"line": 0, "character": 0},
                      "end": {"line": 0, "character": 0}},
            "context": {"diagnostics": diagnostics},
        })

    def close_file(self, filename):
        """Stop tracking one file (used when the editor opens another file)."""
        with self._lock:
            client = self._clients.pop(filename, None)
            self._pending.pop(filename, None)
        if client is not None:
            threading.Thread(target=client.close, daemon=True).start()

    def close(self):
        self._stop.set()
        with self._lock:
            clients = list(self._clients.values())
            self._clients.clear()
            self._pending.clear()
        for client in clients:
            client.close()
