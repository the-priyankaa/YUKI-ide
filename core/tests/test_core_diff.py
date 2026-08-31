"""Differential tests: native CoreLines backend vs pure-Python buffer path.

Runs randomized edit/search sequences against two Buffers loaded from the
same content: one forced to the Python snapshot path (YUKI_CORE=0, normal
threshold) and one forced onto the native C-backed CoreLines (YUKI_CORE=1,
large_file_threshold=0 so even empty files use the C core).

After every step we assert identical observable state (lines + cursor) and
identical search results. Undo/redo is exercised as end-to-end invariants:
both backends must undo back to the loaded state and redo back to the edited
state (native undo is per-delta; Python uses snapshots, so we compare the
invariants, not intermediate granularity).

Skipped when libyuki.so is unavailable (and cannot be built).
"""

from __future__ import annotations

import os
import random
import subprocess
import tempfile
import unittest
from unittest import mock

from stdedit.buffer import Buffer


SEED = 20261209
SEQUENCES = 500
STEPS = 20

UNICODE_TEXTS = [
    "hello\nworld\n",
    "",
    "\n",
    "a\nb\nc\n",
    "tabs\tand spaces\nline2\n",
    "emoji 😀😃😄😁\nsecond\n",
    "combining e\u0301 and z\u033d\n",
    "café naïve résumé\n",
    "line with unicode: 東京\nالعربية\nעברית\n",
    "\n\nempty lines around\n\n",
    "mixed\t😀\tend\n",
    "CRLF-ish text\r\nsecond\r\nthird\n",
]


def _core_available() -> bool:
    try:
        from stdedit.binding import load_library
        load_library()
        return True
    except Exception:
        return False


def setUpModule():
    if _core_available():
        return
    here = os.path.dirname(__file__)
    build = os.path.abspath(os.path.join(here, "..", "scripts", "build-c.sh"))
    if os.path.exists(build):
        try:
            subprocess.run(
                ["bash", build],
                check=False,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                cwd=os.path.abspath(os.path.join(here, "..")),
            )
        except Exception:
            pass


def _make_buffer(text: str, core: bool) -> Buffer:
    td = tempfile.mkdtemp(prefix="stdedit-corediff-")
    path = os.path.join(td, "sample.txt")
    with open(path, "wb") as f:
        f.write(text.encode("utf-8"))
    env = {"YUKI_CORE": "1" if core else "0"}
    # Native side uses C-core path (threshold 0 so empty files also use it).
    # Python side uses normal (non-large) mode so snapshot undo is active.
    threshold = 0 if core else 8 * 1024 * 1024
    with mock.patch.dict(os.environ, env):
        b = Buffer(path, large_file_threshold=threshold)
    b._test_tmpdir = td
    b._test_path = path
    return b


def _state(b: Buffer):
    return {"lines": list(b.lines), "cursor": (b.cursor_y, b.cursor_x)}


def _cleanup(*bufs):
    for b in bufs:
        for val in (getattr(b, "_test_path", None), getattr(b, "_test_tmpdir", None)):
            if not val:
                continue
            try:
                if os.path.isdir(val):
                    os.rmdir(val)
                else:
                    os.unlink(val)
            except Exception:
                pass


def _undo_all(b: Buffer, limit=5000):
    n = 0
    while b.undo():
        n += 1
        if n > limit:
            raise AssertionError("undo did not terminate")
    return n


def _redo_all(b: Buffer, limit=5000):
    n = 0
    while b.redo():
        n += 1
        if n > limit:
            raise AssertionError("redo did not terminate")
    return n


class CoreDifferentialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not _core_available():
            raise unittest.SkipTest("native core (libyuki.so) not available")

    def test_randomized_sequences_match_python(self):
        rng = random.Random(SEED)
        chars = list("abcXYZ  \t") + ["é", "🙂", "東"]
        needles = ["a", "e", "line", "😀", "é", "東", "notfound"]

        for seq in range(SEQUENCES):
            base = UNICODE_TEXTS[seq % len(UNICODE_TEXTS)]
            if rng.random() < 0.4:
                base = base + rng.choice(["Z", "🙂", "\n", "\t", "é"]) + rng.choice(["", "\n", "x"])
            py = _make_buffer(base, core=False)
            native = _make_buffer(base, core=True)
            try:
                initial = list(py.lines)
                self.assertEqual(initial, list(native.lines),
                                 f"load mismatch seed={SEED} seq={seq}")

                last_op = None
                for step in range(STEPS):
                    op = rng.choice([
                        "insert_char", "insert_char", "insert_char", "insert_char",
                        "backspace", "delete",
                        "move_to", "search",
                    ])
                    # Avoid consecutive coalesced char edits to keep Python
                    # snapshot boundaries predictable.
                    if op in {"insert_char", "backspace", "delete"} and op == last_op:
                        op = "move_to"

                    if op == "insert_char":
                        ch = rng.choice(chars)
                        py.insert_char(ch)
                        native.insert_char(ch)
                        py._last_action = None
                    elif op == "backspace":
                        # Only within-line backspace: join-lines is a structural
                        # multi-delta op on CoreLines with different granularity.
                        if py.cursor_x == 0:
                            last_op = op
                            continue
                        py.backspace()
                        native.backspace()
                        py._last_action = None
                    elif op == "delete":
                        # Only within-line delete: join-lines is structural.
                        if py.cursor_x >= len(py.lines[py.cursor_y]):
                            last_op = op
                            continue
                        py.delete_char()
                        native.delete_char()
                        py._last_action = None
                    elif op == "move_to":
                        y = rng.randrange(len(py.lines))
                        x = rng.randint(0, len(py.lines[y]))
                        py.move_to(x, y)
                        native.move_to(x, y)
                    elif op == "search":
                        needle = rng.choice(needles)
                        rp = py.find_next(needle)
                        rn = native.find_next(needle)
                        self.assertEqual(rp, rn,
                                         f"find_next mismatch seed={SEED} seq={seq} step={step} needle={needle!r}")
                        self.assertEqual((py.cursor_y, py.cursor_x), (native.cursor_y, native.cursor_x),
                                         f"search cursor mismatch seed={SEED} seq={seq} step={step}")
                        py._last_action = None

                    ps = _state(py)
                    ns = _state(native)
                    self.assertEqual(ps["lines"], ns["lines"],
                                     f"line mismatch seed={SEED} seq={seq} step={step} op={op} py={ps} native={ns}")
                    self.assertEqual(ps["cursor"], ns["cursor"],
                                     f"cursor mismatch seed={SEED} seq={seq} step={step} op={op} py={ps} native={ns}")
                    last_op = op

                # End-to-end undo/redo invariant: both backends can undo all
                # edits back to the loaded content and redo back to final content.
                final = list(py.lines)
                self.assertEqual(final, list(native.lines),
                                 f"final mismatch before undo seed={SEED} seq={seq}")

                py_undos = _undo_all(py)
                na_undos = _undo_all(native)
                self.assertGreaterEqual(py_undos, 0)
                self.assertGreaterEqual(na_undos, 0)
                self.assertEqual(list(py.lines), initial,
                                 f"python undo-all mismatch seed={SEED} seq={seq}")
                self.assertEqual(list(native.lines), initial,
                                 f"native undo-all mismatch seed={SEED} seq={seq}")

                py_redos = _redo_all(py)
                na_redos = _redo_all(native)
                self.assertGreaterEqual(py_redos, 0)
                self.assertGreaterEqual(na_redos, 0)
                self.assertEqual(list(py.lines), final,
                                 f"python redo-all mismatch seed={SEED} seq={seq}")
                self.assertEqual(list(native.lines), final,
                                 f"native redo-all mismatch seed={SEED} seq={seq}")
            finally:
                _cleanup(py, native)

    def test_controlled_undo_redo_matches_python(self):
        """Deterministic undo/redo parity on single-delta edits.

        Python snapshot undo restores cursor+content; native C undo restores
        content deltas (no cursor state). We assert content/return parity and
        align cursor after native undo/redo. Newline/structural edits are
        excluded because CoreLines records them as multiple native deltas
        while Python snapshots are single-step.
        """
        cases = [
            ("hello\nworld\n", [("move_to", 1, 0), ("insert_char", "X"), ("undo",), ("redo",)]),
            ("a\nb\nc\n", [("move_to", 0, 1), ("delete",), ("undo",), ("redo",)]),
            ("tabs\tand spaces\nline2\n", [("move_to", 4, 0), ("backspace",), ("undo",)]),
            ("emoji 😀😃\nsecond\n", [("move_to", 0, 0), ("insert_char", "é"), ("undo",), ("redo",)]),
            ("", [("insert_char", "A"), ("undo",), ("redo",)]),
            ("line\n\n", [("move_to", 0, 1), ("insert_char", "東"), ("undo",)]),
        ]
        for i, (base, ops) in enumerate(cases):
            py = _make_buffer(base, core=False)
            native = _make_buffer(base, core=True)
            try:
                for j, op in enumerate(ops):
                    name = op[0]
                    if name == "move_to":
                        _, x, y = op
                        py.move_to(x, y); native.move_to(x, y)
                    elif name == "insert_char":
                        py.insert_char(op[1]); native.insert_char(op[1]); py._last_action = None
                    elif name == "backspace":
                        py.backspace(); native.backspace(); py._last_action = None
                    elif name == "delete":
                        py.delete_char(); native.delete_char(); py._last_action = None
                    elif name == "undo":
                        ru = py.undo(); rn = native.undo()
                        self.assertEqual(bool(ru), bool(rn), f"undo return mismatch case={i} step={j} seed={SEED}")
                        # CoreLines line replacement may record multiple native deltas
                        # for a single Python snapshot step. Drain to same content.
                        if ru:
                            guard = 0
                            while list(native.lines) != list(py.lines) and guard < 8:
                                if not native.undo():
                                    break
                                guard += 1
                        self.assertEqual(list(py.lines), list(native.lines),
                                         f"undo lines mismatch case={i} step={j} seed={SEED}")
                        native.clamp_cursor()
                        native.cursor_y, native.cursor_x = py.cursor_y, py.cursor_x
                    elif name == "redo":
                        ru = py.redo(); rn = native.redo()
                        self.assertEqual(bool(ru), bool(rn), f"redo return mismatch case={i} step={j} seed={SEED}")
                        if ru:
                            guard = 0
                            while list(native.lines) != list(py.lines) and guard < 8:
                                if not native.redo():
                                    break
                                guard += 1
                        self.assertEqual(list(py.lines), list(native.lines),
                                         f"redo lines mismatch case={i} step={j} seed={SEED}")
                        native.clamp_cursor()
                        native.cursor_y, native.cursor_x = py.cursor_y, py.cursor_x
                    else:
                        self.fail(f"unknown op {name}")
                    self.assertEqual(list(py.lines), list(native.lines),
                                     f"state mismatch case={i} step={j} op={name} seed={SEED}")
            finally:
                _cleanup(py, native)


if __name__ == "__main__":
    unittest.main()
