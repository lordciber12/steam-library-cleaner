"""Steam installation and library discovery.

Only two kinds of Steam files are ever read: ``steamapps/libraryfolders.vdf``
and ``steamapps/appmanifest_*.acf``. Credentials, config.vdf, loginusers.vdf,
ssfn* and userdata/ are never opened.
"""

import os
import re
import sys

from . import vdf
from .i18n import t

_MANIFEST_RE = re.compile(r"^appmanifest_(\d+)\.acf$", re.IGNORECASE)


class Manifest(object):
    def __init__(self, appid, name, installdir, path, readable=True):
        self.appid = appid
        self.name = name
        self.installdir = installdir
        self.path = path
        self.readable = readable


class Library(object):
    def __init__(self, path, source="vdf"):
        self.path = path
        self.source = source
        self.manifests = {}
        self.unreadable_manifests = 0

    @property
    def steamapps(self):
        return os.path.join(self.path, "steamapps")

    @property
    def missing(self):
        return not os.path.isdir(self.steamapps)

    def real_key(self):
        return os.path.normcase(os.path.realpath(self.path))


def candidate_roots():
    """Default Steam root directories for this platform (may not exist)."""
    roots = []
    if sys.platform.startswith("win"):
        try:
            import winreg  # guarded: only exists on Windows
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
            try:
                value, _ = winreg.QueryValueEx(key, "SteamPath")
            finally:
                winreg.CloseKey(key)
            if value:
                roots.append(os.path.normpath(value))
        except Exception:
            pass
        roots.append(r"C:\Program Files (x86)\Steam")
    else:
        home = os.path.expanduser("~")
        roots += [
            os.path.join(home, ".steam", "steam"),
            os.path.join(home, ".local", "share", "Steam"),
            os.path.join(home, ".var", "app", "com.valvesoftware.Steam",
                         ".local", "share", "Steam"),
            os.path.join(home, "snap", "steam", "common", ".local", "share", "Steam"),
        ]
    return roots


def parse_library_folders(path):
    """Return the list of library paths in a libraryfolders.vdf (may be empty)."""
    data, _ok = vdf.load_file(path)
    top = vdf.get_ci(data, "libraryfolders")
    if not isinstance(top, dict):
        return []
    out = []
    for key, val in top.items():
        if not (isinstance(key, str) and key.isdigit()):
            continue
        if isinstance(val, dict):
            p = vdf.get_ci(val, "path")
        else:
            p = val  # legacy format: "1" "D:\\Games\\Steam"
        if isinstance(p, str) and p.strip():
            out.append(p)
    return out


def load_manifests(library):
    """Populate library.manifests from appmanifest_*.acf files."""
    library.manifests = {}
    library.unreadable_manifests = 0
    try:
        names = sorted(os.listdir(library.steamapps))
    except OSError:
        return
    for fname in names:
        m = _MANIFEST_RE.match(fname)
        if not m:
            continue
        file_appid = int(m.group(1))
        full = os.path.join(library.steamapps, fname)
        data, ok = vdf.load_file(full)
        state = vdf.get_ci(data, "AppState")
        if not isinstance(state, dict):
            state = {}
        name = vdf.get_ci(state, "name")
        installdir = vdf.get_ci(state, "installdir")
        if not isinstance(name, str) or not name:
            name = None
        if not isinstance(installdir, str) or not installdir:
            installdir = None
        readable = bool(ok and installdir)
        if not readable:
            library.unreadable_manifests += 1
        mf = Manifest(file_appid, name, installdir, full, readable)
        library.manifests[file_appid] = mf
        inner = vdf.get_ci(state, "appid")
        if isinstance(inner, str) and inner.isdigit() and int(inner) != file_appid:
            library.manifests[int(inner)] = Manifest(
                int(inner), name, installdir, full, readable)


def find_libraries(steam_roots=None, extra_libraries=None):
    """Discover all libraries. Returns (libraries, warnings)."""
    warnings = []
    libs = []
    seen = {}

    def add(path, source):
        if not path:
            return
        path = os.path.normpath(os.path.expanduser(path))
        key = os.path.normcase(os.path.realpath(path))
        if key in seen:
            return
        lib = Library(path, source)
        seen[key] = lib
        libs.append(lib)

    if steam_roots is None:
        roots = [r for r in candidate_roots() if os.path.isdir(os.path.join(r, "steamapps"))]
    else:
        roots = list(steam_roots)
    for root in roots:
        if not os.path.isdir(os.path.join(root, "steamapps")):
            warnings.append(t("warn_not_library", path=root))
            continue
        add(root, "root")
        vdf_path = os.path.join(root, "steamapps", "libraryfolders.vdf")
        for p in parse_library_folders(vdf_path):
            add(p, "vdf")
    for p in extra_libraries or []:
        before = len(libs)
        add(p, "cli")
        if len(libs) > before and libs[-1].missing:
            warnings.append(t("warn_not_library", path=p))
            libs.pop()
            seen.pop(os.path.normcase(os.path.realpath(os.path.normpath(os.path.expanduser(p)))), None)

    for lib in libs:
        if lib.missing:
            warnings.append(t("warn_missing_library", path=lib.path))
        else:
            load_manifests(lib)
    return libs, warnings
