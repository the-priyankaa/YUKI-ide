"""Focused tests for the embedded PTY terminal and ANSI screen."""

from __future__ import annotations

import os
import sys
import threading
import time
import unittest
from unittest import mock

from stdedit import terminal


def _text(screen):
    return ["".join(t for t, _ in line) for line in screen.snapshot()]


class ScreenTests(unittest.TestCase):
    def test_plain_text_and_newlines(self):
        s = terminal.Screen()
        s.feed("hello\nworld")
        self.assertEqual(_text(s), ["hello", "world"])

    def test_sgr_colors_and_reset(self):
        s = terminal.Screen()
        s.feed("\x1b[31;1mred\x1b[0m plain")
        runs = s.snapshot()[0]
        self.assertEqual(runs[0][0], "red")
        self.assertEqual(runs[0][1], (31, None, True))
        self.assertEqual(runs[1][1], (None, None, False))

    def test_cr_backspace_and_erase_line(self):
        s = terminal.Screen()
        s.feed("abcdef\rXY")
        s.feed("\b\bZ")
        self.assertEqual(_text(s), ["ZYcdef"])
        s.feed("\r\x1b[Kok")
        self.assertEqual(_text(s), ["ok"])

    def test_erase_screen_and_osc_ignored(self):
        s = terminal.Screen()
        s.feed("a\nb\x1b[2J\x1b]0;title\x07z")
        self.assertEqual(_text(s), ["z"])

    def test_scrollback_is_bounded(self):
        s = terminal.Screen(limit=3)
        s.feed("a\nb\nc\nd")
        self.assertEqual(_text(s), ["b", "c", "d"])


class DetectShellTests(unittest.TestCase):
    def test_preferred_then_fallback(self):
        which = lambda n: "/usr/bin/" + n if n in ("zsh", "sh") else None
        self.assertEqual(terminal.detect_shell(preferred="fish", which=which),
                         ["zsh"])
        self.assertEqual(terminal.detect_shell(which=lambda n: None),
                         ["/bin/sh"] if os.name != "nt" else ["cmd.exe"])


class _FakeSession:
    def __init__(self, *args, **kwargs):
        self.writes = []
        self.resized = []
        self.closed = False
        self.screen = terminal.Screen()
        self.lock = threading.Lock()

    def write(self, data):
        self.writes.append(data)
        return True

    def resize(self, rows, cols):
        self.resized.append((rows, cols))

    def close(self):
        self.closed = True

    def alive(self):
        return not self.closed


class TerminalUITests(unittest.TestCase):
    def test_tabs_history_split_and_close(self):
        with mock.patch.object(terminal, "PtySession", _FakeSession):
            ui = terminal.TerminalUI("/work")
            ui.show()
            self.assertTrue(ui.visible)
            self.assertEqual(len(ui.tabs), 1)

            ui.handle_key("a", 24, 80)
            self.assertEqual(ui.tabs[0].entry, "a")
            self.assertEqual(ui.tabs[0].session.writes, ["a"])

            ui.handle_key(8, 24, 80)  # clear the leading "a"
            for ch in "echo hi":
                ui.handle_key(ch, 24, 80)
            ui.handle_key("\n", 24, 80)
            self.assertEqual(ui.tabs[0].history, ["echo hi"])
            ui.handle_key(terminal.K_UP, 24, 80)
            self.assertEqual(ui.tabs[0].entry, "echo hi")
            self.assertIn("\x15echo hi", ui.tabs[0].session.writes)

            ui.new_tab()
            self.assertEqual(len(ui.tabs), 2)
            ui.toggle_split()
            self.assertTrue(ui.split)
            ui.active = 0
            ui.focus_pane = 1
            self.assertIs(ui.focus_session(), ui.tabs[1].session)

            ui.next_tab()
            ui.resize(3)
            self.assertEqual(ui.height, 15)

            ui.close()
            self.assertFalse(ui.visible)
            self.assertEqual(ui.tabs, [])


@unittest.skipUnless(os.name == "posix" and terminal.pty is not None,
                     "POSIX PTY required")
class PtySessionTests(unittest.TestCase):
    def test_output_and_no_orphan(self):
        sess = terminal.PtySession([sys.executable, "-c", "print('hello')"],
                                   os.getcwd())
        try:
            deadline = time.time() + 5
            while "hello" not in sess.output() and time.time() < deadline:
                time.sleep(0.02)
            self.assertIn("hello", sess.output())
        finally:
            sess.close()
        self.assertFalse(sess.alive())
        self.assertFalse(sess._thread.is_alive())


if __name__ == "__main__":
    unittest.main()
