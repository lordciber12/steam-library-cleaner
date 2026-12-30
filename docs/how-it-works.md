# How it works

1. **Discovery** (`steam.py`): Steam roots come from `--steam-root` or the platform defaults (Windows registry `HKCU\Software\Valve\Steam\SteamPath` then `C:\Program Files (x86)\Steam`; Linux `~/.steam/steam`, `~/.local/share/Steam`, Flatpak, Snap). `steamapps/libraryfolders.vdf` lists the libraries (new and legacy formats); `--library` adds more. Libraries are de-duplicated by resolved real path. A listed library without a `steamapps` folder is reported as missing/unmounted.
2. **Parsing** (`vdf.py`): own tolerant parser (quotes, escapes, nesting, `//` comments, BOM, CRLF). It never raises; malformed input yields a partial result. Each `appmanifest_<id>.acf` gives `name` and `installdir`; the appid from the file name always counts as "installed", even if the file is unreadable.
3. **Detection** (`scanner.py`, read-only):

| Kind | Where | Orphan when | Confidence |
|---|---|---|---|
| `orphan_compatdata` | `steamapps/compatdata/<appid>` | no manifest in any library | high |
| `orphan_shadercache` | `steamapps/shadercache/<appid>` | no manifest in any library | high |
| `leftover_common` | `steamapps/common/<dir>` | no manifest of **that** library has this `installdir` | medium |
| `orphan_workshop` | `steamapps/workshop/content/<appid>` | no manifest in any library | low |
| `stale_download` | `steamapps/downloading/<appid>` | no manifest in any library | medium |

   Downgrades to **low** (and excluded from the default selection): appids ≥ 2³¹ (non-Steam shortcuts). Findings that need `--force`: orphans when any library is missing/unmounted, and leftover folders in a library with unreadable manifests. `Steamworks Shared` is never reported. Manifests whose `installdir` does not exist are listed as information only.
   For `leftover_common` the `name` field is the folder name (there is no manifest to take a name from); for other orphans it is `unknown`.
4. **Quarantine** (`quarantine.py`): each target is validated by `safety.validate_target`, then moved with `os.rename` into `<library>/steamapps/.slc-quarantine/<YYYYmmdd-HHMMSS>/<NNN>_<name>`; `manifest.json` records the item (status `pending` → `moved`). If the library quarantine folder cannot be created, the user data directory is used; `--quarantine-dir` overrides. The quarantine folder is not scanned.
5. **Restore**: reads `manifest.json`, re-validates the original path and stored name, refuses to overwrite anything, moves the item back and marks it `restored`.
6. **Safety** (`safety.py`): targets must be direct children of an allowed folder of a discovered library, with no `..`, no symlink at the target, and allowed folders must not be symlinks redirecting elsewhere (a symlinked `compatdata` folder is refused as a conservative choice). Steam-running detection: `tasklist` on Windows, `/proc/*/comm` on Linux; unknown → warning.
7. **Output** (`report.py`): table (sorted by size descending), `--json`, `--csv`, optional `--output FILE`. Messages in English/Spanish (`i18n.py`).

There is no purge command by design: the tool never deletes your data permanently.

## Branding assets (not part of the runtime)
- `assets/logo.svg`, `assets/logo-dark.svg`, `assets/banner.svg`: hand-written original SVG.
- `scripts/make_assets.py` rasterises the same design into `assets/icon.png` (zlib/struct, no image libraries). `gui.py` uses it as the window icon if the file exists next to the source tree; otherwise nothing changes.
- `scripts/make_mockups.py` draws illustrative SVG mockups into `docs/images/` from invented data, reusing the palette and strings of `gui.py`/`i18n.py`. They are not screenshots. `tests/test_branding.py` checks that the committed files match what the scripts generate.
