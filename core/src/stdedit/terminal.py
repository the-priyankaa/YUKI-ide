"""terminal.py — embedded PTY terminal with bounded scrollback.

Stdlib only. POSIX uses a real pseudo-terminal (``pty`` + a subprocess in its
own session); Windows uses pipes because ConPTY needs ctypes glue that cannot
be validated in this environment. Sessions spawn lazily and are torn down
with process-group kill plus thread join, so no orphan or reader thread
survives editor exit.

The Rust core ABI only exposes QuickOpen scoring, so PTY work stays in Python.
"""
from __future__ import annotations

import collections
import curses
import os
import shutil
import signal
import subprocess
import threading
from typing import Callable, Optional

try:  # POSIX PTY support
    import fcntl
    import pty
    import select
    import struct
    import termios
except ImportError:  # Windows
    fcntl = pty = select = struct = termios = None  # type: ignore

SCROLLBACK_LIMIT = 2000
TERM_PAIR_BASE = 100  # init_pair slots 100..107 reserved for ANSI fg colors

# Use curses constants instead of hardcoded numbers: KEY_UP/KEY_DOWN and
# KEY_PPAGE/KEY_NPAGE are not the values their F-key neighbours suggest.
K_BACKSPACE = (8, curses.KEY_BACKSPACE, 127)
K_UP, K_DOWN = curses.KEY_UP, curses.KEY_DOWN
K_PPAGE, K_NPAGE = curses.KEY_PPAGE, curses.KEY_NPAGE
K_F2, K_F3, K_F4, K_F8 = (curses.KEY_F2, curses.KEY_F3,
                          curses.KEY_F4, curses.KEY_F8)

_SHELLS = ["bash", "zsh", "fish", "pwsh", "powershell", "sh"]


def detect_shell(preferred: Optional[str] = None,
                 which: Callable[[str], Optional[str]] = shutil.which) -> list[str]:
    """First usable shell argv. Never reads or executes workspace files."""
    for name in ([preferred] if preferred else []) + _SHELLS:
        if name and which(name):
            return [name]
    return ["cmd.exe"] if os.name == "nt" else ["/bin/sh"]


def _set_winsize(fd: int, rows: int, cols: int) -> None:
    if fcntl is None:
        return
    try:
        fcntl.ioctl(fd, termios.TIOCSWINSZ,
                    struct.pack("HHHH", max(1, rows), max(1, cols), 0, 0))
    except (OSError, AttributeError):
        pass


class Screen:
    """ANSI-aware scrollback buffer.

    Cells are ``(char, (fg, bg, bold))`` pairs; ``snapshot()`` coalesces them
    into styled runs.  Only escape sequences that matter in a shell are
    interpreted (SGR, CR, LF, BS, erase line/screen, cursor up/down); all
    others are ignored.
    """

    def __init__(self, limit: int = SCROLLBACK_LIMIT) -> None:
        self.limit = max(1, int(limit))
        self.lines: "collections.deque[list]" = collections.deque(
            [[]], maxlen=self.limit)
        self.fg: Optional[int] = None
        self.bg: Optional[int] = None
        self.bold = False
        self._col = 0
        self._state = "text"
        self._seq = ""

    def _style(self):
        return (self.fg, self.bg, self.bold)

    def _put(self, ch: str) -> None:
        line = self.lines[-1]
        cell = (ch, self._style())
        if self._col < len(line):
            line[self._col] = cell
        else:
            line.append(cell)
        self._col += 1

    def _sgr(self, params: str) -> None:
        codes = [int(p) if p.isdigit() else 0 for p in params.split(";")]
        for code in codes:
            if code == 0:
                self.fg = self.bg = None
                self.bold = False
            elif code == 1:
                self.bold = True
            elif code == 22:
                self.bold = False
            elif code == 39:
                self.fg = None
            elif code == 49:
                self.bg = None
            elif 30 <= code <= 37 or 90 <= code <= 97:
                self.fg = code
            elif 40 <= code <= 47 or 100 <= code <= 107:
                self.bg = code

    def _csi(self, seq: str) -> None:
        cmd = seq[-1]
        params = seq[:-1]
        first = int(params.split(";")[0]) if params.split(";")[0].isdigit() else 0
        if cmd == "m":
            self._sgr(params)
        elif cmd == "K":  # erase line
            self.lines[-1] = []
            self._col = 0
        elif cmd == "J" and first in (2, 3):  # erase screen
            self.lines.clear()
            self.lines.append([])
            self._col = 0
        elif cmd == "A":  # cursor up: drop rewritten lines
            for _ in range(min(max(1, first), len(self.lines) - 1)):
                if len(self.lines) > 1:
                    self.lines.pop()
            self._col = 0
        elif cmd == "B":  # cursor down
            for _ in range(min(max(1, first), 100)):
                self.lines.append([])
            self._col = 0

    def feed(self, data: str) -> None:
        for ch in data:
            if self._state == "esc":
                if ch == "[":
                    self._state, self._seq = "csi", ""
                elif ch == "]":
                    self._state, self._seq = "osc", ""
                elif ch in "()#":
                    self._state = "esc2"
                else:
                    self._state = "text"
            elif self._state == "esc2":
                self._state = "text"
            elif self._state == "osc":
                if ch == "\x07":
                    self._state = "text"
                elif ch == "\x1b":
                    self._state = "osc_esc"
            elif self._state == "osc_esc":
                self._state = "text" if ch == "\\" else "osc"
            elif self._state == "csi":
                self._seq += ch
                if ch.isalpha() or ch in "@~`":
                    self._csi(self._seq)
                    self._state, self._seq = "text", ""
            elif ch == "\x1b":
                self._state = "esc"
            elif ch == "\r":
                self._col = 0
            elif ch == "\n":
                self.lines.append([])
                self._col = 0
            elif ch == "\b":
                self._col = max(0, self._col - 1)
            elif ch == "\t":
                for _ in range(4):
                    self._put(" ")
            else:
                self._put(ch)

    def snapshot(self, tail: Optional[int] = None) -> list[list]:
        lines = list(self.lines)
        if tail:
            lines = lines[-tail:]
        out = []
        for line in lines:
            runs = []
            for ch, style in line:
                if runs and runs[-1][1] == style:
                    runs[-1] = (runs[-1][0] + ch, style)
                else:
                    runs.append((ch, style))
            out.append(runs)
        return out


