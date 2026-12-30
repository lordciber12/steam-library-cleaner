"""Detect Steam leftovers. Read-only: this module never modifies anything."""

import os

from .i18n import t
from . import safety

NON_STEAM_THRESHOLD = 2 ** 31

KIND_COMPATDATA = "orphan_compatdata"
KIND_SHADERCACHE = "orphan_shadercache"
KIND_COMMON = "leftover_common"
KIND_WORKSHOP = "orphan_workshop"
KIND_DOWNLOAD = "stale_download"
ALL_KINDS = (KIND_COMPATDATA, KIND_SHADERCACHE, KIND_COMMON, KIND_WORKSHOP, KIND_DOWNLOAD)

# Folders Steam itself keeps inside steamapps/common; never reported.
_COMMON_IGNORE = ("steamworks shared", "steam controller configs")


class Finding(object):
    def __init__(self, kind, appid, name, path, size_bytes, confidence, reason,
                 library, requires_force=False):
        self.kind = kind
        self.appid = appid
        self.name = name
        self.path = path
        self.size_bytes = size_bytes
        self.confidence = confidence
        self.reason = reason
        self.library = library
        self.requires_force = requires_force

    @property
    def non_steam(self):
        return self.appid is not None and self.appid >= NON_STEAM_THRESHOLD

    @property
    def selected_by_default(self):
        return (self.confidence in ("high", "medium") and not self.non_steam
                and not self.requires_force)

    def to_dict(self):
        return {
            "kind": self.kind,
            "appid": self.appid,
            "name": self.name,
            "path": self.path,
            "size_bytes": self.size_bytes,
            "confidence": self.confidence,
            "reason": self.reason,
            "library": self.library,
            "requires_force": self.requires_force,
            "selected_by_default": self.selected_by_default,
        }


class ScanResult(object):
    def __init__(self):
        self.libraries = []
        self.findings = []
        self.warnings = []
        self.info = []          # manifests pointing at missing folders
        self.missing_installdirs = []  # dicts, informational only


def dir_size(path):
    """Total size in bytes without following symlinks; tolerates errors."""
    total = 0
    stack = [path]
    while stack:
        cur = stack.pop()
        try:
            it = os.scandir(cur)
        except OSError:
            continue
        with it:
            while True:
                try:
                    entry = next(it)
                except StopIteration:
                    break
                except OSError:
                    break
                try:
                    st = entry.stat(follow_symlinks=False)
                    total += st.st_size
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                except OSError:
                    continue
    return total


def _list_dirs(path):
    """Sorted names of real (non-symlink-resolved) entries; [] on error."""
    try:
        return sorted(os.listdir(path))
    except OSError:
        return []


def scan(libraries):
    result = ScanResult()
    result.libraries = libraries
    present = [l for l in libraries if not l.missing]
    any_missing = any(l.missing for l in libraries)
    all_appids = set()
    for lib in present:
        all_appids.update(lib.manifests.keys())

    def add(finding):
        try:
            safety.validate_target(finding.path, present)
        except safety.UnsafePathError as exc:
            result.warnings.append(t("warn_skipped_unsafe", why=str(exc), path=finding.path))
            return
        result.findings.append(finding)

    def orphan_appid_scan(lib, rel, kind, base_conf, reason):
        root = os.path.join(lib.steamapps, *rel)
        for name in _list_dirs(root):
            if not name.isdigit():
                continue
            appid = int(name)
            if appid in all_appids:
                continue
            full = os.path.join(root, name)
            if not os.path.isdir(full) and not os.path.islink(full):
                continue
            conf = base_conf
            why = reason
            force = False
            if appid >= NON_STEAM_THRESHOLD:
                conf = "low"
                why += " (non-Steam shortcut id)"
            if any_missing:
                conf = "low"
                force = True
                why += " (some libraries are missing/unmounted)"
            add(Finding(kind, appid, "unknown", full, dir_size(full), conf, why,
                        lib.path, force))

    for lib in present:
        orphan_appid_scan(lib, ("compatdata",), KIND_COMPATDATA, "high",
                          "Proton prefix without any appmanifest in any library")
        orphan_appid_scan(lib, ("shadercache",), KIND_SHADERCACHE, "high",
                          "Shader cache without any appmanifest in any library")
        orphan_appid_scan(lib, ("workshop", "content"), KIND_WORKSHOP, "low",
                          "Workshop content without any appmanifest in any library")
        orphan_appid_scan(lib, ("downloading",), KIND_DOWNLOAD, "medium",
                          "Stale download without any appmanifest in any library")

        # Leftover game folders: per-library installdir references.
        common = os.path.join(lib.steamapps, "common")
        referenced = set(m.installdir.lower() for m in lib.manifests.values()
                         if m.installdir)
        for name in _list_dirs(common):
            full = os.path.join(common, name)
            if name.lower() in _COMMON_IGNORE or name.lower() in referenced:
                continue
            if not os.path.isdir(full):
                continue
            conf = "medium"
            force = False
            why = "Folder not referenced by any appmanifest installdir in this library"
            if lib.unreadable_manifests:
                conf = "low"
                force = True
                why += " (some manifests here could not be read)"
            add(Finding(KIND_COMMON, None, name, full, dir_size(full), conf, why,
                        lib.path, force))

        if lib.unreadable_manifests:
            result.warnings.append(t("warn_unreadable_manifest",
                                     n=lib.unreadable_manifests, path=lib.path))

        # Informational: manifests whose installdir is missing.
        seen_files = set()
        for m in lib.manifests.values():
            if not m.installdir or m.path in seen_files:
                continue
            seen_files.add(m.path)
            target = os.path.join(common, m.installdir)
            if not os.path.exists(target):
                result.missing_installdirs.append({
                    "appid": m.appid, "name": m.name or "unknown", "path": target})
                result.info.append(t("info_missing_installdir", appid=m.appid,
                                     name=m.name or "unknown", path=target))

    result.findings.sort(key=lambda f: (-f.size_bytes, f.path))
    return result
