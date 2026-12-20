"""Optional Rust acceleration (ctypes). Pure-Python fallback when unavailable."""
from .loader import RustCore, get_rust_core, rust_enabled

__all__ = ["RustCore", "get_rust_core", "rust_enabled"]
