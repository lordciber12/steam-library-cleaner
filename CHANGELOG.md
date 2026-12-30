# Changelog

## 0.2.0 — unreleased
GUI (part 2a). Built on the 0.1.0 core; no change to detection, quarantine or safety rules.
- `gui_model.py`: headless controller (no tkinter): background scan with callbacks, selection (low confidence unchecked by default), totals, bar fractions, sorting, quarantine plan/execute and restore through the existing modules, EN/ES toggle, `ease_out_cubic` and count-up helpers.
- `gui.py`: tkinter + ttk only, dark gaming theme, Canvas-drawn widgets (hero card with animated GB count-up, per-kind icons, ease-out GB bars, confidence badges, hover, scanning indicator), confirmation dialog (reversible, nothing deleted), Restore tab. Animations via `after()`, cancellable, disabled with `--no-animations` or `SLC_NO_ANIMATIONS=1`.
- Entry points: `steam-library-cleaner --gui`, `slc-gui`, `python -m steam_library_cleaner.gui`. Clear message when tkinter is missing.
- New `gui_*` messages in English and Spanish.
- Tests: headless model tests, simulated-missing-tkinter test, window smoke test (skipped with a message when no display; run here under Xvfb).
- Not verified on real Windows or with real Steam. Logo/screenshots/mockups are deferred to a later run.
- Version string is still 0.1.0 in `pyproject.toml`/`__init__.py` (bump at release time).

## 0.1.0 — unreleased
Initial CORE + CLI release (no GUI).
- VDF/ACF parser, Steam/library discovery (Windows registry + Linux/Flatpak/Snap paths).
- Detection: orphan compatdata, orphan shadercache, leftover `common` folders, orphan workshop content, stale downloads.
- Quarantine with `manifest.json`, restore, list-quarantine. No purge command (by design).
- Safety guards: path containment, symlink-escape rejection, Steam-running check, `--force` for missing libraries.
- Table / JSON / CSV output; English and Spanish messages.
- Zipapp builder, CI template (`ci/github-workflows/tests.yml`, not run), stdlib `unittest` suite.
