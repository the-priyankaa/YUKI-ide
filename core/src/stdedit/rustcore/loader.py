from __future__ import annotations

import ctypes
import os
import sys
from dataclasses import dataclass
from typing import Optional

_LOADED: "RustCore | None | bool" = None


def rust_enabled() -> bool:
    val = os.environ.get("YUKI_RUST")
    if val is None or val.strip() == "":
        return True
    try:
        return int(val) != 0
    except ValueError:
        return val.strip().lower() not in {"0", "off", "false", "no"}


def _lib_name() -> str:
    if sys.platform == "darwin":
        return "libyuki_rust.dylib"
    if sys.platform.startswith("win"):
        return "yuki_rust.dll"
    return "libyuki_rust.so"


def _candidate_paths() -> list[str]:
    here = os.path.dirname(os.path.abspath(__file__))
    name = _lib_name()
    meipass = getattr(sys, "_MEIPASS", None)
    exe_dir = os.path.dirname(os.path.realpath(sys.argv[0])) if sys.argv else ""
    paths = [
        os.path.join(here, name),
        os.path.join(os.path.dirname(here), "yuki_core", name),
        os.path.join(os.path.dirname(os.path.dirname(here)), "yuki_core", name),
        os.path.join(os.path.dirname(os.path.dirname(here)), "yuki_rust", "target", "release", name),
    ]
    if meipass:
        paths.extend([os.path.join(meipass, name), os.path.join(meipass, "yuki_core", name)])
    if exe_dir:
        paths.extend([os.path.join(exe_dir, name), os.path.join(exe_dir, "yuki_core", name)])
    return paths


class QoHit(ctypes.Structure):
    _fields_ = [("index", ctypes.c_uint32), ("score", ctypes.c_double)]


@dataclass
class RustQuickOpenIndex:
    core: "RustCore"
    handle: int
    n: int

    def query(self, query_lower: bytes, limit: int) -> list[tuple[int, float]]:
        if self.handle == 0 or limit <= 0:
            return []
        buf = (QoHit * limit)()
        qbuf = (ctypes.c_ubyte * len(query_lower)).from_buffer_copy(query_lower)
        n = int(self.core.lib.yuki_qo_index_query(self.handle, qbuf, len(query_lower), limit, buf))
        return [(int(buf[i].index), float(buf[i].score)) for i in range(max(0, min(n, limit)))]

    def close(self) -> None:
        if self.handle:
            self.core.lib.yuki_qo_index_free(self.handle)
            self.handle = 0

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass


@dataclass
class RustCore:
    lib: ctypes.CDLL
    path: str

    @property
    def abi_version(self) -> int:
        return int(self.lib.yuki_rust_abi_version())

    def smoke_add(self, a: int, b: int) -> int:
        return int(self.lib.yuki_rust_smoke_add(a, b))

    def has_quick_open(self) -> bool:
        return hasattr(self.lib, "yuki_qo_index_build")

    def build_quick_open_index(self, lowers: list[str], tiers: list[int], depths: list[float]) -> Optional[RustQuickOpenIndex]:
        if not self.has_quick_open():
            return None
        n = len(lowers)
        if n != len(tiers) or n != len(depths):
            return None
        # ASCII-only fast path preserves Python semantics exactly for ASCII.
        try:
            blob = ("\0".join(lowers) + ("\0" if n else "")).encode("utf-8")
        except Exception:
            return None
        # bail on non-ascii lowercasing edge cases; Python fallback keeps correctness
        if any(ord(ch) > 127 for s in lowers for ch in s):
            return None
        tbuf = (ctypes.c_ubyte * n)(*[(1 if int(t) else 0) for t in tiers])
        dbuf = (ctypes.c_float * n)(*[float(d) for d in depths])
        lbuf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
        h = self.lib.yuki_qo_index_build(lbuf, len(blob), n, tbuf, dbuf)
        if not h:
            return None
        return RustQuickOpenIndex(core=self, handle=int(h), n=n)


def _configure(lib: ctypes.CDLL) -> None:
    lib.yuki_rust_abi_version.argtypes = []
    lib.yuki_rust_abi_version.restype = ctypes.c_int
    lib.yuki_rust_smoke_add.argtypes = [ctypes.c_int, ctypes.c_int]
    lib.yuki_rust_smoke_add.restype = ctypes.c_int
    # quick open (ABI v2+) optional
    if hasattr(lib, "yuki_qo_index_build"):
        lib.yuki_qo_index_build.argtypes = [ctypes.POINTER(ctypes.c_ubyte), ctypes.c_size_t, ctypes.c_uint32,
                                            ctypes.POINTER(ctypes.c_ubyte), ctypes.POINTER(ctypes.c_float)]
        lib.yuki_qo_index_build.restype = ctypes.c_void_p
        lib.yuki_qo_index_free.argtypes = [ctypes.c_void_p]
        lib.yuki_qo_index_free.restype = None
        lib.yuki_qo_index_query.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_size_t,
                                            ctypes.c_uint32, ctypes.c_void_p]
        lib.yuki_qo_index_query.restype = ctypes.c_uint32


def get_rust_core() -> Optional[RustCore]:
    global _LOADED
    if not rust_enabled():
        return None
    if _LOADED is False:
        return None
    if isinstance(_LOADED, RustCore):
        return _LOADED
    for path in _candidate_paths():
        if not os.path.exists(path):
            continue
        try:
            lib = ctypes.CDLL(path)
            _configure(lib)
            _LOADED = RustCore(lib=lib, path=path)
            return _LOADED
        except Exception:
            continue
    _LOADED = False
    return None
