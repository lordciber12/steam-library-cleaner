"""Safety guards: path containment and Steam-running detection."""

import os
import subprocess
import sys

# Sub-folders of <library>/steamapps that may contain movable items. Each item
# must be a *direct child* of one of these folders.
ALLOWED_ROOTS = (
    ("compatdata",),
    ("shadercache",),
    ("common",),
    ("workshop", "content"),
    ("downloading",),
)

QUARANTINE_DIRNAME = ".slc-quarantine"


class UnsafePathError(Exception):
    """Raised when a path fails a safety check."""


def _has_dotdot(path):
    if os.sep == "\\":
        path = path.replace("\\", "/")
    return ".." in path.split("/")


def allowed_roots_for(library):
    """Yield (lexical_root, real_root) for each allowed root of a library."""
    base_real = os.path.realpath(os.path.join(library.path, "steamapps"))
    for rel in ALLOWED_ROOTS:
        yield os.path.join(base_real, *rel)


def validate_target(path, libraries):
    """Return the library owning ``path`` or raise UnsafePathError.

    ``path`` must be an absolute path that is a direct child of one of the
    allowed folders of a discovered library, must not be a symlink, must not
    contain '..' and must not escape the library through symlinks.
    """
    if not isinstance(path, str) or not path or "\0" in path:
        raise UnsafePathError("empty or invalid path")
    if not os.path.isabs(path):
        raise UnsafePathError("path is not absolute")
    if _has_dotdot(path):
        raise UnsafePathError("path contains '..'")
    if os.path.islink(path):
        raise UnsafePathError("path is a symlink")
    real = os.path.realpath(path)
    parent = os.path.dirname(real)
    for lib in libraries:
        if lib.missing:
            continue
        base_real = os.path.realpath(os.path.join(lib.path, "steamapps"))
        for rel in ALLOWED_ROOTS:
            root = os.path.join(base_real, *rel)
            if os.path.normcase(parent) != os.path.normcase(root):
                continue
            # The allowed root itself must not be redirected by a symlink.
            if os.path.normcase(os.path.realpath(root)) != os.path.normcase(root):
                raise UnsafePathError("allowed folder is a symlink")
            if os.path.basename(real) in ("", ".", ".."):
                raise UnsafePathError("invalid item name")
            return lib
    raise UnsafePathError("path is not inside an allowed Steam library folder")


def validate_quarantine_dir(qdir, libraries):
    """The quarantine location must not live inside a movable area."""
    real = os.path.normcase(os.path.realpath(qdir))
    for lib in libraries:
        if lib.missing:
            continue
        for root in allowed_roots_for(lib):
            r = os.path.normcase(root)
            if real == r or real.startswith(r + os.sep):
                raise UnsafePathError("quarantine directory is inside a library data folder")


_STEAM_PROCS = ("steam", "steamwebhelper", "steam.exe", "steamwebhelper.exe")


def is_steam_running():
    """True/False if detectable, None if unknown."""
    try:
        if sys.platform.startswith("win"):
            out = subprocess.check_output(
                ["tasklist", "/FI", "IMAGENAME eq steam.exe", "/NH", "/FO", "CSV"],
                stderr=subprocess.DEVNULL, universal_newlines=True, timeout=20)
            return "steam.exe" in out.lower()
        if not os.path.isdir("/proc"):
            return None
        for entry in os.listdir("/proc"):
            if not entry.isdigit():
                continue
            try:
                with open("/proc/%s/comm" % entry, "r") as fh:
                    comm = fh.read().strip().lower()
            except (OSError, ValueError):
                continue
            if comm in _STEAM_PROCS:
                return True
        return False
    except Exception:
        return None
