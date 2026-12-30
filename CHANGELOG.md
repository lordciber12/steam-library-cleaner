# Changelog

## 0.1.0 — unreleased
Initial CORE + CLI release (no GUI).
- VDF/ACF parser, Steam/library discovery (Windows registry + Linux/Flatpak/Snap paths).
- Detection: orphan compatdata, orphan shadercache, leftover `common` folders, orphan workshop content, stale downloads.
- Quarantine with `manifest.json`, restore, list-quarantine. No purge command (by design).
- Safety guards: path containment, symlink-escape rejection, Steam-running check, `--force` for missing libraries.
- Table / JSON / CSV output; English and Spanish messages.
- Zipapp builder, CI template (`ci/github-workflows/tests.yml`, not run), stdlib `unittest` suite.
