"""Tests for appops — Settings/CLI update and uninstall actions."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import stdedit.appops as appops
import stdedit.settings as settings
from stdedit.version import VERSION


class _Response:
    def __init__(self, payload):
        self._data = payload.encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def read(self):
        return self._data


class ActionRowTests(unittest.TestCase):
    def test_action_rows_are_present_and_not_toggles(self):
        keys = [key for key, _label in settings.LABELS]
        self.assertIn("action_update", keys)
        self.assertIn("action_uninstall", keys)
        self.assertTrue(settings.is_action_key("action_update"))
        self.assertTrue(settings.is_action_key("action_uninstall"))
        self.assertFalse(settings.is_radio_key("action_update"))
        self.assertFalse(settings.get("action_update"))


class UninstallTests(unittest.TestCase):
    def test_removes_owned_link_and_standalone_binary(self):
        with tempfile.TemporaryDirectory() as td:
            bin_dir = os.path.join(td, "bin")
            os.makedirs(bin_dir)
            standalone = os.path.join(bin_dir, "yuki")
            Path(standalone).write_text("binary", encoding="utf-8")
            with mock.patch.object(appops.install, "get_bin_dir",
                                   return_value=bin_dir), \
                 mock.patch.object(appops.install, "get_project_root",
                                   return_value=td), \
                 mock.patch.object(appops.install, "remove_links",
                                   return_value=(["/fake/yuki"], [])):
                ok, msg = appops.uninstall()
            self.assertTrue(ok)
            self.assertFalse(os.path.exists(standalone))
            self.assertIn("removed", msg)

    def test_nothing_to_uninstall(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(appops.install, "get_bin_dir",
                                   return_value=td), \
                 mock.patch.object(appops.install, "get_project_root",
                                   return_value=td), \
                 mock.patch.object(appops.install, "remove_links",
                                   return_value=([], [])):
                ok, msg = appops.uninstall()
            self.assertTrue(ok)
            self.assertIn("Nothing to uninstall", msg)


class UpdateTests(unittest.TestCase):
    def test_up_to_date(self):
        opener = lambda *_a, **_k: _Response(
            '{"tag_name": "v' + VERSION + '"}')
        ok, msg = appops.update(opener=opener)
        self.assertTrue(ok)
        self.assertIn("up to date", msg)

    def test_newer_release(self):
        opener = lambda *_a, **_k: _Response('{"tag_name": "v9.9.9"}')
        ok, msg = appops.update(opener=opener)
        self.assertTrue(ok)
        self.assertIn("9.9.9", msg)
        self.assertIn(appops.INSTALL_CMD, msg)

    def test_offline(self):
        def offline(*_a, **_k):
            raise OSError("offline")

        ok, msg = appops.update(opener=offline)
        self.assertTrue(ok)
        self.assertIn("unavailable", msg)


if __name__ == "__main__":
    unittest.main()
