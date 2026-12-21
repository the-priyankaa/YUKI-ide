"""Application operations shared by the CLI and the Settings overlay.

Stdlib only.  ``update`` checks the latest GitHub release without changing
anything on disk; ``uninstall`` removes only YUKI launchers this project
owns, plus a standalone release binary.  User files and settings are never
touched.
"""

from __future__ import annotations

import json
import os
import urllib.request

from . import install
from .version import VERSION

RELEASES_API = (
    "https://api.github.com/repos/the-priyankaa/YUKI-ide/releases/latest"
)
INSTALL_CMD = (
    "curl -fsSL https://raw.githubusercontent.com/the-priyankaa/YUKI-ide/"
    "main/install.sh | bash"
)


def standalone_bin() -> str:
    """Path of the user-local standalone launcher (same as the CLI used)."""
    return os.path.join(install.get_bin_dir(), "yuki")


def uninstall() -> tuple[bool, str]:
    """Remove owned launchers and any standalone binary; keep user data."""
    root = install.get_project_root()
    bin_dir = install.get_bin_dir()
    removed, _kept = install.remove_links(root, bin_dir)
    notes = [f"removed {path}" for path in removed]
    standalone = os.path.join(bin_dir, "yuki")
    if os.path.isfile(standalone) and not os.path.islink(standalone):
        try:
            os.remove(standalone)
        except OSError as exc:
            return False, f"Uninstall failed: {exc}"
        notes.append(f"removed {standalone}")
    if not notes:
        return True, "Nothing to uninstall: no YUKI launcher found."
    return True, "; ".join(notes)


def _latest_version(timeout: float = 3.0, opener=None) -> str | None:
    opener = opener or urllib.request.urlopen
    try:
        with opener(RELEASES_API, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError):
        return None
    return str(data.get("tag_name", "")).lstrip("v") or None


def update(timeout: float = 3.0, opener=None) -> tuple[bool, str]:
    """Report whether a newer release exists and how to install it."""
    latest = _latest_version(timeout, opener)
    if latest is None:
        return True, (
            f"YUKI {VERSION}: update check unavailable. "
            f"Update with: {INSTALL_CMD}"
        )
    if latest == VERSION:
        return True, f"YUKI {VERSION} is up to date."
    return True, (
        f"YUKI {VERSION} -> {latest} available. "
        f"Update with: {INSTALL_CMD}"
    )
