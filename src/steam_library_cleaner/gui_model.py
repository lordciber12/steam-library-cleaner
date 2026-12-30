"""Headless controller for the GUI. Never imports tkinter.

All decisions (selection, totals, bar fractions, safety checks, quarantine
and restore) live here so they can be unit-tested without a display. The
actual filesystem work is delegated to the existing core modules; this module
adds no new way of touching files and never deletes anything.
"""

import threading

from . import i18n, quarantine as q, report, safety, scanner, steam

SORT_KEYS = ("size", "name", "kind", "confidence")
_CONF_RANK = {"high": 0, "medium": 1, "low": 2}


class SteamRunningError(Exception):
    """Raised when an action is refused because Steam is running."""


# ---------------------------------------------------------------- animation
def ease_out_cubic(x):
    """Easing: fast start, gentle stop. Input/output clamped to [0, 1]."""
    x = 0.0 if x < 0 else 1.0 if x > 1 else float(x)
    return 1.0 - (1.0 - x) ** 3


def count_up_value(start, end, elapsed, duration, easing=ease_out_cubic):
    """Value of a count-up animation ``elapsed`` seconds in (instant if duration<=0)."""
    if duration <= 0 or elapsed >= duration:
        return float(end)
    if elapsed <= 0:
        return float(start)
    return start + (end - start) * easing(elapsed / float(duration))


# ------------------------------------------------------------------ helpers
def display_name(finding):
    if finding.name and finding.name != "unknown":
        return finding.name
    if finding.appid is not None:
        return "AppID %d" % finding.appid
    return finding.name or "?"


class Plan(object):
    def __init__(self, items, skipped_force):
        self.items = items                # findings that would be moved
        self.skipped_force = skipped_force  # selected but need force

    @property
    def total_bytes(self):
        return report.total_bytes(self.items)


