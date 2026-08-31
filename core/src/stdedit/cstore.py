"""CoreLines — a C-backed line store implementing the same duck-typed list
interface as CompactLines/MappedLines, so it can serve as ``Buffer._lines``
for large-file C mode.

It maintains the exact invariant ``document bytes == '\\n'.join(lines)``,
matching ``str.split('\\n')`` semantics (a trailing newline yields a final
empty line). Every mutator is derived from that invariant. Native accessors
translate between line indices and byte offsets in O(log n) via the piece
tree's cached per-node newline/byte counts.
"""

from __future__ import annotations

import ctypes
from collections import OrderedDict
import os

from .binding import load_library, _find_libyuki, _YKMatch


def create_core_lines(raw: bytes, encoding: str = "utf-8") -> "CoreLines":
    """Create a fresh C-backed line store loaded from raw document bytes.

    The bytes must use ``\\n`` line separators (callers normalize ``\\r\\n``
    first). The returned store's lines equal ``raw.split('\\n')`` for a
    non-empty document, or ``['']`` for empty bytes — matching ``Buffer``.
    """
    lib = load_library()
    doc = lib.yk_create()
    if raw:
        lib.yk_load_text(doc, raw, len(raw))
    return CoreLines(lib, doc, encoding)


def open_core_lines(path: str, encoding: str = "utf-8",
                    crlf: bool = False) -> "CoreLines":
    """Create a C-backed line store mmap'ing *path* read-only (zero-copy).

    The original file bytes are borrowed (OS-managed residency): only the
    pages the user actually reads or edits become resident in RAM; untouched
    pages stay disk-backed in the page cache and can be reclaimed. This is the
    large-file load path — it never ``f.read()``/copies the whole file into an
    application-owned allocation.

    *crlf* indicates the file uses ``\\r\\n`` separators: for mmap we do NOT
    normalize the whole file (that would be a full copy); instead a trailing
    ``\\r`` is stripped per-line at decode time, matching ``MappedLines`` and
    preserving the ``bytes == '\\n'.join(lines)`` invariant for the logical
    lines. Saves for CRLF files write ``\\r\\n`` back via ``_write_encoded``.
    """
    lib = load_library()
    doc = lib.yk_create()
    if lib.yk_load_mmap(doc, os.fsencode(path)) != 0:
        lib.yk_destroy(doc)
        raise OSError(f"yk_load_mmap failed for {path}")
    return CoreLines(lib, doc, encoding, crlf=crlf, mmap=True)


