#!/usr/bin/env bash
# bench.sh — YUKI native-core vs pure-Python performance benchmark.
# Exercises open (load), editing, search, and undo on a large generated file,
# reporting wall-clock latency and peak RSS for both the C core (YUKI_CORE=1)
# and the Python fallback (YUKI_CORE=0).
#
# Usage:  make bench   (or)   bash scripts/bench.sh
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$HERE/.."
PYTHON="${PYTHON:-python3}"

if [ ! -f "$ROOT/src/yuki_core/libyuki.so" ]; then
    echo "libyuki.so not built; running 'make build-c' first."
    ( cd "$ROOT" && make build-c )
fi

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

MB="$(( 24 * 1024 * 1024 ))"   # 24 MiB document
BIG="$WORK/big.txt"

"$PYTHON" - "$MB" "$BIG" <<'PY'
import sys
mb = int(sys.argv[1]); path = sys.argv[2]
need = mb
chunk = ("The quick brown fox jumps over the lazy dog. line %09d\n" % 0)
line = ("The quick brown fox jumps over the lazy dog. ")*3 + "\n"
with open(path, "wb") as f:
    written = 0
    while written < need:
        f.write(line.encode())
        written += len(line)
PY

echo "workload: $(du -sh "$BIG" | cut -f1) $(basename "$BIG")"
echo

export YUKI_BENCH_ROOT="$ROOT"
"$PYTHON" - "$BIG" <<'PY'
import gc
import os
import sys
import time

path = sys.argv[1]
launch_dir = os.environ.get("YUKI_BENCH_ROOT", os.getcwd())
sys.path.insert(0, os.path.join(launch_dir, "src"))

from stdedit.buffer import Buffer

def rss_mb():
    try:
        with open("/proc/self/statm") as f:
            pages = int(f.read().split()[1])
        return pages * os.sysconf("SC_PAGESIZE") / (1024 * 1024)
    except Exception:
        return float("nan")

def load_buf(core):
    if core:
        os.environ["YUKI_CORE"] = "1"
    else:
        os.environ["YUKI_CORE"] = "0"
    b = Buffer()
    t0 = time.perf_counter()
    b.load(path)
    el = time.perf_counter() - t0
    mem = rss_mb()
    return b, el, mem

def bench_c_loadmode(mode):
    """Measure the RSS *delta* of opening a large file in a clean subprocess,
    using the C core either zero-copy mmap or the heap copy. The delta isolates
    the Phase-2 RAM target: mmap must add ~0 app-owned memory (page-cache /
    working-set only), heap must add ~the file size."""
    import subprocess
    code = (
        "import os,sys,time\n"
        "from stdedit.cstore import open_core_lines, create_core_lines\n"
        "path=sys.argv[1]; mode=sys.argv[2]\n"
        "def rkb():\n"
        "    with open('/proc/self/statm') as f:\n"
        "        return int(f.read().split()[1])*4096//1024\n"
        "before=rkb()\n"
        "keep=None\n"
        "if mode=='mmap':\n"
        "    keep=open_core_lines(path,'utf-8')\n"
        "else:\n"
        "    with open(path,'rb') as f:\n"
        "        raw=f.read()\n"
        "    keep=create_core_lines(raw,'utf-8')\n"
        "keep[0]; keep[len(keep)-1]\n"
        "print((rkb()-before)/1024.0)\n"
    )
    env = dict(os.environ)
    env["YUKI_CORE"] = "1"
    env["PYTHONPATH"] = os.path.join(os.environ.get("YUKI_BENCH_ROOT", os.getcwd()), "src")
    out = subprocess.check_output([sys.executable, "-c", code, path, mode], env=env)
    return float(out.decode().strip())

def bench(core):
    b, open_s, mem_after_open = load_buf(core)
    # editing: a few thousand char inserts near the start
    b.move_to(0, 0)
    t0 = time.perf_counter()
    n = 3000
    for i in range(n):
        b.insert_char("x")
    edit_s = time.perf_counter() - t0

    # search: locate a needle present near the end
    b.move_to(0, 0)
    t0 = time.perf_counter()
    found = b.find_next("quick brown fox jumps over the lazy dog.")
    search_s = time.perf_counter() - t0

    # undo as many edits as possible
    t0 = time.perf_counter()
    undone = 0
    while b.undo():
        undone += 1
    undo_s = time.perf_counter() - t0

    mem_end = rss_mb()
    gc.collect()
    return dict(open_ms=open_s*1000, edit_ms=edit_s*1000,
                search_ms=search_s*1000, undo_ms=undo_s*1000,
                undone=undone, found=found, rss_after_open=mem_after_open,
                rss_end=mem_end)

# warm up the C library so RSS includes it before measurements
_, _, _ = load_buf(True)

os.environ["YUKI_CORE"] = "1"
c = bench(True)
os.environ["YUKI_CORE"] = "0"
p = bench(False)

os.environ["YUKI_CORE"] = "1"
mmap_delta = bench_c_loadmode("mmap")
heap_delta = bench_c_loadmode("heap")

hdr = f"{'metric':<22}{'C core':>14}{'Python':>14}{'speedup':>12}"
print("  " + "-" * (len(hdr)))
def row(name, cval, pval, lower_better=True):
    ratio = (pval / cval) if cval else float("inf")
    mark = f"{ratio:8.1f}x" if (lower_better and ratio > 1) else f"{ratio:8.2f}x"
    print(f"{name:<22}{cval:>10.3f} ms{pval:>10.3f} ms{mark:>12}")

print("\n  " + hdr)
print("-" * (len(hdr)))
row("open (load) ms", c["open_ms"], p["open_ms"])
row("edit (3k chars) ms", c["edit_ms"], p["edit_ms"])
row("search ms", c["search_ms"], p["search_ms"])
row("undo (whole history) ms", c["undo_ms"], p["undo_ms"])
print(f"{'undo count':<22}{c['undone']:>14}{p['undone']:>14}")
print(f"{'match found':<22}{str(c['found'] is not None):>14}{str(p['found'] is not None):>14}")
print(f"\n  {'RSS after open (MB)':<22}{c['rss_after_open']:>14.1f}{p['rss_after_open']:>14.1f}")
print(f"  {'RSS end (MB)':<22}{c['rss_end']:>14.1f}{p['rss_end']:>14.1f}")
print(f"  {'RSS delta — mmap load (MB)':<22}{mmap_delta:>14.1f}{'(disk-backed)':>14}")
print(f"  {'RSS delta — heap load (MB)':<22}{heap_delta:>14.1f}{'(app-owned copy)':>14}")
print()
PY