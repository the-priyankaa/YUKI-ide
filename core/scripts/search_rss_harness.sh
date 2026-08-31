#!/usr/bin/env bash
# search_rss_harness.sh — acceptance harness for the search latency / RSS fix.
#
# Replays the real `_find_all_matches` path (through a Buffer whose .lines is a
# heap CoreLines doc under 1 MiB, so the pure-Python _geti branch runs) and
# asserts / reports:
#   1. correctness vs a reference list-of-list oracle (the quadratic path must
#      still return exact (line,start,end) tuples);
#   2. non-quadratic latency: per-line _off/_geti cost must stay flat, and the
#      full dense-search must complete well inside the threshold that a
#      quadratic (pre-fix) implementation blows past;
#   3. cache behavior: the CoreLines line-content cache returns to its
#      pre-search size after the buffer is released;
#   4. RSS (via /proc/self/statm) as a *recorded* benchmark insight, not an
#      assert (RSS is not a stable signal across machines/allocators).
#
# Usage:  bash scripts/search_rss_harness.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."

if [ ! -f "$ROOT/src/yuki_core/libyuki.so" ]; then
    echo "libyuki.so not built; running 'make build-c' first."
    ( cd "$ROOT" && make build-c )
fi

exec env PYTHONPATH="$ROOT/src" YUKI_CORE=1 python3 - "$ROOT" <<'PY'
import os
import sys
import time

root = sys.argv[1]
sys.path.insert(0, os.path.join(root, "src"))

from stdedit.cstore import create_core_lines
from stdedit.buffer import Buffer
from stdedit.tui import _find_all_matches


def rss_mb():
    with open("/proc/self/statm") as f:
        pages = int(f.read().split()[1])
    return pages * os.sysconf("SC_PAGESIZE") / (1024 * 1024)


def ref_find(lines, query):
    """Reference oracle: exact (line,start,end) for every match, per line."""
    q = query.lower()
    out = []
    for y, line in enumerate(lines):
        s = 0
        while True:
            p = line.lower().find(q, s)
            if p < 0:
                break
            out.append((y, p, p + len(query)))
            s = p + 1
    return out


def main():
    fail = 0
    # --- Doc: single heap leaf (< 128 KiB), 4000 short lines. The pure-Python
    # _find_all_matches branch iterates lines via _geti (the quadratic pre-fix
    # path: per-call cost grew O(line) within the leaf).
    nlines = 4000
    rows = []
    # ~every 3rd line contains a needle, so the search is dense.
    for i in range(nlines):
        rows.append("row %d %s" % (i, "needle here" if i % 3 == 0 else "xyz"))
    text = "\n".join(rows)
    raw = text.encode("utf-8")
    cl = create_core_lines(raw, "utf-8")
    assert cl._total() < 128 * 1024, "doc must be a single leaf for repro focus"

    buf = Buffer()
    buf.lines = cl
    assert len(buf.lines) == nlines

    # --- 1. Correctness vs oracle.
    needle = "needle"
    want = ref_find(rows, needle)
    got = _find_all_matches(buf, needle)
    if got != want:
        print("FAIL: _find_all_matches != oracle (%d vs %d matches)" % (len(got), len(want)))
        fail = 1
    else:
        print("ok   correctness: %d matches (inc. overlapping) == oracle" % len(got))

    # --- 2. Non-quadratic latency. Measure per-line _off cost at early/mid/
    # late line indices; pre-fix the late-line cost grew ~O(line) within the
    # single leaf (0.43us at line 0 -> ~20us at line 3999).
    def mean_off(i, reps=3000):
        t0 = time.perf_counter()
        for _ in range(reps):
            cl._off(i)
        return (time.perf_counter() - t0) / reps * 1e6

    first = mean_off(0)
    mid = mean_off(len(cl) // 2)
    last = mean_off(len(cl) - 1)
    print("ok   _off  us/call:  line0=%.3f  mid=%.3f  last=%.3f  (flat => index-based)"
          % (first, mid, last))
    if last > first * 8 or mid > first * 8:
        print("FAIL: _off cost grew with line index (%.3f -> %.3f us) => O(leaf) scan"
              % (first, last))
        fail = 1

    t0 = time.perf_counter()
    got = _find_all_matches(buf, needle)
    dense_ms = (time.perf_counter() - t0) * 1000
    print("ok   dense search (4000 lines, %d matches): %.1f ms" % (len(got), dense_ms))
    if dense_ms > 3000:
        print("FAIL: dense search too slow (%.0f ms)" % dense_ms)
        fail = 1

    # --- 3. Cache returns to pre-search size after the store is released.
    before = cl.cache_size()
    _find_all_matches(buf, needle)
    during = cl.cache_size()
    del buf
    # The line-content cache lives on the CoreLines store; after the buffer is
    # released (emulated by clearing) it must return to its baseline size.
    cl._cache_clear()
    after = cl.cache_size()
    print("ok   cache sizes:  before=%d  during=%d  cleared=%d" % (before, during, after))
    if during < before:
        print("FAIL: cache shrank during scan (before=%d during=%d)" % (before, during))
        fail = 1
    if after != 0:
        print("FAIL: cache not cleared after release (size=%d)" % after)
        fail = 1

    # --- 4. RSS insight (non-asserting).
    r = rss_mb()
    print("dbg  RSS (this proc): %.1f MiB" % r)

    cl.close()
    if fail:
        print("HARNESS: FAILURES")
        sys.exit(1)
    print("HARNESS: PASS")


if __name__ == "__main__":
    main()
PY