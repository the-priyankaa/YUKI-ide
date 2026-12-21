"""Focused tests for command resolution, diagnostics and run lifecycle."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from stdedit import coderunner


class ConfigTests(unittest.TestCase):
    def test_missing_and_malformed_config(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "run.json"
            with mock.patch.object(coderunner, "CONFIG_FILE", path):
                self.assertEqual(coderunner.load_config(), {})
                path.write_text("not json", encoding="utf-8")
                self.assertEqual(coderunner.load_config(), {})
                path.write_text("[1,2]", encoding="utf-8")
                self.assertEqual(coderunner.load_config(), {})
                data = {"commands": {"python": "python3 {file}"},
                        "env": {"MODE": "1"}}
                path.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual(coderunner.load_config(), data)


class CommandTests(unittest.TestCase):
    def test_default_python_command(self):
        which = lambda n: "/usr/bin/" + n if n == "python3" else None
        argv, cwd, env, reason = coderunner.command_for(
            "/tmp/a b/main.py", "python", which=which)
        self.assertEqual(argv, ["python3", "-u", "/tmp/a b/main.py"])
        self.assertEqual(cwd, "/tmp/a b")
        self.assertEqual(env, {})
        self.assertEqual(reason, "")

    def test_compile_mode_and_missing_toolchain(self):
        which = lambda n: "/usr/bin/" + n if n == "gcc" else None
        argv, _, _, _ = coderunner.command_for(
            "/tmp/main.c", "c", mode="compile", which=which)
        self.assertEqual(argv[0], "gcc")
        argv, _, _, reason = coderunner.command_for(
            "/tmp/main.py", "python", mode="compile", which=which)
        self.assertIsNone(argv)
        self.assertIn("No compile command", reason)

    def test_overrides_and_bad_template(self):
        cfg = {"commands": {"python": {"run": "py -X {file}"}},
               "env": {"K": "v"}}
        argv, _, env, reason = coderunner.command_for(
            "/tmp/main.py", "python", config=cfg,
            which=lambda n: "/usr/bin/" + n)
        self.assertEqual(argv, ["py", "-X", "/tmp/main.py"])
        self.assertEqual(env, {"K": "v"})
        self.assertEqual(reason, "")
        cfg["commands"]["python"] = "{missing} {file}"
        argv, _, _, reason = coderunner.command_for(
            "/tmp/main.py", "python", config=cfg, which=lambda n: n)
        self.assertIsNone(argv)
        self.assertIn("Bad run command", reason)


class ParseErrorsTests(unittest.TestCase):
    def test_compiler_and_traceback_locations(self):
        out = ('main.c:12:5: error: bad thing\n'
               '  File "/tmp/y.py", line 7, in f\n'
               'main.c:12:5: error: bad thing\n')
        found = coderunner.parse_errors(out)
        self.assertEqual(len(found), 2)
        self.assertEqual((found[0]["path"], found[0]["line"], found[0]["col"]),
                         ("main.c", 12, 5))
        self.assertEqual((found[1]["path"], found[1]["line"]),
                         ("/tmp/y.py", 7))


class _FakeSession:
    def __init__(self, output=""):
        self._output = output
        self.closed = False

    def close(self):
        self.closed = True

    def alive(self):
        return not self.closed

    def output(self):
        return self._output


class _FakeUI:
    def __init__(self, output=""):
        self.tabs = []
        self.output = output

    def new_tab(self, argv=None, cwd=None, env=None, title=None):
        tab = SimpleNamespace(session=_FakeSession(self.output), title=title)
        self.tabs.append(tab)
        return tab


class RunnerTests(unittest.TestCase):
    def test_run_stop_restart_and_errors(self):
        ui = _FakeUI("x.py:3:1: error: oops")
        cfg = {"commands": {"python": "python3 -u {file}"}}
        runner = coderunner.Runner(ui, cfg, which=lambda n: "/usr/bin/" + n)
        ok, msg = runner.run("/tmp/x.py", "python")
        self.assertTrue(ok)
        self.assertIn("Running x.py", msg)
        self.assertEqual(len(runner.errors()), 1)
        self.assertTrue(runner.alive())
        self.assertTrue(runner.stop())
        self.assertFalse(runner.alive())
        self.assertEqual(runner.errors(), [])
        ok, _ = runner.restart("/tmp/x.py", "python")
        self.assertTrue(ok)

    def test_missing_toolchain_reports_reason(self):
        runner = coderunner.Runner(_FakeUI(), {}, which=lambda n: None)
        ok, msg = runner.run("/tmp/x.py", "python")
        self.assertFalse(ok)
        self.assertIn("not found", msg)


if __name__ == "__main__":
    unittest.main()
