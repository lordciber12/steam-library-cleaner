"""Quarantine (restorable move) and restore. There is deliberately no purge.

Nothing in this module permanently deletes user data. Items are *moved* into
``<library>/steamapps/.slc-quarantine/<batch>/`` together with a manifest.json
that records where each item came from.
"""

import datetime
import errno
import json
import os
import shutil
import sys

from . import __version__, safety
from .i18n import t

MANIFEST_NAME = "manifest.json"


class QuarantineResult(object):
    def __init__(self):
        self.batch_id = None
        self.moved = []      # (finding, stored_path)
        self.errors = []     # (path, message)
        self.locations = []  # batch directories used


class Batch(object):
    def __init__(self, batch_id, path, manifest):
        self.batch_id = batch_id
        self.path = path
        self.manifest = manifest

    @property
    def items(self):
        items = self.manifest.get("items", [])
        return items if isinstance(items, list) else []


def user_data_dir():
    if sys.platform.startswith("win"):
        base = os.environ.get("LOCALAPPDATA") or os.path.join(
            os.path.expanduser("~"), "AppData", "Local")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(
            os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "steam-library-cleaner", "quarantine")


def library_quarantine_dir(library):
    return os.path.join(library.steamapps, safety.QUARANTINE_DIRNAME)


def _write_manifest(batch_dir, manifest):
    tmp = os.path.join(batch_dir, MANIFEST_NAME + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)
        fh.flush()
        try:
            os.fsync(fh.fileno())
        except OSError:
            pass
    os.replace(tmp, os.path.join(batch_dir, MANIFEST_NAME))


def _make_batch_dir(parents, batch_id):
    """Create the first usable <parent>/<batch_id> directory."""
    last = None
    for parent in parents:
        try:
            os.makedirs(parent, exist_ok=True)
            name = batch_id
            n = 0
            while True:
                path = os.path.join(parent, name)
                try:
                    os.mkdir(path)
                    return path
                except FileExistsError:
                    n += 1
                    name = "%s-%d" % (batch_id, n)
        except OSError as exc:
            last = exc
    raise last if last else OSError("no quarantine location available")


def _move(src, dst):
    try:
        os.rename(src, dst)
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            raise
        # Different disk: copy then remove the source only after a full copy.
        shutil.move(src, dst)


def quarantine(findings, libraries, quarantine_dir=None, now=None):
    """Move findings into quarantine. Every path is validated first."""
    now = now or datetime.datetime.now()
    batch_id = now.strftime("%Y%m%d-%H%M%S")
    result = QuarantineResult()
    result.batch_id = batch_id
    by_lib = {}
    order = []
    for f in findings:
        by_lib.setdefault(f.library, []).append(f)
        if f.library not in order:
            order.append(f.library)
    lib_by_path = dict((l.path, l) for l in libraries)

    if quarantine_dir:
        try:
            safety.validate_quarantine_dir(quarantine_dir, libraries)
        except safety.UnsafePathError as exc:
            for f in findings:
                result.errors.append((f.path, t("err_unsafe", why=str(exc))))
            return result

    shared_dir = None
    for libpath in order:
        lib = lib_by_path.get(libpath)
        group = by_lib[libpath]
        if lib is None:
            for f in group:
                result.errors.append((f.path, t("err_unsafe", why="unknown library")))
            continue
        # Validate all targets before touching the filesystem.
        valid = []
        for f in group:
            try:
                safety.validate_target(f.path, libraries)
            except safety.UnsafePathError as exc:
                result.errors.append((f.path, t("err_unsafe", why=str(exc))))
                continue
            if not os.path.isdir(f.path):
                result.errors.append((f.path, t("err_not_dir")))
                continue
            valid.append(f)
        if not valid:
            continue
        try:
            if quarantine_dir:
                if shared_dir is None:
                    shared_dir = _make_batch_dir([quarantine_dir], batch_id)
                    result.locations.append(shared_dir)
                batch_dir = shared_dir
            else:
                batch_dir = _make_batch_dir(
                    [library_quarantine_dir(lib), user_data_dir()], batch_id)
                result.locations.append(batch_dir)
        except OSError as exc:
            for f in valid:
                result.errors.append((f.path, t("err_generic", err=str(exc))))
            continue
        manifest_path = os.path.join(batch_dir, MANIFEST_NAME)
        manifest = {"version": 1, "tool": "steam-library-cleaner",
                    "tool_version": __version__, "batch_id": batch_id,
                    "created": now.isoformat(), "items": []}
        if os.path.exists(manifest_path):
            try:
                with open(manifest_path, "r", encoding="utf-8") as fh:
                    manifest = json.load(fh)
            except (OSError, ValueError):
                pass
        items = manifest.setdefault("items", [])
        for f in valid:
            idx = len(items) + 1
            stored = "%03d_%s" % (idx, os.path.basename(f.path))
            item = {"original_path": f.path, "stored_name": stored,
                    "size_bytes": f.size_bytes, "kind": f.kind,
                    "appid": f.appid, "name": f.name, "library": lib.path,
                    "timestamp": now.isoformat(), "status": "pending"}
            items.append(item)
            try:
                _write_manifest(batch_dir, manifest)
                dst = os.path.join(batch_dir, stored)
                _move(f.path, dst)
                item["status"] = "moved"
                _write_manifest(batch_dir, manifest)
                result.moved.append((f, dst))
            except OSError as exc:
                item["status"] = "failed"
                try:
                    _write_manifest(batch_dir, manifest)
                except OSError:
                    pass
                result.errors.append((f.path, t("err_generic", err=str(exc))))
    return result


