"""Shared fake curses objects for headless TUI tests.

Provides a minimal window/screen surface compatible with the editor's overlay
drawing code (derwin/box/erase/addstr/getmaxyx/etc.). Calls are recorded on the
root screen so existing tests that inspect ``scr.calls`` keep working even when
drawing happens on a derived window.
"""

from __future__ import annotations

import curses


class FakeWin:
    def __init__(self, h=24, w=80, y=0, x=0, calls=None, parent=None):
        self.h = h
        self.w = w
        self.y = y
        self.x = x
        self.calls = calls if calls is not None else []
        self.parent = parent
        self.text = {}

    def getmaxyx(self):
        return (self.h, self.w)

    def _record(self, *args):
        self.calls.append(args)

    def addstr(self, *args):
        # (row, col, text[, attr]) or (text[, attr])
        if len(args) == 1:
            row, col, text, attr = 0, 0, args[0], 0
        elif len(args) == 2:
            # could be (row,col) impossible for addstr text; treat as (text, attr)
            if isinstance(args[0], str):
                row, col, text, attr = 0, 0, args[0], args[1]
            else:
                row, col, text, attr = args[0], args[1], "", 0
        elif len(args) == 3:
            row, col, text, attr = args[0], args[1], args[2], 0
        else:
            row, col, text, attr = args[0], args[1], args[2], args[3]
        self._record(row, col, text, attr)
        self.text[(row, col)] = (text, attr)
        return None

    def addnstr(self, *args):
        # addnstr(row, col, text, n[, attr]) or variants
        if len(args) >= 4:
            row, col, text, n = args[0], args[1], args[2], args[3]
            attr = args[4] if len(args) > 4 else 0
            return self.addstr(row, col, str(text)[: max(0, n)], attr)
        return self.addstr(*args)

    def addch(self, *args):
        # (row, col, ch[, attr]) - record as a 1-char draw
        if len(args) == 4:
            row, col, ch, attr = args
        elif len(args) == 3:
            row, col, ch = args
            attr = 0
        else:
            return None
        char = chr(ch) if isinstance(ch, int) else str(ch)
        self._record(row, col, char, attr)
        return None

    def erase(self):
        self.text.clear()

    def clear(self):
        self.text.clear()

    def box(self):
        # Draw a simple border so tests that assert on box characters see them.
        if self.h < 2 or self.w < 2:
            return None
        top = "┌" + ("─" * (self.w - 2)) + "┐"
        mid = "│" + (" " * (self.w - 2)) + "│"
        bot = "└" + ("─" * (self.w - 2)) + "┘"
        self.addstr(0, 0, top, 0)
        for r in range(1, self.h - 1):
            self.addstr(r, 0, mid, 0)
        self.addstr(self.h - 1, 0, bot, 0)
        return None

    def border(self, *args, **kwargs):
        return None

    def hline(self, *args, **kwargs):
        return None

    def vline(self, *args, **kwargs):
        return None

    def move(self, *args, **kwargs):
        return None

    def bkgd(self, *args, **kwargs):
        return None

    def bkgdset(self, *args, **kwargs):
        return None

    def attron(self, *args, **kwargs):
        return None

    def attroff(self, *args, **kwargs):
        return None

    def noutrefresh(self, *args, **kwargs):
        return None

    def refresh(self, *args, **kwargs):
        return None

    def keypad(self, *args, **kwargs):
        return None

    def derwin(self, h, w, y, x):
        return FakeWin(h, w, y, x, calls=self.calls, parent=self)

    def subwin(self, h, w, y, x):
        return FakeWin(h, w, y, x, calls=self.calls, parent=self)


class FakeScr(FakeWin):
    def __init__(self, h=24, w=80):
        super().__init__(h=h, w=w, y=0, x=0, calls=[])
        self.windows = []

    def derwin(self, h, w, y, x):
        win = FakeWin(h, w, y, x, calls=self.calls, parent=self)
        self.windows.append(win)
        return win

    def subwin(self, h, w, y, x):
        return self.derwin(h, w, y, x)


# Some environments / minimal curses builds may miss ACS_* constants.
# Production drawing code uses them; provide safe fallbacks for tests.
if not hasattr(curses, 'ACS_HLINE'):
    curses.ACS_HLINE = ord('-')
if not hasattr(curses, 'ACS_VLINE'):
    curses.ACS_VLINE = ord('|')

if not hasattr(curses, 'ACS_LTEE'):
    curses.ACS_LTEE = ord('+')
if not hasattr(curses, 'ACS_RTEE'):
    curses.ACS_RTEE = ord('+')
if not hasattr(curses, 'ACS_ULCORNER'):
    curses.ACS_ULCORNER = ord('+')
if not hasattr(curses, 'ACS_URCORNER'):
    curses.ACS_URCORNER = ord('+')
if not hasattr(curses, 'ACS_LLCORNER'):
    curses.ACS_LLCORNER = ord('+')
if not hasattr(curses, 'ACS_LRCORNER'):
    curses.ACS_LRCORNER = ord('+')
