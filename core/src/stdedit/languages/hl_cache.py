"""Bounded LRU cache for syntax-highlight token spans.

``_draw_line`` (tui.py) re-tokenizes every visible line on every repaint, even
when the line content has not changed (cursor blink, scroll, selection, and
find-match redraws all repaint the same text). ``schema.tokenize`` is a pure,
stateless function of the line content and language, so its output is safe to
memoize.

The cache is keyed by line *content* ``(line, language)`` rather than by line
index. Because tokenization depends only on the text, an entry stays valid until
that exact string changes; edited lines build new strings and naturally miss, so
no index-shift invalidation bookkeeping is required (unlike the storage layer's
position-keyed ``LineCache``). The LRU entry/byte caps bound memory regardless.

Byte accounting follows the established ``sys.getsizeof`` convention (see
``undo.py``): each entry's cached payload is a list of ``(start, end, type)``
tuples.
"""
from __future__ import annotations

import sys
from collections import OrderedDict
from typing import Callable, List

from .schema import tokenize as _tokenize, TokenSpan

_ENTRY_OVERHEAD_EST = 32

_ZERO_SPANS: List[TokenSpan] = []


class HighlightCache:
    __slots__ = ("_cache", "_bytes", "_max_lines", "_max_bytes", "_tokenize")

    def __init__(self, max_lines: int = 2048,
                 max_bytes: int = 2 * 1024 * 1024,
                 tokenizer: Callable[..., List[TokenSpan]] = _tokenize) -> None:
        self._max_lines = max(1, max_lines)
        self._max_bytes = max(0, max_bytes)
        self._cache: "OrderedDict[tuple, List[TokenSpan]]" = OrderedDict()
        self._bytes = 0
        self._tokenize = tokenizer

    @staticmethod
    def _size(spans: List[TokenSpan]) -> int:
        """Estimated in-memory size of a cached token-span list."""
        if not spans:
            return _ENTRY_OVERHEAD_EST
        total = sys.getsizeof(spans)
        for s in spans:
            total += sys.getsizeof(s)
        return total + _ENTRY_OVERHEAD_EST

    def _evict(self) -> None:
        """Drop oldest entries until both caps are satisfied."""
        while (len(self._cache) > self._max_lines
               or (self._max_bytes and self._bytes > self._max_bytes)):
            _, spans = self._cache.popitem(last=False)
            self._bytes -= self._size(spans)

    def tokenize(self, line: str, language: str) -> List[TokenSpan]:
        """Return token spans for *line* in *language*, reusing a cached result
        when the exact same content was already tokenized for that language."""
        key = (line, language)
        spans = self._cache.get(key)
        if spans is not None:
            self._cache.move_to_end(key)
            return spans
        spans = self._tokenize(line, language)
        if not spans:
            spans = _ZERO_SPANS
        self._cache[key] = spans
        self._bytes += self._size(spans)
        self._evict()
        return spans

    def clear(self) -> None:
        self._cache.clear()
        self._bytes = 0

    def __len__(self) -> int:
        return len(self._cache)

    def __contains__(self, key) -> bool:
        return key in self._cache


# Module-level singleton so tui.py can use `hl_cache.tokenize(...)` without
# threading an instance through the draw stack.
_default = HighlightCache()


def tokenize(line: str, language: str) -> List[TokenSpan]:
    return _default.tokenize(line, language)


def clear() -> None:
    _default.clear()