def _read_batch(batch_dir):
    try:
        with open(os.path.join(batch_dir, MANIFEST_NAME), "r", encoding="utf-8") as fh:
            manifest = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(manifest, dict):
        return None
    return Batch(os.path.basename(batch_dir.rstrip("\\/")), batch_dir, manifest)


def list_batches(libraries, quarantine_dir=None):
    """Find batches in every library, the user data dir and --quarantine-dir."""
    roots = []
    for lib in libraries:
        if not lib.missing:
            roots.append(library_quarantine_dir(lib))
    roots.append(user_data_dir())
    if quarantine_dir:
        roots.append(quarantine_dir)
    batches = []
    seen = set()
    for root in roots:
        key = os.path.normcase(os.path.realpath(root))
        if key in seen:
            continue
        seen.add(key)
        try:
            names = sorted(os.listdir(root))
        except OSError:
            continue
        for name in names:
            d = os.path.join(root, name)
            if os.path.isdir(d) and not os.path.islink(d):
                b = _read_batch(d)
                if b is not None:
                    batches.append(b)
    batches.sort(key=lambda b: (b.batch_id, b.path))
    return batches


def restore(batch, libraries, only=None):
    """Restore items of a batch. Never overwrites existing paths.

    ``only`` optionally restricts to stored names or appids (as strings).
    Returns (restored_paths, errors[(path, message)]).
    """
    restored, errors = [], []
    changed = False
    real_batch = os.path.realpath(batch.path)
    for item in batch.items:
        if not isinstance(item, dict) or item.get("status") != "moved":
            continue
        stored = item.get("stored_name")
        orig = item.get("original_path")
        if only and str(stored) not in only and str(item.get("appid")) not in only:
            continue
        label = orig if isinstance(orig, str) else str(orig)
        if (not isinstance(stored, str) or not stored
                or os.path.basename(stored) != stored or stored in (".", "..")
                or "/" in stored or "\\" in stored):
            errors.append((label, t("err_unsafe", why="invalid stored name")))
            continue
        src = os.path.join(batch.path, stored)
        if os.path.dirname(os.path.realpath(src)) != real_batch or os.path.islink(src):
            errors.append((label, t("err_unsafe", why="stored item escapes batch")))
            continue
        try:
            safety.validate_target(orig, libraries)
        except safety.UnsafePathError as exc:
            errors.append((label, t("err_unsafe", why=str(exc))))
            continue
        if os.path.lexists(orig):
            errors.append((label, t("err_exists")))
            continue
        if not os.path.isdir(src):
            errors.append((label, t("err_not_dir")))
            continue
        try:
            os.makedirs(os.path.dirname(orig), exist_ok=True)
            _move(src, orig)
        except OSError as exc:
            errors.append((label, t("err_generic", err=str(exc))))
            continue
        item["status"] = "restored"
        item["restored"] = datetime.datetime.now().isoformat()
        restored.append(orig)
        changed = True
    if changed:
        try:
            _write_manifest(batch.path, batch.manifest)
        except OSError:
            pass
    return restored, errors