class GuiModel(object):
    def __init__(self, steam_root=None, extra_libraries=None, quarantine_dir=None):
        self.steam_root = steam_root
        self.extra_libraries = list(extra_libraries or [])
        self.quarantine_dir = quarantine_dir
        self.libraries = []
        self.findings = []
        self.warnings = []
        self.info = []
        self.selection = set()     # finding paths
        self.sort_key = "size"
        self.sort_reverse = False  # False = largest first for "size"
        self.scanning = False
        self._generation = 0
        self._lock = threading.Lock()

    # ---------------------------------------------------------- language
    @property
    def language(self):
        return i18n.get_language()

    def set_language(self, lang):
        i18n.set_language(lang)

    def toggle_language(self):
        self.set_language("es" if self.language == "en" else "en")
        return self.language

    def t(self, key, **kw):
        return i18n.t(key, **kw)

    # -------------------------------------------------------------- scan
    def _discover(self):
        roots = [self.steam_root] if self.steam_root else None
        return steam.find_libraries(roots, self.extra_libraries)

    def scan_sync(self):
        """Blocking scan. Returns the ScanResult (also stored on the model)."""
        libs, warnings = self._discover()
        if not libs:
            result = scanner.ScanResult()
            result.warnings = list(warnings) + [i18n.t("no_steam")]
        else:
            result = scanner.scan(libs)
            result.warnings = list(warnings) + result.warnings
        self._apply_result(result)
        return result

    def _apply_result(self, result):
        self.libraries = result.libraries
        self.findings = list(result.findings)
        self.warnings = list(result.warnings)
        self.info = list(result.info)
        self.selection = set(f.path for f in self.findings if f.selected_by_default)
        self._resort()

    def scan_async(self, on_done, on_error=None):
        """Scan in a daemon thread; callbacks run *in that thread*.

        A newer scan supersedes an older one (the older result is dropped).
        Returns the thread.
        """
        with self._lock:
            self._generation += 1
            gen = self._generation
            self.scanning = True

        def work():
            try:
                libs, warnings = self._discover()
                if libs:
                    result = scanner.scan(libs)
                else:
                    result = scanner.ScanResult()
                    warnings = list(warnings) + [i18n.t("no_steam")]
                result.warnings = list(warnings) + result.warnings
                err = None
            except Exception as exc:  # report to the UI instead of dying silently
                result, err = None, exc
            with self._lock:
                if gen != self._generation:
                    return  # superseded
                self.scanning = False
                if result is not None:
                    self._apply_result(result)
            if err is not None:
                if on_error:
                    on_error(err)
            else:
                on_done(result)

        th = threading.Thread(target=work, name="slc-scan", daemon=True)
        th.start()
        return th

    # --------------------------------------------------------- selection
    def is_selected(self, finding):
        return finding.path in self.selection

    def is_selectable(self, finding, force=False):
        return force or not finding.requires_force

    def set_selected(self, finding, value, force=False):
        if value and not self.is_selectable(finding, force):
            return False
        if value:
            self.selection.add(finding.path)
        else:
            self.selection.discard(finding.path)
        return True

    def toggle(self, finding, force=False):
        return self.set_selected(finding, not self.is_selected(finding), force)

    def select_default(self):
        self.selection = set(f.path for f in self.findings if f.selected_by_default)

    def select_none(self):
        self.selection = set()

    def select_all(self, force=False):
        self.selection = set(f.path for f in self.findings
                             if self.is_selectable(f, force))

    def drop_unselectable(self, force):
        """Called when force is switched off: forced items leave the selection."""
        if not force:
            keep = set(f.path for f in self.findings if not f.requires_force)
            self.selection &= keep

    @property
    def selected_findings(self):
        return [f for f in self.findings if f.path in self.selection]

    # ------------------------------------------------------------ totals
    @property
    def selected_bytes(self):
        return report.total_bytes(self.selected_findings)

    @property
    def reclaimable_bytes(self):
        """Default-recommended total (same figure the CLI reports)."""
        return report.total_bytes(self.findings, default_only=True)

    @property
    def total_bytes(self):
        return report.total_bytes(self.findings)

    def bar_fraction(self, finding):
        """Bar length in [0, 1] relative to the largest finding."""
        biggest = max([f.size_bytes for f in self.findings] or [0])
        if biggest <= 0:
            return 0.0
        return min(1.0, max(0.0, finding.size_bytes / float(biggest)))

    def bar_fractions(self):
        return [self.bar_fraction(f) for f in self.findings]

    # -------------------------------------------------------------- sort
    def sort(self, key="size", reverse=None):
        if key not in SORT_KEYS:
            raise ValueError("unknown sort key: %r" % (key,))
        if reverse is None:
            reverse = self.sort_reverse if key == self.sort_key else False
        self.sort_key, self.sort_reverse = key, bool(reverse)
        self._resort()

    def _resort(self):
        key, rev = self.sort_key, self.sort_reverse
        if key == "size":
            self.findings.sort(key=lambda f: (-f.size_bytes, f.path), reverse=rev)
        elif key == "name":
            self.findings.sort(key=lambda f: (display_name(f).lower(), f.path), reverse=rev)
        elif key == "kind":
            self.findings.sort(key=lambda f: (f.kind, -f.size_bytes, f.path), reverse=rev)
        else:
            self.findings.sort(key=lambda f: (_CONF_RANK.get(f.confidence, 9),
                                              -f.size_bytes, f.path), reverse=rev)

    # --------------------------------------------------------- quarantine
    def plan(self, force=False):
        """What would be moved. Items needing force are skipped without it."""
        chosen = self.selected_findings
        skipped = [f for f in chosen if f.requires_force and not force]
        items = [f for f in chosen if force or not f.requires_force]
        return Plan(items, skipped)

    def steam_state(self):
        """True (running), False (not running) or None (unknown)."""
        return safety.is_steam_running()

    def execute(self, force=False):
        """Move the plan into quarantine. Reversible; nothing is deleted.

        Raises SteamRunningError if Steam is running and ``force`` is false.
        Returns the core QuarantineResult (an empty one for an empty plan).
        """
        plan = self.plan(force)
        if not plan.items:
            return q.QuarantineResult()
        running = self.steam_state()
        if running and not force:
            raise SteamRunningError(i18n.t("refuse_steam_running"))
        res = q.quarantine(plan.items, self.libraries, quarantine_dir=self.quarantine_dir)
        moved = set(f.path for f, _ in res.moved)
        if moved:
            self.findings = [f for f in self.findings if f.path not in moved]
            self.selection -= moved
        return res

    # ------------------------------------------------------------ restore
    def batches(self):
        libs = self.libraries or self._discover()[0]
        out = []
        for b in reversed(q.list_batches(libs, self.quarantine_dir)):
            moved = [i for i in b.items if isinstance(i, dict) and i.get("status") == "moved"]
            size = sum(i["size_bytes"] for i in moved
                       if isinstance(i.get("size_bytes"), int))
            out.append({"batch": b, "id": b.batch_id, "path": b.path,
                        "pending": len(moved), "items": len(b.items), "bytes": size})
        return out

    def restore_batch(self, batch, force=False, only=None):
        """Restore a batch via the core module. Returns (restored, errors)."""
        running = self.steam_state()
        if running and not force:
            raise SteamRunningError(i18n.t("refuse_steam_running"))
        libs = self.libraries or self._discover()[0]
        return q.restore(batch, libs, only)


def size_parts(n):
    """Split a byte count into (number_text, unit) using binary units, e.g. ('12.34', 'GB')."""
    n = max(0.0, float(n))
    for unit, div in (("GB", 1024.0 ** 3), ("MB", 1024.0 ** 2), ("KB", 1024.0)):
        if n >= div:
            return "%.2f" % (n / div), unit
    return "%d" % int(n), "B"
