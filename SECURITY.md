# Security

## Data the tool reads
Only `<library>/steamapps/libraryfolders.vdf` and `<library>/steamapps/appmanifest_*.acf`, plus directory listings and file sizes inside `compatdata`, `shadercache`, `common`, `workshop/content` and `downloading`.

It **never** opens `config.vdf`, `loginusers.vdf`, `ssfn*` files or `userdata/`, and never reads credentials or personal data. (On Windows it also reads the `SteamPath` registry value to locate Steam, and runs `tasklist` to detect Steam; on Linux it lists `/proc/*/comm`.)

## Network and telemetry
None. The tool does not import or use any networking module and sends nothing anywhere.

## Changes to your disk
Default is report-only. The only mutating action is moving items to a quarantine folder with a manifest, after `--apply` and a y/N confirmation (or `--yes`), and never while Steam is running (unless `--force`). There is no purge/delete command. Restoring refuses to overwrite existing paths. Paths are validated (realpath containment, no symlinks, no `..`) on scan, quarantine and restore.

## Limitations
Tested only on synthetic trees on Linux; see the README. Cross-disk quarantine (user-data fallback) uses copy-then-remove, as `shutil.move` does.

## Reporting a vulnerability
Please open a GitHub issue on the repository, or contact the owner privately through the profile contact options. Do not include personal data in reports.
