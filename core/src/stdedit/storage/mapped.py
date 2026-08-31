"""Low-RSS, read-mostly line store backed by the source file.

Large files start here. The file is memory-mapped read-only and line offsets
are stored compactly. The first mutation transparently materializes the file
into CompactLines, so ordinary editing semantics stay unchanged.
"""
from __future__ import annotations

from array import array
import mmap
import os
from typing import Callable, Iterator

from .linecache import LineCache


class MappedLines:
    __slots__ = ("_path", "_encoding", "_mm", "_starts", "_materialize", "_cache")

    def __init__(self, path: str, encoding: str, materialize: Callable[[], object]) -> None:
        self._path = path
        self._encoding = encoding
        self._materialize = materialize
        self._cache = LineCache()
        self._mm = None
        fd = os.open(path, os.O_RDONLY)
        try:
            size = os.fstat(fd).st_size
            self._mm = mmap.mmap(fd, size, access=mmap.ACCESS_READ) if size else None
        finally:
            os.close(fd)
        # Build the newline index directly off the mapping. The old path did a
        # separate open()+read() over the whole file; scanning the mapped bytes
        # avoids a second full-file read of the same content.
        self._starts = self._build_index(self._mm)
        # After indexing, drop the just-scanned pages back out of RSS. They
        # stay in the page cache and are reclaimed on next access, so this only
        # avoids holding the whole file resident up-front. Guarded because
        # madvise() is unavailable on Windows and some filesystems reject it.
        if self._mm is not None and hasattr(mmap.mmap, "madvise"):
            try:
                self._mm.madvise(mmap.MADV_DONTNEED)
            except (OSError, ValueError):
                pass

    @staticmethod
    def _build_index(view) -> "array":
        """Scan *view* (a bytes-like buffer or mmap) for line starts.

        Produces the same offsets regardless of whether the caller feeds the
        mapped buffer or an equivalent in-memory byte string, so the result is
        identical to the historical read()-based scan.
        """
        size = len(view)
        IndexType = "I" if size <= 0xFFFFFFFF else "Q"
        starts = array(IndexType, [0])
        if size == 0:
            return starts
        off = 0
        while True:
            nl = view.find(b"\n", off)
            if nl < 0:
                break
            starts.append(nl + 1)
            off = nl + 1
        # A trailing newline already creates the final empty line by the
        # appended file-end offset. A non-newline file does not need another.
        return starts

    def __len__(self) -> int:
        return len(self._starts)

    def _bounds(self, idx: int):
        if idx < 0:
            idx += len(self)
        if idx < 0 or idx >= len(self):
            raise IndexError(idx)
        start = self._starts[idx]
        end = self._starts[idx + 1] - 1 if idx + 1 < len(self) else len(self._mm) if self._mm is not None else 0
        if end > start and self._mm[end - 1:end] == b"\r":
            end -= 1
        return start, end

    def __getitem__(self, idx):
        if isinstance(idx, slice):
            return [self[i] for i in range(*idx.indices(len(self)))]
        # Normalise so cache keys are stable regardless of caller sign.
        if idx < 0:
            idx += len(self)
        cached = self._cache.get(idx)
        if cached is not None:
            return cached
        start, end = self._bounds(idx)
        if self._mm is None:
            return ""
        value = self._mm[start:end].decode(self._encoding)
        self._cache.put(idx, value)
        return value

    def _editable(self):
        return self._materialize()

    def __setitem__(self, idx, value):
        store = self._editable()
        store[idx] = value

    def insert(self, idx, value):
        store = self._editable()
        store.insert(idx, value)

    def __delitem__(self, idx):
        store = self._editable()
        del store[idx]

    def __iter__(self) -> Iterator[str]:
        for i in range(len(self)):
            yield self[i]

    def __eq__(self, other):
        if isinstance(other, (list, tuple)):
            return list(self) == list(other)
        return NotImplemented

    def close(self) -> None:
        if self._mm is not None:
            self._mm.close()
            self._mm = None
        self._cache.clear()