class CoreLines:
    __slots__ = ("_lib", "_doc", "_enc", "_crlf", "_mmap",
                 "_cache", "_cache_bytes")

    # Bounded decoded-line cache (LRU). Repeated viewport frames re-read the
    # same visible lines (see tui draw loop); caching them across frames cuts
    # per-frame C round-trips while the cap keeps RSS bounded — the cache never
    # materializes the whole document.
    _cache_max_lines = 2048
    _cache_max_bytes = 8 * 1024 * 1024  # 8 MiB of decoded str payload

    def __init__(self, lib, doc, encoding: str = "utf-8", crlf: bool = False,
                 mmap: bool = False) -> None:
        self._lib = lib
        self._doc = doc
        self._enc = encoding
        # True when the backing store is a CRLF mmap: strip a trailing '\r'
        # per decoded line (mirrors MappedLines) instead of normalizing whole-file.
        self._crlf = crlf
        # True when the doc's original bytes are borrowed from an mmap region.
        # Important for save-to-self (writing the file truncates the mapping).
        self._mmap = mmap
        self._cache = OrderedDict()
        self._cache_bytes = 0

    # -- bounded LRU cache --------------------------------------------------
    def _cache_get(self, i: int) -> str | None:
        val = self._cache.get(i)
        if val is None:
            return None
        self._cache.move_to_end(i)
        return val

    def _cache_put(self, i: int, val: str) -> None:
        if i in self._cache:
            self._cache_bytes -= len(self._cache[i])
            self._cache.move_to_end(i)
        self._cache[i] = val
        self._cache_bytes += len(val)
        while (len(self._cache) > self._cache_max_lines
               or self._cache_bytes > self._cache_max_bytes):
            _, evicted = self._cache.popitem(last=False)
            self._cache_bytes -= len(evicted)

    def _cache_clear(self) -> None:
        self._cache.clear()
        self._cache_bytes = 0

    def cache_size(self) -> int:
        return len(self._cache)

    def close(self) -> None:
        if self._doc:
            self._lib.yk_destroy(self._doc)
            self._doc = None

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    @property
    def doc(self):
        return self._doc

    # ------------------------------------------------------------------ #
    # metadata
    # ------------------------------------------------------------------ #
    def __len__(self) -> int:
        return self._lib.yk_line_count(self._doc)

    def _off(self, i: int) -> int:
        return self._lib.yk_line_offset(self._doc, i)

    def _total(self) -> int:
        return self._lib.yk_length(self._doc)

    def _byte_to_line(self, pos: int) -> int:
        return self._lib.yk_byte_to_line(self._doc, pos)

    # ------------------------------------------------------------------ #
    # undo / redo (native delta stack)
    # ------------------------------------------------------------------ #
    def undo(self) -> bool:
        """Reverse one native edit. Returns True if an edit was undone."""
        if not self._doc:
            return False
        ok = bool(self._lib.yk_undo(self._doc))
        if ok:
            self._cache_clear()
        return ok

    def redo(self) -> bool:
        """Reapply one native edit. Returns True if an edit was redone."""
        if not self._doc:
            return False
        ok = bool(self._lib.yk_redo(self._doc))
        if ok:
            self._cache_clear()
        return ok

    def find_raw(self, needle: str, start_byte: int, end_byte: int,
                 casefold: int = 1):
        """First occurrence of *needle* bytes in [start_byte, end_byte).

        Returns ``(byte_pos, byte_len)`` or ``None``. Streams via the native
        core, so it does not materialize the document.
        """
        b = needle.encode(self._enc, "surrogateescape")
        if not b:
            return None
        m = _YKMatch()
        rc = self._lib.yk_find(self._doc, b, len(b), ctypes.c_size_t(start_byte),
                               ctypes.c_size_t(end_byte), ctypes.c_int(casefold),
                               ctypes.byref(m))
        if rc != 1:
            return None
        return (m.pos, m.len)

    def find_all(self, needle: str, casefold: int = 1,
                 max_matches: int = 0):
        """Every single-line occurrence of *needle*, as ``(line, start, end)``.

        Mirrors the Python ``_find_all_matches`` oracle: case-insensitive (!)
        default, overlapping (each advance is ``pos + 1``), and no match ever
        spans a line boundary (a match overlapping a ``\\n`` is skipped and the
        scan resumes just past it). Returns the list in document order, or an
        empty list when there are none.

        ``max_matches`` bounds the result to avoid materialising an unbounded
        hit list; ``0`` (default) means unlimited.
        """
        total = self._total()
        if not needle or total == 0:
            return []
        b = needle.encode(self._enc, "surrogateescape")
        if not b:
            return []
        results = []
        start = 0
        while start < total:
            if max_matches and len(results) >= max_matches:
                break
            hit = self.find_raw(needle, start, total, casefold)
            if hit is None:
                break
            pos, blen = hit
            if b == b"\n":  # never produced by single-line search; guard
                break
            byte_y = self._byte_to_line(pos)
            # Skip a match that spans a line break: the single-line Python
            # oracle never yields these. Resume just past this byte so later
            # (non-spanning) matches are still found.
            if self._byte_to_line(pos + blen - 1) != byte_y:
                start = pos + 1
                continue
            line_start = self._off(byte_y)
            within = pos - line_start
            line_str = self._geti(byte_y)
            prefix = line_str.encode(self._enc, "surrogateescape")[:within]
            col = len(prefix.decode(self._enc, "surrogateescape"))
            results.append((byte_y, col, col + len(needle)))
            start = pos + 1  # overlapping, matches the per-line Python oracle
        return results

    # ------------------------------------------------------------------ #
    # read
    # ------------------------------------------------------------------ #
    def __getitem__(self, idx):
        n = self._lib.yk_line_count(self._doc)
        if isinstance(idx, slice):
            return [self[i] for i in range(*idx.indices(n))]
        if idx < 0:
            idx += n
        if idx < 0 or idx >= n:
            raise IndexError(idx)
        return self._geti(idx)

    def _geti(self, i: int) -> str:
        cached = self._cache_get(i)
        if cached is not None:
            return cached
        start, end = self._content_span(i)
        want = end - start
        buf = ctypes.create_string_buffer(want + 8)
        out_len = ctypes.c_size_t(0)
        rc = self._lib.yk_get_line(self._doc, i, buf, len(buf) - 1, ctypes.byref(out_len))
        if rc != 0:
            buf = ctypes.create_string_buffer(want + 8)
            rc = self._lib.yk_get_line(self._doc, i, buf, len(buf) - 1, ctypes.byref(out_len))
            if rc != 0:
                raise RuntimeError(f"yk_get_line failed line {i}")
        line = buf.raw[: out_len.value].decode(self._enc, "surrogateescape")
        if self._crlf and line.endswith("\r"):
            line = line[:-1]
        self._cache_put(i, line)
        return line

    def _content_span(self, i: int) -> tuple[int, int]:
        """[start,end) of line i's content, excluding the trailing separator."""
        n = self._lib.yk_line_count(self._doc)
        total = self._total()
        if i < 0:
            i += n
        start = self._off(i)
        if i < n - 1:
            end = self._off(i + 1) - 1
            if end < start:
                end = start
        else:
            end = total
        return start, end

    def __iter__(self):
        n = self._lib.yk_line_count(self._doc)
        for i in range(n):
            yield self._geti(i)

    # ------------------------------------------------------------------ #
    # write — maintain bytes == '\n'.join(lines)
    # ------------------------------------------------------------------ #
    def __setitem__(self, idx: int, value: str) -> None:
        n = self._lib.yk_line_count(self._doc)
        if idx < 0:
            idx += n
        start, _ = self._content_span(idx)
        # delete the old content (keep the separator that follows)
        if idx < n - 1:
            end = self._off(idx + 1) - 1
        else:
            end = self._total()
        if end > start:
            self._lib.yk_delete(self._doc, start, end - start)
        b = value.encode(self._enc, "surrogateescape")
        if b:
            self._lib.yk_insert(self._doc, start, b, len(b))
        self._cache_clear()

    def insert(self, idx: int, value: str) -> None:
        """Insert 'value' as a new line at position 'idx' (0 <= idx <= n)."""
        n = self._lib.yk_line_count(self._doc)
        if idx < 0:
            idx += n
        idx = max(0, min(idx, n))
        b = value.encode(self._enc, "surrogateescape")
        if idx == n:
            # append a new final line: a separator '\n' precedes value (there is
            # always a preceding line, even the empty baseline)
            encoded = b"\n" + b
            at = self._total()
            self._lib.yk_insert(self._doc, at, encoded, len(encoded))
        else:
            # inserting before line idx: separator after value
            at = self._off(idx)
            encoded = b + b"\n"
            self._lib.yk_insert(self._doc, at, encoded, len(encoded))
        self._cache_clear()

    def __delitem__(self, idx) -> None:
        n = self._lib.yk_line_count(self._doc)
        if isinstance(idx, slice):
            indices = list(range(*idx.indices(n)))
            if not indices:
                return
            lo, hi = min(indices), max(indices)
            if indices != list(range(lo, hi + 1)):
                raise ValueError("non-contiguous deletion not supported")
            total = self._total()
            if hi == n - 1:
                start = self._off(lo) - (1 if lo > 0 else 0)
                if start < 0:
                    start = 0
                if total > start:
                    self._lib.yk_delete(self._doc, start, total - start)
            else:
                a = self._off(lo)
                b = self._off(hi + 1)
                if b > a:
                    self._lib.yk_delete(self._doc, a, b - a)
            self._cache_clear()
            return
        if idx < 0:
            idx += n
        total = self._total()
        if idx == n - 1:
            start = self._off(idx) - (1 if idx > 0 else 0)
            if start < 0:
                start = 0
            if total > start:
                self._lib.yk_delete(self._doc, start, total - start)
        else:
            a = self._off(idx)
            b = self._off(idx + 1)
            if b > a:
                self._lib.yk_delete(self._doc, a, b - a)
        self._cache_clear()

    # ------------------------------------------------------------------ #
    # compatibility
    # ------------------------------------------------------------------ #
    def __eq__(self, other) -> bool:
        if isinstance(other, (list, tuple)):
            return list(self) == list(other)
        return NotImplemented

    def __repr__(self) -> str:
        return f"<CoreLines {len(self)} lines @ native>"