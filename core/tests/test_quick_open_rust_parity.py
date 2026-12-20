"""Cross-backend parity: Rust Quick Open scorer matches Python results."""
from __future__ import annotations

import os
import unittest

from stdedit.quick_open import _fuzzy_search_lowered
from stdedit.rustcore import get_rust_core


class TestQuickOpenRustParity(unittest.TestCase):
    def setUp(self):
        self.core = get_rust_core()
        if self.core is None or not self.core.has_quick_open():
            self.skipTest("yuki_rust quick-open backend not available")

    def _mk(self, root, rels):
        files = [os.path.join(root, r) for r in rels]
        lowers = [p.lower() for p in files]
        tiers = []
        depths = []
        for p in files:
            rel = os.path.relpath(p, root)
            top = rel.split(os.sep)[0]
            tier = 1 if (top.startswith('.') or top in {'Library', 'AppData', 'Applications'}) else 0
            depth = 0 if rel == os.curdir else len(rel.split(os.sep)) - 1
            tiers.append(tier); depths.append(float(depth))
        return files, lowers, tiers, depths

    def _assert_parity(self, root, rels, query, limit=20):
        files, lowers, tiers, depths = self._mk(root, rels)
        py = _fuzzy_search_lowered(query, files, lowers, limit, tiers=tiers, depths=depths)
        idx = self.core.build_quick_open_index(lowers, tiers, depths)
        self.assertIsNotNone(idx)
        try:
            ql = query.lower().encode('utf-8')
            hits = idx.query(ql, limit)
            rs = [(score, files[i]) for i, score in hits if 0 <= i < len(files)]
            rs.sort(key=lambda x: (-x[0], x[1]))
        finally:
            idx.close()
        self.assertEqual([p for _, p in py], [p for _, p in rs])
        for (ps, pp), (rs_, rp) in zip(py, rs):
            self.assertEqual(pp, rp)
            self.assertAlmostEqual(ps, rs_, places=6)

    def test_basic_queries(self):
        root = '/tmp/yukiqo'
        rels = [
            'src/main.py', 'src/utils.py', 'src/pkg/main_window.py',
            'README.md', '.config/app/conf_main.json', 'deep/a/b/c/main.txt',
            'tests/test_main.py', 'src/quick_open.py',
        ]
        for q in ['main', 'tui', 'conf', 'xyz', 's/m', 'read']:
            with self.subTest(q=q):
                self._assert_parity(root, rels, q)

    def test_tier_depth_order(self):
        root = '/home/u'
        rels = [
            'Projects/app/EDA.py',
            '.config/some/EDA.py',
            'Projects/app/deep/nested/EDA.py',
            'Library/EDA.py',
        ]
        self._assert_parity(root, rels, 'EDA')

    def test_empty_and_no_match(self):
        root = '/r'
        rels = ['a.py', 'b/c.py']
        self._assert_parity(root, rels, '')
        self._assert_parity(root, rels, 'zzzznotfound')


if __name__ == '__main__':
    unittest.main()
