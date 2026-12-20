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
    return [
        os.path.join(here, name),
        os.path.join(os.path.dirname(here), "yuki_core", name),
        os.path.join(os.path.dirname(os.path.dirname(here)), "yuki_core", name),
        os.path.join(os.path.dirname(os.path.dirname(here)), "yuki_rust", "target", "release", name),
    ]


@dataclass
class RustCore:
    lib: ctypes.CDLL
    path: str

    @property
    def abi_version(self) -> int:
        return int(self.lib.yuki_rust_abi_version())

    def smoke_add(self, a: int, b: int) -> int:
        return int(self.lib.yuki_rust_smoke_add(a, b))

    def echo(self, data: bytes) -> bytes:
        buf = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        ptr = self.lib.yuki_rust_echo(buf, len(data))
        if not ptr:
            raise MemoryError("yuki_rust_echo returned NULL")
        try:
            return ctypes.string_at(ptr)
        finally:
            self.lib.yuki_rust_str_free(ptr)


def _configure(lib: ctypes.CDLL) -> None:
    lib.yuki_rust_abi_version.argtypes = []
    lib.yuki_rust_abi_version.restype = ctypes.c_int
    lib.yuki_rust_smoke_add.argtypes = [ctypes.c_int, ctypes.c_int]
    lib.yuki_rust_smoke_add.restype = ctypes.c_int
    lib.yuki_rust_echo.argtypes = [ctypes.POINTER(ctypes.c_ubyte), ctypes.c_size_t]
    lib.yuki_rust_echo.restype = ctypes.c_void_p
    lib.yuki_rust_str_free.argtypes = [ctypes.c_void_p]
    lib.yuki_rust_str_free.restype = None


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
