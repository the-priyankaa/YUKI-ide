"""Bounded LRU cache for decoded lines in the storage backends.

Repeated viewport frames read the same handful of visible lines, so caching
them cuts per-frame decode work. The cache is bounded (line and byte caps) and
exposes two distinct invalidation granularities:

* ``invalidate(idx)`` drops exactly one index. Safe only for an in-place,
  same-index edit (``__setitem__``): content at every other index is
  unaffected.
* ``invalidate_from(idx)`` drops ``idx`` and every cached index after it.
  Required for inserts/deletes, which shift the index -> line mapping for all
  later indices. Using the single-index form there would silently serve stale
  content for every line after the edit point.

This is an internal helper — it is intentionally not exported by
``storage/__init__``.
"""
from __future__ import annotations

from collections import OrderedDict
from typing import Optional


class LineCache:
    __slots__ = ("_cache", "_bytes", "_max_lines", "_max_bytes")

    def __init__(self, max_lines: int = 2048,
                 max_bytes: int = 8 * 1024 * 1024) -> None:
        self._max_lines = max(1, max_lines)
        self._max_bytes = max(0, max_bytes)
        self._cache: "OrderedDict[int, str]" = OrderedDict()
        self._bytes = 0

    def _evict(self) -> None:
        """Drop oldest entries until both caps are satisfied."""
        while (len(self._cache) > self._max_lines
               or (self._max_bytes and self._bytes > self._max_bytes)):
            _, val = self._cache.popitem(last=False)
            self._bytes -= len(val)

    def get(self, idx: int) -> Optional[str]:
        """Return the cached line at *idx*, or None on a miss.

        A hit bumps the entry's recency (LRU order)."""
        val = self._cache.get(idx)
        if val is None:
            return None
        self._cache.move_to_end(idx)
        return val

    def put(self, idx: int, value: str) -> None:
        """Insert or refresh *value* at *idx*, evicting oldest entries to stay
        within the line/byte budgets."""
        if idx in self._cache:
            self._bytes -= len(self._cache[idx])
            self._cache.move_to_end(idx)
        self._cache[idx] = value
        self._bytes += len(value)
        self._evict()

    def invalidate(self, idx: int) -> None:
        """Drop exactly one index. Only correct for an in-place, same-index
        edit where the line at *idx* changed but no other index is affected."""
        val = self._cache.pop(idx, None)
        if val is not None:
            self._bytes -= len(val)

    def invalidate_from(self, idx: int) -> None:
        """Drop *idx* and every cached index after it.

        Insert/delete shift all later indices' line->content mapping, so those
        cached entries would be stale; drop them to match ground truth."""
        if not self._cache:
            return
        keys = list(self._cache.keys())
        for k in keys:
            if k >= idx:
                val = self._cache.pop(k)
                self._bytes -= len(val)

    def clear(self) -> None:
        self._cache.clear()
        self._bytes = 0

    def __len__(self) -> int:
        return len(self._cache)

    def __contains__(self, idx: int) -> bool:
        return idx in self._cache