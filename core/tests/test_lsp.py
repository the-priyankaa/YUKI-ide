"""Focused tests for the optional stdlib LSP client."""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from unittest import mock

from stdedit import lsp


class TestFraming(unittest.TestCase):
    def test_encode_message_and_read_message(self):
        msg = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
               "params": {"text": "héllo"}}
        frame = lsp.encode_message(msg)
        self.assertTrue(frame.startswith(b"Content-Length: "))
        self.assertEqual(lsp.read_message(io.BytesIO(frame)), msg)

    def test_read_message_eof(self):
        self.assertIsNone(lsp.read_message(io.BytesIO(b"")))

    def test_utf16_roundtrip(self):
        line = "a😀b"
        for col in range(len(line) + 1):
            units = lsp.utf16_offset(line, col)
            self.assertEqual(lsp.py_column(line, units), col)


class TestResponseParsing(unittest.TestCase):
    def test_detect_server_override_and_cache(self):
        lsp.reset_detection_cache()
        with mock.patch.object(lsp.shutil, "which", return_value="/usr/bin/fake") as which:
            found = lsp.detect_server("python", "fake --stdio")
            self.assertEqual(found, (["fake", "--stdio"], "python"))
            self.assertEqual(lsp.detect_server("python"),
                             (["pyright", "--stdio"], "python"))
            self.assertEqual(which.call_count, 2)  # two distinct commands cached

    def test_detect_server_missing(self):
        lsp.reset_detection_cache()
        with mock.patch.object(lsp.shutil, "which", return_value=None):
            self.assertIsNone(lsp.detect_server("rust"))
            self.assertIsNone(lsp.detect_server("not-a-language"))

    def test_uri_helpers(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "main.py")
            with open(path, "w") as f:
                f.write("x = 1\n")
            uri = lsp.file_uri(path)
            self.assertEqual(lsp.uri_path(uri), os.path.realpath(path))
            self.assertIsNone(lsp.uri_path("/plain/path"))

    def test_completion_labels(self):
        resp = {"items": [{"label": "foo"}, {"insertText": "bar"}, {"label": ""}]}
        self.assertEqual(lsp.completion_labels(resp), ["foo", "bar"])
        self.assertEqual(lsp.completion_labels(None), [])

    def test_hover_and_signature_text(self):
        self.assertEqual(lsp.hover_text({"contents": {"value": " doc "}}), "doc")
        self.assertEqual(lsp.hover_text({"contents": [{"value": "a"}, "b"]}), "a\nb")
        sig = {"signatures": [{"label": "f(x)", "documentation": "desc"}]}
        self.assertEqual(lsp.signature_text(sig), "f(x)\ndesc")
        self.assertEqual(lsp.signature_text({}), "")

    def test_locations_and_edits(self):
        resp = [{"uri": "file:///a.py", "range": {"start": {"line": 2, "character": 3}}}]
        self.assertEqual(lsp.location_items(resp), [("file:///a.py", 2, 3)])
        self.assertEqual(lsp.location_items({"uri": "file:///a.py", "range": {"start": {"line": 1, "character": 0}}}),
                         [("file:///a.py", 1, 0)])
        edits = [{"range": {"start": {"line": 0, "character": 0},
                            "end": {"line": 0, "character": 1}},
                  "newText": "X"}]
        self.assertEqual(lsp.workspace_edits(edits), edits)
        self.assertEqual(lsp.workspace_edits({"changes": {"file:///a.py": edits}}), edits)
        actions = [{"title": "Fix", "edit": {"changes": {"file:///a.py": edits}}}]
        self.assertEqual(lsp.code_action_titles(actions), ["Fix"])
        self.assertEqual(lsp.code_action_edits(actions), edits)
        self.assertEqual(lsp.code_action_edits(actions, 4), [])

    def test_apply_edits(self):
        edits = [{"range": {"start": {"line": 0, "character": 0},
                            "end": {"line": 0, "character": 1}},
                  "newText": "x"},
                 {"range": {"start": {"line": 1, "character": 0},
                            "end": {"line": 1, "character": 3}},
                  "newText": "y"}]
        self.assertEqual(lsp.apply_edits("a=1\nb=2\n", edits), "x=1\ny\n")

    def test_diagnostic_counts(self):
        diags = [{"severity": 1}, {"severity": 2}, {"severity": 3}, {"severity": 4}]
        self.assertEqual(lsp.diagnostic_counts(diags), (1, 2))


class TestManager(unittest.TestCase):
    def test_disabled_manager_is_inert(self):
        with mock.patch.dict(os.environ, {"STDEDIT_LSP": "0"}):
            mgr = lsp.Manager(".")
            self.assertFalse(mgr.enabled())
            self.assertFalse(mgr.open("main.py", "python", "x = 1\n"))
            self.assertIsNone(mgr.completion("main.py", 0, 1).result(timeout=0.1))
            mgr.close()

    def test_no_server_is_graceful(self):
        with mock.patch.object(lsp.shutil, "which", return_value=None):
            mgr = lsp.Manager(".")
            self.assertFalse(mgr.open("main.py", "python", "x = 1\n"))
            self.assertEqual(mgr.diagnostics("main.py"), [])
            mgr.close()

    def test_close_file(self):
        fake = mock.Mock()
        mgr = lsp.Manager(".")
        mgr._clients["a.py"] = fake
        mgr.close_file("a.py")
        self.assertNotIn("a.py", mgr._clients)


if __name__ == "__main__":
    unittest.main()
