"""User-local application operations shared by Settings and the CLI."""

from __future__ import annotations

import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import platform
import re
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request

from . import install
from .version import VERSION

REPO = "the-priyankaa/YUKI-ide"
RELEASES_API = f"https://api.github.com/repos/{REPO}/releases/latest"
MAX_SIZE = 128 * 1024 * 1024


def standalone_bin() -> str:
    return os.path.join(install.get_bin_dir(), "yuki")


def _owned_launchers(target):
    """Identify the installed checkout even when running a different one."""
    if target.is_symlink():
        launcher = target.resolve()
        root = launcher.parents[2] if len(launcher.parents) >= 3 else None
        if (root is None or launcher != root / ".venv/bin/yuki"
                or not (root / "src/stdedit/appops.py").is_file()
                or not launcher.is_file()):
            raise ValueError("Unrecognized YUKI link; left unchanged")
        with launcher.open("rb") as stream:
            if b"from stdedit.main import main" not in stream.read(4096):
                raise ValueError("Unrecognized launcher; left unchanged")
    elif target.exists():
        if not (getattr(sys, "frozen", False) and target.is_file()
                and target.samefile(sys.executable)):
            raise ValueError("Cannot verify ~/.local/bin/yuki; left unchanged")
        launcher = target
    else:
        return []

    paths = [target]
    for name in install.LAUNCHER_NAMES:
        alias = target.with_name(name)
        expected = launcher.with_name(name) if target.is_symlink() else target
        if alias != target and alias.is_symlink() and alias.resolve() in (expected, launcher):
            paths.append(alias)
    return paths


def uninstall() -> tuple[bool, str]:
    try:
        paths = _owned_launchers(Path(standalone_bin()))
        if not paths:
            return True, "Nothing to uninstall: no local YUKI launcher."
        for path in reversed(paths):
            os.remove(path)
    except (OSError, RuntimeError, ValueError) as exc:
        return False, f"Uninstall failed: {exc}"
    return True, "YUKI uninstalled. Files and settings kept. You can quit now."


def _download(opener, url, timeout, limit):
    with opener(url, timeout=timeout) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Release download exceeds size limit")
    return data


def _install(target, paths, data):
    # Stage beside the launcher. Never extract paths or links from the archive.
    with tempfile.TemporaryDirectory(dir=target.parent) as directory:
        staged = Path(directory) / "yuki"
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
            member = archive.next()
            if not (member and member.name == "yuki" and member.isfile()
                    and 0 < member.size <= MAX_SIZE):
                raise ValueError("Invalid YUKI release archive")
            with archive.extractfile(member) as binary:
                staged.write_bytes(binary.read())
        staged.chmod(0o755)
        if _owned_launchers(target) != paths:
            raise ValueError("Installation changed during download")
        for alias in paths[1:]:
            link = staged.with_name(alias.name)
            link.symlink_to("yuki")
            os.replace(link, alias)
        os.replace(staged, target)


def update(timeout=5.0, opener=None, *, confirm=None, progress=None):
    """Check the stable release. Only explicit confirmation permits installation."""
    opener = opener or urllib.request.urlopen
    try:
        release = json.loads(_download(opener, RELEASES_API, timeout, 1024 * 1024))
        tag = release.get("tag_name") if isinstance(release, dict) else None
        if not isinstance(tag, str) or not re.fullmatch(r"v?[0-9]{1,9}(?:\.[0-9]{1,9}){2}", tag):
            raise ValueError("Invalid release version")
        latest = tag.lstrip("v")
        if tuple(map(int, latest.split("."))) <= tuple(map(int, VERSION.split("."))):
            return True, f"YUKI {VERSION} is up to date."
        if confirm is None:
            return True, f"YUKI {latest} available."
        target = Path(standalone_bin())
        paths = _owned_launchers(target)
        if not paths:
            return False, "No local YUKI launcher. Install YUKI first."
        system = {"Linux": "linux", "Darwin": "macos"}.get(platform.system())
        arch = platform.machine().lower()
        if not system or arch not in ("x86_64", "arm64", "aarch64"):
            return False, "No compatible release for this platform."
        if arch == "aarch64":
            arch = "arm64"
        name = f"yuki-{system}-{arch}.tar.gz"
        base = f"https://github.com/{REPO}/releases/download/{tag}/"
        if not confirm(f"Replace local YUKI launcher with {latest} binary? (y/N)"):
            return True, "Update cancelled"
        if progress:
            progress(f"Downloading and verifying YUKI {latest}...")
        sums = _download(opener, base + "SHA256SUMS", timeout, 65536).decode()
        hashes = [parts[0] for line in sums.splitlines()
                  if len(parts := line.split()) == 2 and parts[1] == name]
        if len(hashes) != 1 or not re.fullmatch("[0-9a-fA-F]{64}", hashes[0]):
            raise ValueError(f"No valid checksum for {name}")
        data = _download(opener, base + name, 30, MAX_SIZE)
        if hashlib.sha256(data).hexdigest() != hashes[0].lower():
            raise ValueError("Release checksum mismatch")
        _install(target, paths, data)
    except urllib.error.HTTPError as exc:
        exc.close()
        if exc.code == 404 and exc.url == RELEASES_API:
            return False, "No published release found on GitHub (404)."
        return False, f"Update failed: HTTP {exc.code} {exc.reason}"
    except (OSError, ValueError, RuntimeError, EOFError, tarfile.TarError,
            http.client.HTTPException) as exc:
        return False, f"Update failed: {exc}"
    return True, f"Installed YUKI {latest}. Restart YUKI to use it."
