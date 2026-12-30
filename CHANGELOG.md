# Changelog

## Unreleased / docs
- README: replaced the donation placeholder with a bilingual (ES/EN) optional Support section with a PayPal donate button; Ko-fi and GitHub Sponsors are listed as "coming soon" without links. No code changes.
- README: centered logo and bilingual (EN/ES) one-line pitch under the banner; real shields.io badges (license, Python, platform, price, dependencies, status, latest release incl. pre-releases, stars) replacing the plain-text badge row; no CI/build/coverage badges.
- README: prominent Download / Descargar button (links to the latest release page), quick-install line, "Why you will like it" bullets, star-the-repo line with pointers to ROADMAP.md and issues, and a short bilingual Download section (3 steps; one-command build for the single-file `.pyz`). All existing honesty caveats and technical content are unchanged. Donation placeholder sections are unchanged (no donation links added).
- `assets/social-preview.svg` (1280x640): hand-written dark social card using the original logo. No PNG was rendered (no SVG renderer in the authoring sandbox); GitHub's social-preview upload needs a PNG/JPG, so export one before uploading.
- No code changes and no version bump. No real screenshots were added; the images remain labelled illustrative mockups.

## 0.2.0 — unreleased (part 2b: branding and README visuals)
- Original branding (no Valve/Steam artwork or trademarks): `assets/logo.svg` (light backgrounds), `assets/logo-dark.svg` (dark backgrounds), `assets/banner.svg` (EN/ES). Plain SVG, system font stack, no external fonts or images.
- `scripts/make_mockups.py` (stdlib only, deterministic) generates illustrative SVG mockups in `docs/images/` (main screen, quarantine confirmation, Restore tab; English and Spanish). They reuse the GUI palette, icon shapes and i18n labels, use invented example data and are labelled "illustrative mockup, not a real screenshot". They are NOT screenshots.
- `scripts/make_assets.py` (stdlib only: zlib/struct) generates `assets/icon.png` (256x256 RGBA) from simple shapes.
- `gui.py`: the window uses `assets/icon.png` when it exists (source checkout) and silently keeps the default icon otherwise (`find_icon`, `apply_window_icon`).
- README rewritten: banner, plain-text badges, visual tour, Spanish first then English, safety model, honest limitations, unofficial / not affiliated with Valve.
- Tests: `tests/test_branding.py` (SVGs parse and are self-contained, generators deterministic and in sync with committed files, PNG signature/CRC/size, icon fallback, README image links).
- No real GUI screenshot: the sandbox has Xvfb but no `tkinter` and no `xauth` (so `xvfb-run` fails), and no screenshot tool, so the GUI could not be started or captured there; the GUI window-icon code path with a real Tk is therefore untested. The visual look of the SVGs was not checked in a renderer either (none installed).

## 0.2.0 — unreleased (part 2a: GUI)
GUI (part 2a). Built on the 0.1.0 core; no change to detection, quarantine or safety rules.
- `gui_model.py`: headless controller (no tkinter): background scan with callbacks, selection (low confidence unchecked by default), totals, bar fractions, sorting, quarantine plan/execute and restore through the existing modules, EN/ES toggle, `ease_out_cubic` and count-up helpers.
- `gui.py`: tkinter + ttk only, dark gaming theme, Canvas-drawn widgets (hero card with animated GB count-up, per-kind icons, ease-out GB bars, confidence badges, hover, scanning indicator), confirmation dialog (reversible, nothing deleted), Restore tab. Animations via `after()`, cancellable, disabled with `--no-animations` or `SLC_NO_ANIMATIONS=1`.
- Entry points: `steam-library-cleaner --gui`, `slc-gui`, `python -m steam_library_cleaner.gui`. Clear message when tkinter is missing.
- New `gui_*` messages in English and Spanish.
- Tests: headless model tests, simulated-missing-tkinter test, window smoke test (skipped with a message when no display; run here under Xvfb).
- Not verified on real Windows or with real Steam. Logo and mockups: see part 2b above.
- Version string is still 0.1.0 in `pyproject.toml`/`__init__.py` (bump at release time).

## 0.1.0 — unreleased
Initial CORE + CLI release (no GUI).
- VDF/ACF parser, Steam/library discovery (Windows registry + Linux/Flatpak/Snap paths).
- Detection: orphan compatdata, orphan shadercache, leftover `common` folders, orphan workshop content, stale downloads.
- Quarantine with `manifest.json`, restore, list-quarantine. No purge command (by design).
- Safety guards: path containment, symlink-escape rejection, Steam-running check, `--force` for missing libraries.
- Table / JSON / CSV output; English and Spanish messages.
- Zipapp builder, CI template (`ci/github-workflows/tests.yml`, not run), stdlib `unittest` suite.
