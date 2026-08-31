"""safe_render — sanitize text before handing it to curses.addstr.

curses ``addstr`` raises for embedded NUL bytes (``ValueError: embedded
null character``) and ``UnicodeEncodeError`` for lone surrogates, which can
leak into display code from latin-1-decoded binary files, ``surrogateescape``
filesystem names, or git subprocess output.  Centralising this here lets every
front-end module (tui, dashboard, newfile, extview, git_panel, diff_viewer)
share one implementation without importing the curses front end.

Also provides display-width helpers for wide-character (CJK/fullwidth)
support using ``unicodedata.east_asian_width``.  Known limitation: emoji
sequences and grapheme clusters are NOT handled (each code point counted
separately); this is a documented tradeoff to stay zero-dependency.
"""
from __future__ import annotations

import re
import unicodedata

# Every code point that safe_render transforms. This class exactly matches the
# set the sanitizer changes: C0 control bytes below 32 other than tab (9), and
# lone surrogates (0xD800-0xDFFF). A line with none of these can skip the
# per-character pass entirely, so the overwhelmingly common clean-line case
# returns unchanged.
_NEEDS_ESCAPE = re.compile(r"[\x00-\x08\x0a-\x1f\ud800-\udfff]")

# translate() table: C0 -> middle-dot placeholder, each surrogate -> its
# backslash-escape string. Surrogate keys map to different per-codepoint
# strings, so a full range is materialised once at import.
_ESCAPE_TABLE = {o: "\u00b7" for o in list(range(0, 9)) + list(range(10, 32))}
_ESCAPE_TABLE.update({o: "\\u%04x" % o for o in range(0xD800, 0xE000)})


def safe_render(text: str) -> str:
    """Return a curses-safe copy of *text*.

    C0 control bytes (other than tab) are replaced with a visible middle-dot
    placeholder and lone surrogates are backslash-escaped, so no render path
    can crash the editor with a null-character or encoding error.
    """
    if not text or _NEEDS_ESCAPE.search(text) is None:
        return text
    return text.translate(_ESCAPE_TABLE)


def _char_category(ch: str) -> int:
    """Return display width category of a single character.

    Returns:
        0: Zero-width (General Category Cf: ZWJ; Mn: variation selectors)
        1: Normal width (ASCII, most Unicode)
        2: Wide (East Asian Width W/F: CJK, fullwidth)
    """
    if not ch:
        return 0
    # Zero-width joiners (Cf), variation selectors (Mn = nonspacing marks)
    cat = unicodedata.category(ch)
    if cat in ('Cf', 'Mn'):
        return 0
    ew = unicodedata.east_asian_width(ch)
    return 2 if ew in ('W', 'F') else 1


def char_width(ch: str) -> int:
    """Return display width of a single character (0, 1, or 2)."""
    return _char_category(ch)


def str_width(text: str) -> int:
    """Return total display width of a string."""
    return sum(_char_category(ch) for ch in text)


def width_to_index(text: str, target_width: int) -> int:
    """FLOOR: largest index where str_width(text[:idx]) <= target_width.

    Used for click-mapping and safe slicing (never overshoots).
    """
    w = 0
    for i, ch in enumerate(text):
        cw = _char_category(ch)
        if w + cw > target_width:
            return i
        w += cw
    return len(text)


def width_to_index_ceil(text: str, target_width: int) -> int:
    """CEILING: smallest index where str_width(text[:idx]) >= target_width.

    Used for right-scroll snapping (must include wide char at boundary).
    """
    w = 0
    for i, ch in enumerate(text):
        cw = _char_category(ch)
        if w + cw >= target_width:
            return i + 1
        w += cw
    return len(text)
