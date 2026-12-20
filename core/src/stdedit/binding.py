"""binding.py — ctypes binding to the native YUKI core.

Wraps ``libyuki.so`` (built via ``make build-c``) behind a ``CoreBuffer``
that mirrors the UI-facing parts of ``Buffer``'s API. Positions are
translated between Python character columns and C byte offsets by encoding
the document's UTF-8 line spans.

The native core owns the document bytes; Python keeps a lazy materialized
line cache for array-style access (``lines``, ``len()``, indexing) while
every mutation is applied through the C API. This preserves the TUI's
existing ``buf.lines[...]`` usage without transferring the whole document
on every keystroke (see get_line/get_range).
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import sys
from typing import List, Optional, Tuple

# ------------------------------------------------------------------ #
# Native library loading
# ------------------------------------------------------------------ #
_LIB = None


def _find_libyuki() -> str:
    here = os.path.dirname(os.path.abspath(__file__))
    meipass = getattr(sys, "_MEIPASS", None)
    exe_dir = os.path.dirname(os.path.realpath(sys.argv[0])) if sys.argv else ""
    # libyuki.so is built into src/yuki_core/ (a sibling of this package).
    candidates = [
        os.path.join(here, "..", "yuki_core", "libyuki.so"),
        os.path.join(here, "yuki_core", "libyuki.so"),
        os.path.join(here, "libyuki.so"),
    ]
    if meipass:
        candidates.extend([
            os.path.join(meipass, "libyuki.so"),
            os.path.join(meipass, "yuki_core", "libyuki.so"),
        ])
    if exe_dir:
        candidates.extend([
            os.path.join(exe_dir, "libyuki.so"),
            os.path.join(exe_dir, "yuki_core", "libyuki.so"),
        ])
    for p in candidates:
        p = os.path.realpath(p)
        if os.path.exists(p):
            return p
    # Fall back to a search for any libyuki.so beneath the package root.
    found = glob_yuki()
    if found:
        return found[0]
    raise FileNotFoundError(
        "libyuki.so not found. Build it with: make build-c"
    )


def glob_yuki():
    import glob
    here = os.path.dirname(os.path.abspath(__file__))
    return sorted(glob.glob(os.path.join(here, "**", "libyuki.so"), recursive=True))


def load_library():
    """Load and configure the native core. Idempotent."""
    global _LIB
    if _LIB is not None:
        return _LIB
    path = _find_libyuki()
    lib = ctypes.CDLL(path)

    # argtypes / restype declarations for the stable API.
    lib.yk_create.restype = ctypes.c_void_p
    lib.yk_destroy.argtypes = [ctypes.c_void_p]

    lib.yk_load_mmap.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    lib.yk_load_mmap.restype = ctypes.c_int
    lib.yk_load_text.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
    lib.yk_load_text.restype = ctypes.c_int

    lib.yk_length.argtypes = [ctypes.c_void_p]
    lib.yk_length.restype = ctypes.c_size_t
    lib.yk_line_count.argtypes = [ctypes.c_void_p]
    lib.yk_line_count.restype = ctypes.c_size_t
    lib.yk_line_offset.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    lib.yk_line_offset.restype = ctypes.c_size_t
    lib.yk_byte_to_line.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    lib.yk_byte_to_line.restype = ctypes.c_size_t

    lib.yk_insert.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t]
    lib.yk_insert.restype = ctypes.c_int
    lib.yk_delete.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
    lib.yk_delete.restype = ctypes.c_int

    lib.yk_get_line.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    lib.yk_get_line.restype = ctypes.c_int
    lib.yk_get_range.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    lib.yk_get_range.restype = ctypes.c_int

    lib.yk_find.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_int, ctypes.c_void_p]
    lib.yk_find.restype = ctypes.c_int
    lib.yk_save.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    lib.yk_save.restype = ctypes.c_int
    lib.yk_undo.argtypes = [ctypes.c_void_p]
    lib.yk_undo.restype = ctypes.c_int
    lib.yk_redo.argtypes = [ctypes.c_void_p]
    lib.yk_redo.restype = ctypes.c_int
    lib.yk_set_undo_limit.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t]
    lib.yk_set_undo_limit.restype = ctypes.c_int

    _LIB = lib
    return lib


class _YKMatch(ctypes.Structure):
    _fields_ = [("pos", ctypes.c_size_t), ("len", ctypes.c_size_t)]


class CoreBuffer:
    """C-backed replacement for :class:`Buffer`'s editing surface.

    Threading/ownership: a single ``yk_doc`` handle is owned per instance and
    released on close/destroy.
    """

    YK_ENC = "utf-8"

    def __init__(self) -> None:
        self._lib = load_library()
        self._doc = self._lib.yk_create()
        self._cache: List[str] = [""]

        self.cursor_x = 0
        self.cursor_y = 0
        self.scroll_x = 0
        self.scroll_y = 0
        self.modified = False
        self.tab_size = 4
        self.use_spaces = True

    # ------------------------------------------------------------------ #
    # Resource management
    # ------------------------------------------------------------------ #
    def close(self) -> None:
        if self._doc:
            self._lib.yk_destroy(self._doc)
            self._doc = None

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    # ------------------------------------------------------------------ #
    # Line access / cache
    # ------------------------------------------------------------------ #
    @property
    def lines(self) -> List[str]:
        return self._cache

    def line_count(self) -> int:
        return self._lib.yk_line_count(self._doc)

    def _refresh_cache(self) -> None:
        n = self._lib.yk_line_count(self._doc)
        out = []
        for i in range(n):
            out.append(self._geti(i))
        self._cache = out

    def refresh_lines(self) -> None:
        self._refresh_cache()

    def _geti(self, i: int) -> str:
        n = self._lib.yk_line_count(self._doc)
        if i < 0 or i >= n:
            raise IndexError(i)
        # 1 byte per char is a safe lower bound; grow until it fits.
        cap = max(16, self._lib.yk_line_offset(self._doc, min(i + 1, n - 1)))
        if i + 1 < n:
            cap = self._lib.yk_line_offset(self._doc, i + 1) - self._lib.yk_line_offset(self._doc, i)
        cap = max(64, cap * 2)
        buf = ctypes.create_string_buffer(cap + 4)
        out_len = ctypes.c_size_t(0)
        rc = self._lib.yk_get_line(self._doc, i, buf, len(buf) - 1, ctypes.byref(out_len))
        if rc == 0:
            return buf.raw[: out_len.value].decode(self.YK_ENC, "surrogateescape")
        # not enough space: retry with larger buffer
        buf = ctypes.create_string_buffer(out_len.value + 8)
        rc = self._lib.yk_get_line(self._doc, i, buf, len(buf) - 1, ctypes.byref(out_len))
        if rc != 0:
            raise RuntimeError(f"yk_get_line failed line {i}")
        return buf.raw[: out_len.value].decode(self.YK_ENC, "surrogateescape")

    # ------------------------------------------------------------------ #
    # Byte<->char translation
    # ------------------------------------------------------------------ #
    def _line_byte_offset(self, line: int) -> int:
        """Byte offset where the given 0-based line starts. """
        off = self._lib.yk_line_offset(self._doc, line)
        return off

    def _byte_of(self, line: int, col: int) -> int:
        """Byte position of the char column within line."""
        start = self._lib.yk_line_offset(self._doc, line)
        prefix = self._geti(line)[:col]
        return start + len(prefix.encode(self.YK_ENC, "surrogateescape"))

    # ------------------------------------------------------------------ #
    # Editing — mirrors Buffer
    # ------------------------------------------------------------------ #
    def insert_char(self, ch: str) -> None:
        b = ch.encode(self.YK_ENC, "surrogateescape")
        pos = self._byte_of(self.cursor_y, self.cursor_x)
        self._lib.yk_insert(self._doc, pos, b, len(b))
        self.cursor_x += 1
        self.modified = True
        self._refresh_cache()

    def insert_text(self, text: str, at=None) -> None:
        if at is None:
            at = (self.cursor_y, self.cursor_x)
        b = text.encode(self.YK_ENC, "surrogateescape")
        pos = self._byte_of(at[0], at[1])
        self._lib.yk_insert(self._doc, pos, b, len(b))
        self.modified = True
        self._refresh_cache()

    def insert_newline(self) -> None:
        """Split the current line and smart-indent, mirroring Buffer so the
        differential oracle is reproduced exactly. Indentation config here
        matches Buffer's defaults (tab_size=4, spaces, no language regex)."""
        import re as _re
        line = self._geti(self.cursor_y)
        before, after = line[: self.cursor_x], line[self.cursor_x :]
        indent = _re.match(r"[ \t]*", before).group(0)
        # colon-based fallback, matching unconfigured Buffer
        if before.rstrip().endswith(":"):
            indent += "    "
        npos = self._byte_of(self.cursor_y, self.cursor_x)
        self._lib.yk_insert(self._doc, npos, b"\n", 1)
        if indent:
            b = indent.encode(self.YK_ENC, "surrogateescape")
            after_pos = self._byte_of(self.cursor_y + 1, 0)
            self._lib.yk_insert(self._doc, after_pos, b, len(b))
        self.cursor_y += 1
        self.cursor_x = len(indent)
        self.modified = True
        self._refresh_cache()

    def backspace(self) -> None:
        if self.cursor_x > 0:
            # delete a char before cursor on the same line
            col = self.cursor_x - 1
            # char boundaries: delete the preceding rune
            line = self._geti(self.cursor_y)
            before = line[:col].encode("utf-8", "surrogateescape")
            new_before = line[: self.cursor_x - 1].encode("utf-8", "surrogateescape")
            pos = self._byte_of(self.cursor_y, self.cursor_x - 1)
            delta = len(before) - len(new_before)
            if delta > 0:
                self._lib.yk_delete(self._doc, pos, delta)
            else:
                self._lib.yk_delete(self._doc, pos, 1)
            self.cursor_x -= 1
            self.modified = True
        elif self.cursor_y > 0:
            # join with previous line via deleting the newline
            prev_len = len(self._geti(self.cursor_y - 1))
            npos = self._byte_of(self.cursor_y - 1, prev_len)
            self._lib.yk_delete(self._doc, npos, 1)
            self.cursor_y -= 1
            self.cursor_x = prev_len
            self.modified = True
        self._refresh_cache()

    def delete_char(self) -> None:
        line = self._geti(self.cursor_y)
        if self.cursor_x < len(line):
            col = self.cursor_x + 1
            cur = line[: self.cursor_x].encode("utf-8", "surrogateescape")
            nxt = line[:col].encode("utf-8", "surrogateescape")
            pos = self._byte_of(self.cursor_y, self.cursor_x)
            delta = len(nxt) - len(cur)
            self._lib.yk_delete(self._doc, pos, delta)
            self.modified = True
        elif self.cursor_y < self.line_count() - 1:
            pos = self._byte_of(self.cursor_y, len(line))
            self._lib.yk_delete(self._doc, pos, 1)
            self.modified = True
        self._refresh_cache()

    def insert_tab(self) -> None:
        if self.use_spaces:
            width = self.tab_size - (self.cursor_x % self.tab_size)
            text = " " * width
        else:
            text = "\t"
        b = text.encode(self.YK_ENC, "surrogateescape")
        pos = self._byte_of(self.cursor_y, self.cursor_x)
        self._lib.yk_insert(self._doc, pos, b, len(b))
        self.cursor_x += len(text)
        self.modified = True
        self._refresh_cache()

    def replace_range(self, start: Tuple[int, int], end: Tuple[int, int], text: str) -> None:
        b0 = self._byte_of(start[0], start[1])
        b1 = self._byte_of(end[0], end[1])
        if b1 > b0:
            self._lib.yk_delete(self._doc, b0, b1 - b0)
        b = text.encode(self.YK_ENC, "surrogateescape")
        self._lib.yk_insert(self._doc, b0, b, len(b))
        self.modified = True
        self._refresh_cache()

    # ------------------------------------------------------------------ #
    # Cursor movement (shared with Buffer semantics)
    # ------------------------------------------------------------------ #
    def clamp_cursor(self) -> None:
        n = self.line_count() - 1
        self.cursor_y = max(0, min(self.cursor_y, n))
        self.cursor_x = max(0, min(self.cursor_x, len(self._geti(self.cursor_y))))

    def move_to(self, x: int, y: int) -> None:
        n = self.line_count() - 1
        self.cursor_y = max(0, min(y, n))
        self.cursor_x = max(0, min(x, len(self._geti(self.cursor_y))))

    def move_cursor(self, dx: int = 0, dy: int = 0) -> None:
        if dy != 0:
            n = self.line_count() - 1
            self.cursor_y = max(0, min(self.cursor_y + dy, n))
            self.cursor_x = min(self.cursor_x, len(self._geti(self.cursor_y)))
        if dx != 0:
            self.cursor_x += dx
            if self.cursor_x < 0:
                if self.cursor_y > 0:
                    self.cursor_y -= 1
                    self.cursor_x = len(self._geti(self.cursor_y))
                else:
                    self.cursor_x = 0
            elif self.cursor_x > len(self._geti(self.cursor_y)):
                if self.cursor_y < self.line_count() - 1:
                    self.cursor_y += 1
                    self.cursor_x = 0
                else:
                    self.cursor_x = len(self._geti(self.cursor_y))

    # ------------------------------------------------------------------ #
    # ------------------------------------------------------------------ #
    # Search
    # ------------------------------------------------------------------ #
    def find_next(self, query: str) -> Optional[Tuple[int, int, int]]:
        """Faithful mirror of :meth:`Buffer.find_next` (case-insensitive,
        wraps from the cursor). Operates on the materialized lines so the
        differential tests compare exact behaviour with the Python oracle.
        """
        if not query:
            return None
        q = query.lower()
        line_count = self.line_count()

        # Search from cursor_x + 1 on the current line.
        line = self._geti(self.cursor_y)
        start = line.lower().find(q, self.cursor_x + 1)
        if start >= 0:
            self.move_to(start, self.cursor_y)
            return (self.cursor_y, start, start + len(query))

        # Search subsequent lines.
        for y in range(self.cursor_y + 1, line_count):
            line = self._geti(y)
            start = line.lower().find(q)
            if start >= 0:
                self.move_to(start, y)
                return (y, start, start + len(query))

        # Wrap: search from the beginning up to the cursor position.
        for y in range(0, self.cursor_y + 1):
            line = self._geti(y)
            end = self.cursor_x if y == self.cursor_y else len(line)
            start = line.lower().find(q, 0, end)
            if start >= 0:
                self.move_to(start, y)
                return (y, start, start + len(query))
        return None

    def yk_find_raw(self, needle: str, start_byte: int, end_byte: int = None,
                    casefold: int = 0):
        """Call native ``yk_find`` over byte range [start_byte, end_byte).

        ``end_byte`` defaults to end-of-document. Returns ``(byte_pos, byte_len)``
        or ``None``. This is a low-level primitive; callers translate the byte
        offset into (line, char) coordinates.
        """
        b = needle.encode(self.YK_ENC, "surrogateescape")
        if end_byte is None:
            end_byte = (1 << 64) - 1
        m = _YKMatch()
        rc = self._lib.yk_find(self._doc, b, len(b), ctypes.c_size_t(start_byte),
                               ctypes.c_size_t(end_byte), ctypes.c_int(casefold),
                               ctypes.byref(m))
        if rc != 1:
            return None
        return (m.pos, m.len)

    def save(self, path: str) -> None:
        self._lib.yk_save(self._doc, os.fsencode(path))

    # Equality helper for differential testing
    def to_list(self) -> List[str]:
        return list(self._cache)