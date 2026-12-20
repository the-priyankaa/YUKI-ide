#!/usr/bin/env python3
"""Quick Open baseline benchmark (stdlib only).

Generates a synthetic file corpus and measures index build + fuzzy query
latency/RSS. Used to justify and validate Rust migration.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import statistics
import sys
import tempfile
import time
import tracemalloc

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from stdedit.quick_open import _fuzzy_search_lowered, build_file_index, fuzzy_search  # noqa: E402
from stdedit.rustcore import get_rust_core  # noqa: E402


def rss_mb() -> float:
    try:
        with open("/proc/self/statm") as f:
            pages = int(f.read().split()[1])
        return pages * os.sysconf("SC_PAGESIZE") / (1024 * 1024)
    except Exception:
        return float("nan")


def make_corpus(root: str, n: int) -> None:
    for i in range(n):
        d = os.path.join(root, f"proj{(i // 2000) % 20}", f"pkg{(i // 200) % 100}", f"sub{(i // 20) % 10}")
        os.makedirs(d, exist_ok=True)
        name = f"file_{i % 500}_{i}.py" if i % 3 else f"module_{i % 1000}_{i}.txt"
        with open(os.path.join(d, name), "w", encoding="utf-8") as f:
            f.write("")
    for i in range(200):
        d = os.path.join(root, ".config", f"app{i % 20}")
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, f"conf_{i}.json"), "w", encoding="utf-8") as f:
            f.write("")


def _bench_queries(queries, repeat, fn):
    rows = []
    for q in queries:
        samples = []
        res_n = 0
        for _ in range(repeat):
            t0 = time.perf_counter()
            r = fn(q)
            samples.append((time.perf_counter() - t0) * 1000)
            res_n = len(r)
        rows.append({
            "query": q,
            "results": res_n,
            "ms_p50": round(statistics.median(samples), 3),
            "ms_min": round(min(samples), 3),
        })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", type=int, default=40000)
    ap.add_argument("--repeat", type=int, default=7)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    random.seed(0)
    root = tempfile.mkdtemp(prefix="yuki_qo_")
    try:
        make_corpus(root, args.files)
        tracemalloc.start()
        t_build0 = time.perf_counter()
        files = build_file_index(root)
        t_build1 = time.perf_counter()
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        lowers = [p.lower() for p in files]
        # default tiers/depths 0 for bench (tier classification not central to CPU kernel)
        tiers = [0] * len(files)
        depths = [float(p.count(os.sep)) for p in files]
        queries = ["main", "file_123", "module_42", "conf_1", "xyznone", "pkg50/sub3/file_7"]
        for q in queries:
            fuzzy_search(q, files, limit=20)
        py_rows = _bench_queries(queries, args.repeat, lambda q: _fuzzy_search_lowered(q, files, lowers, 20, tiers=tiers, depths=depths))

        rust_rows = None
        rust_build_ms = None
        core = get_rust_core()
        if core is not None and core.has_quick_open():
            t0 = time.perf_counter()
            idx = core.build_quick_open_index(lowers, tiers, depths)
            rust_build_ms = (time.perf_counter() - t0) * 1000
            if idx is not None:
                def rust_query(q):
                    ql = q.lower().encode("utf-8")
                    hits = idx.query(ql, 20)
                    res = [(score, files[i]) for i, score in hits if 0 <= i < len(files)]
                    res.sort(key=lambda x: (-x[0], x[1]))
                    return res
                # parity sanity
                for q in queries:
                    py = _fuzzy_search_lowered(q, files, lowers, 20, tiers=tiers, depths=depths)
                    rs = rust_query(q)
                    if [p for _, p in py] != [p for _, p in rs]:
                        rust_rows = [{"error": f"parity mismatch for {q}"}]
                        break
                if rust_rows is None:
                    rust_rows = _bench_queries(queries, args.repeat, rust_query)
                idx.close()

        out = {
            "files_indexed": len(files),
            "index_build_s": round(t_build1 - t_build0, 4),
            "index_build_py_peak_mb": round(peak / 1024 / 1024, 2),
            "rss_mb": round(rss_mb(), 2),
            "python": py_rows,
            "rust_index_build_ms": round(rust_build_ms, 3) if rust_build_ms is not None else None,
            "rust": rust_rows,
        }
        if args.json:
            print(json.dumps(out, indent=2))
        else:
            print(f"files_indexed={out['files_indexed']} index_build_s={out['index_build_s']} py_peak_mb={out['index_build_py_peak_mb']} rss_mb={out['rss_mb']}")
            print("python:")
            for r in py_rows:
                print(f"  query={r['query']:<20} results={r['results']:<3} p50_ms={r['ms_p50']:<8} min_ms={r['ms_min']}")
            if rust_rows is None:
                print("rust: unavailable (fallback active)")
            else:
                print(f"rust_index_build_ms={out['rust_index_build_ms']}")
                for r in rust_rows:
                    if 'error' in r:
                        print(f"  {r['error']}")
                    else:
                        print(f"  query={r['query']:<20} results={r['results']:<3} p50_ms={r['ms_p50']:<8} min_ms={r['ms_min']}")
        return 0
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