class PtySession:
    """One shell/command process plus its reader thread and scrollback."""

    def __init__(self, argv: list[str], cwd: str, env: Optional[dict] = None,
                 cols: int = 80, rows: int = 24) -> None:
        self.argv = list(argv)
        self.cwd = cwd
        self.env = dict(env or {})
        self.screen = Screen()
        self.lock = threading.Lock()
        self.master_fd: Optional[int] = None
        self.proc: Optional[subprocess.Popen] = None
        self.exitcode: Optional[int] = None
        self._thread: Optional[threading.Thread] = None
        self._stdin = None
        self._closed = False
        self._spawn(cols, rows)

    def _spawn(self, cols: int, rows: int) -> None:
        env = dict(os.environ)
        env.update(self.env)
        if pty is not None:
            master, slave = pty.openpty()
            _set_winsize(slave, rows, cols)
            self.master_fd = master
            self.proc = subprocess.Popen(
                self.argv, cwd=self.cwd, env=env, stdin=slave,
                stdout=slave, stderr=subprocess.STDOUT,
                start_new_session=True, close_fds=True)
            os.close(slave)
        else:
            self.proc = subprocess.Popen(
                self.argv, cwd=self.cwd, env=env, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            self._stdin = self.proc.stdin
            self.master_fd = self.proc.stdout.fileno() if self.proc.stdout else None
        self._thread = threading.Thread(target=self._reader, daemon=True)
        self._thread.start()

    def _reader(self) -> None:
        fd = self.master_fd
        while not self._closed and fd is not None:
            try:
                if select is not None:
                    ready, _, _ = select.select([fd], [], [], 0.2)
                    if not ready:
                        continue
                data = os.read(fd, 65536)
            except (OSError, ValueError):
                break
            if not data:
                break
            with self.lock:
                self.screen.feed(data.decode("utf-8", "replace"))
        self.exitcode = self.proc.poll() if self.proc is not None else None

    def write(self, data: str) -> bool:
        if self._closed:
            return False
        try:
            if pty is not None and self.master_fd is not None:
                os.write(self.master_fd, data.encode("utf-8"))
            elif self._stdin is not None:
                self._stdin.write(data)
                self._stdin.flush()
            return True
        except (OSError, ValueError):
            return False

    def resize(self, rows: int, cols: int) -> None:
        if self.master_fd is not None:
            _set_winsize(self.master_fd, rows, cols)

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def output(self) -> str:
        with self.lock:
            return "\n".join("".join(t for t, _ in line)
                             for line in self.screen.lines)

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        proc = self.proc
        if proc is not None and proc.poll() is None:
            try:
                if pty is not None:
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
                else:
                    proc.terminate()
            except OSError:
                pass
            try:
                proc.wait(timeout=0.3)
            except subprocess.TimeoutExpired:
                try:
                    if pty is not None:
                        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                    else:
                        proc.kill()
                except OSError:
                    pass
        if self._thread is not None:
            self._thread.join(timeout=0.5)
        if pty is not None and self.master_fd is not None:
            try:
                os.close(self.master_fd)
            except OSError:
                pass
        self.master_fd = None
        if self._stdin is not None:
            try:
                self._stdin.close()
            except OSError:
                pass


class _Tab:
    def __init__(self, session: PtySession, title: str) -> None:
        self.session = session
        self.title = title
        self.history: list[str] = []
        self.hidx = 0
        self.entry = ""


class TerminalUI:
    """Tabs, one optional split, history and bounded scrollback state."""

    def __init__(self, cwd: str, which: Callable[[str], Optional[str]] = shutil.which) -> None:
        self.cwd = cwd or os.getcwd()
        self._which = which
        self.visible = False
        self.height = 12
        self.split = False
        self.tabs: list[_Tab] = []
        self.active = 0
        self.focus_pane = 0
        self.scroll = 0

    @property
    def session(self) -> Optional[PtySession]:
        return self.tabs[self.active].session if self.tabs else None

    def show(self) -> None:
        if not self.tabs:
            self.new_tab()
        self.visible = True

    def toggle(self) -> None:
        if self.visible:
            self.visible = False
        else:
            self.show()

    def new_tab(self, argv: Optional[list[str]] = None, cwd: Optional[str] = None,
                env: Optional[dict] = None, title: Optional[str] = None) -> Optional[_Tab]:
        cmd = argv or detect_shell(which=self._which)
        try:
            session = PtySession(cmd, cwd or self.cwd, env, rows=self.height)
        except OSError:
            return None
        tab = _Tab(session, title or " ".join(cmd))
        self.tabs.append(tab)
        self.active = len(self.tabs) - 1
        self.scroll = 0
        return tab

    def close_tab(self, index: Optional[int] = None) -> None:
        if not self.tabs:
            return
        idx = self.active if index is None else index
        self.tabs[idx].session.close()
        self.tabs.pop(idx)
        self.active = min(self.active, max(0, len(self.tabs) - 1))
        if not self.tabs:
            self.visible = False
            self.split = False

    def next_tab(self) -> None:
        if len(self.tabs) > 1:
            self.active = (self.active + 1) % len(self.tabs)
            self.scroll = 0

    def toggle_split(self) -> None:
        self.split = len(self.tabs) > 1 and not self.split
        self.focus_pane = 0

    def resize(self, delta: int) -> None:
        self.height = max(4, min(30, self.height + delta))
        if self.session is not None:
            self.session.resize(self.height, 80)

    def focus_session(self) -> Optional[PtySession]:
        if not self.tabs:
            return None
        idx = self.active
        if self.split and self.focus_pane == 1:
            idx = (self.active + 1) % len(self.tabs)
        return self.tabs[idx].session

    def handle_key(self, key, rows: int, cols: int) -> None:
        sess = self.focus_session()
        if sess is None:
            return
        sess.resize(rows, cols)
        tab = self.tabs[self.active if not (self.split and self.focus_pane)
                        else (self.active + 1) % len(self.tabs)]
        if key in K_BACKSPACE:
            if tab.entry:
                tab.entry = tab.entry[:-1]
            sess.write("\x7f")
            return
        if key in (K_UP, K_DOWN):
            if tab.history:
                step = -1 if key == K_UP else 1
                tab.hidx = max(0, min(len(tab.history), tab.hidx + step))
                text = tab.history[tab.hidx] if tab.hidx < len(tab.history) else ""
                tab.entry = text
                sess.write("\x15" + text)
            return
        if key in (K_PPAGE, K_NPAGE):
            self.scroll = max(0, self.scroll + (3 if key == K_PPAGE else -3))
            return
        if key == K_F2:
            self.toggle_split()
            return
        if key == K_F3:
            self.new_tab()
            return
        if key == K_F4:
            self.next_tab()
            return
        if key == K_F8:
            self.close_tab()
            return
        if key in ("\n", "\r"):
            if tab.entry.strip():
                tab.history.append(tab.entry)
            tab.hidx = len(tab.history)
            tab.entry = ""
            self.scroll = 0
            sess.write("\n")
            return
        if isinstance(key, str) and key:
            if key == "\t":
                sess.write("\t")
            elif ord(key[0]) < 32:  # Ctrl-C, Ctrl-D, ...
                sess.write(key[0])
            elif len(key) == 1:
                sess.write(key)
                tab.entry += key
        elif isinstance(key, int):
            ch = chr(key)
            if ord(ch) < 32:
                sess.write(ch)

    def close(self) -> None:
        self.visible = False
        while self.tabs:
            self.close_tab(0)
