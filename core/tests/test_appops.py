"""Tests for appops — Settings/CLI update and uninstall actions."""

from __future__ import annotations

import hashlib
import io
import sys
import tarfile
import urllib.error
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import stdedit.appops as appops
import stdedit.settings as settings
from stdedit.version import VERSION


class ActionRowTests(unittest.TestCase):
    def test_enter_cancels_uninstall(self):
        from stdedit import tui
        with mock.patch.object(tui, "_get_key", return_value="\n"), \
             mock.patch.object(tui, "_draw_status_prompt"), \
             mock.patch.object(appops, "uninstall") as remove:
            self.assertEqual(tui._settings_action("action_uninstall", None),
                             "Uninstall cancelled")
            remove.assert_not_called()

    def test_action_rows_are_present_and_not_toggles(self):
        keys = [key for key, _label in settings.LABELS]
        self.assertIn("action_update", keys)
        self.assertIn("action_uninstall", keys)
        self.assertTrue(settings.is_action_key("action_update"))
        self.assertTrue(settings.is_action_key("action_uninstall"))
        self.assertFalse(settings.is_radio_key("action_update"))
        self.assertFalse(settings.get("action_update"))


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.bin = Path(directory.name)
        self.launcher = self.bin / "yuki"
        patch = mock.patch.object(appops.install, "get_bin_dir", return_value=directory.name)
        patch.start()
        self.addCleanup(patch.stop)

    def source(self):
        root = self.bin / "other" / "core"
        target = root / ".venv/bin/yuki"
        target.parent.mkdir(parents=True)
        target.write_text("from stdedit.main import main\n")
        module = root / "src/stdedit/appops.py"
        module.parent.mkdir(parents=True)
        module.touch()
        self.launcher.symlink_to(target)
        return target

    def test_other_checkout(self):
        target = self.source()
        (self.bin / "carl").symlink_to(target.with_name("carl"))
        self.assertTrue(appops.uninstall()[0])
        self.assertFalse(self.launcher.is_symlink())
        self.assertFalse((self.bin / "carl").is_symlink())
        self.assertTrue(target.exists())

    def test_foreign_launchers(self):
        self.launcher.write_text("mine")
        self.assertFalse(appops.uninstall()[0])
        self.assertEqual(self.launcher.read_text(), "mine")
        self.launcher.unlink()
        self.launcher.symlink_to(self.bin / "other")
        self.assertFalse(appops.uninstall()[0])
        self.assertTrue(self.launcher.is_symlink())

    def test_standalone(self):
        self.launcher.write_text("binary")
        with mock.patch.object(sys, "frozen", True, create=True), \
             mock.patch.object(sys, "executable", str(self.launcher)):
            self.assertTrue(appops.uninstall()[0])
        self.assertFalse(self.launcher.exists())
        self.assertIn("Nothing to uninstall", appops.uninstall()[1])

    def test_permission_failure(self):
        self.source()
        with mock.patch("os.remove", side_effect=PermissionError("denied")):
            self.assertFalse(appops.uninstall()[0])
        self.assertTrue(self.launcher.exists())

    def test_up_to_date(self):
        for version in (VERSION, "0.1.0"):
            opener = mock.Mock(return_value=io.BytesIO(
                ('{"tag_name":"v' + version + '"}').encode()))
            ok, msg = appops.update(opener=opener)
            self.assertTrue(ok)
            self.assertIn("up to date", msg)

    def release(self, corrupt=False):
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as archive:
            member = tarfile.TarInfo("yuki")
            member.size = 3
            archive.addfile(member, io.BytesIO(b"new"))
        digest = hashlib.sha256(data.getvalue()).hexdigest()
        sums = f"{digest}  yuki-linux-x86_64.tar.gz\n".encode()
        return mock.Mock(side_effect=[io.BytesIO(b'{"tag_name":"v0.10.0"}'),
                                      io.BytesIO(sums),
                                      io.BytesIO(b"bad" if corrupt else data.getvalue())])

    @mock.patch("platform.system", return_value="Linux")
    @mock.patch("platform.machine", return_value="x86_64")
    def test_confirm_verify_replace(self, *_):
        target = self.source()
        alias = self.bin / "stdedit"
        alias.symlink_to(target.with_name("stdedit"))
        opener = self.release()
        appops.update(opener=opener, confirm=lambda _: False)
        self.assertEqual(opener.call_count, 1)
        ok, msg = appops.update(opener=self.release(True), confirm=lambda _: True)
        self.assertFalse(ok)
        self.assertIn("checksum", msg.lower())
        self.assertTrue(self.launcher.is_symlink())
        ok, msg = appops.update(opener=self.release(), confirm=lambda _: True)
        self.assertTrue(ok)
        self.assertEqual(self.launcher.read_bytes(), b"new")
        self.assertTrue(target.exists())
        self.assertTrue(self.launcher.stat().st_mode & 0o100)
        self.assertEqual(alias.resolve(), self.launcher)

    def test_offline(self):
        def offline(*_a, **_k):
            raise OSError("offline")

        ok, msg = appops.update(opener=offline)
        self.assertFalse(ok)
        self.assertIn("offline", msg)

    def test_no_release(self):
        error = urllib.error.HTTPError(appops.RELEASES_API, 404, "Not Found", {}, None)
        ok, msg = appops.update(opener=mock.Mock(side_effect=error))
        self.assertFalse(ok)
        self.assertIn("No published release", msg)


if __name__ == "__main__":
    unittest.main()
