# Steam Library Cleaner

[Español](#español) · [English](#english)

> **Estado / Status:** v0.1.0 — CORE + CLI. Probado solo con árboles sintéticos en un sandbox Linux; **no** probado en Windows real ni con Steam/Proton reales; el CI no se ha ejecutado. / Tested only on synthetic trees in a Linux sandbox; **not** on real Windows, **not** with real Steam/Proton; CI has not run.

---

## Español

### El problema
Steam nunca borra algunos restos: prefijos de Proton (`compatdata`) de juegos desinstalados, cachés de shaders, carpetas de juegos que quedaron en `steamapps/common`, contenido de Workshop huérfano y descargas a medias. Con los años ocupan decenas de GB, repartidos en varios discos.

Esta herramienta, **gratuita y de código abierto (MIT)**, los encuentra y los mueve a una **cuarentena restaurable**. Solo usa la biblioteca estándar de Python (3.8+), no tiene telemetría y no usa la red.

### Instalación
```bash
# con pip desde GitHub
pip install git+https://github.com/lordciber12/steam-library-cleaner.git
# o sin instalar, desde un clon del repositorio
PYTHONPATH=src python -m steam_library_cleaner --help
# o un único archivo ejecutable
python scripts/build_zipapp.py && python dist/steam-library-cleaner.pyz --version
```
Comandos instalados: `steam-library-cleaner`, `slc` y `slc-gui`.

### Uso
```bash
slc                                  # = slc scan (solo informe, no cambia nada)
slc scan --json --output informe.json
slc scan --csv  --output informe.csv
slc quarantine                       # muestra el plan (simulación)
slc quarantine --apply               # pregunta y/N y mueve a la cuarentena
slc quarantine --apply --yes         # sin pregunta (Steam debe estar cerrado)
slc list-quarantine
slc restore                          # lista lotes
slc restore --batch 20260101-120000  # restaura un lote completo
slc restore --batch ID --item 12345  # restaura un solo elemento (appid o nombre guardado)
```
Opciones comunes: `--library RUTA` (repetible), `--steam-root RUTA`, `--lang es|en` (por defecto según el idioma del sistema). Opciones de `quarantine`: `--kind`, `--appid`, `--include-low`, `--force`, `--quarantine-dir`.

Códigos de salida: 0 correcto, 1 error, 2 uso incorrecto, 3 rechazado (Steam en ejecución, sin confirmación).

### Modelo de seguridad
- Por defecto **solo informa** (dry-run). `quarantine` sin `--apply` solo imprime el plan.
- **Nunca borra de forma permanente.** La única acción es *mover* a `<biblioteca>/steamapps/.slc-quarantine/<fecha-hora>/` (mismo disco; si no es posible, el directorio de datos del usuario; o `--quarantine-dir`), con un `manifest.json` (ruta original, tamaño, tipo, appid, fecha) para poder restaurar todo. **No existe un comando de purga a propósito**: si quieres liberar el espacio definitivamente, borra tú mismo la carpeta de cuarentena cuando estés seguro.
- `--apply` exige confirmación interactiva `y/N` salvo `--yes`.
- Se niega a actuar si Steam está en ejecución (salvo `--force`).
- Solo acepta rutas **estrictamente dentro** de `steamapps/{compatdata,shadercache,common,workshop/content,downloading}` de una biblioteca descubierta, como hijo directo; rechaza `..`, enlaces simbólicos, la raíz de la biblioteca y cualquier ruta fuera. Esto se valida en el escaneo, en la cuarentena y al restaurar (incluso con un manifest manipulado).
- Los tamaños no siguen enlaces simbólicos y toleran errores de permisos.
- Si una biblioteca de `libraryfolders.vdf` no existe o no está montada, se avisa y los hallazgos huérfanos bajan a confianza baja y requieren `--force`.
- Ids ≥ 2³¹ (accesos directos de no-Steam) → confianza baja y fuera de la selección por defecto. Contenido de Workshop → confianza baja.
- **Datos personales:** solo se leen `libraryfolders.vdf` y `appmanifest_*.acf`. Nunca `config.vdf`, `loginusers.vdf`, `ssfn*` ni `userdata/`. Sin red ni telemetría. Ver [SECURITY.md](SECURITY.md).

### Lo que NO hace
No borra definitivamente, no desinstala juegos, no toca partidas guardadas/`userdata`, no lee credenciales, no usa la red, no modifica manifiestos de Steam, la interfaz gráfica es nueva y está poco probada (ver «GUI»).

### Preguntas frecuentes
- **¿Puedo perder partidas guardadas?** Los prefijos de Proton (`compatdata`) de juegos desinstalados pueden contener partidas guardadas locales de ese juego. Por eso es cuarentena y no borrado: revisa el informe y restaura si hace falta. Las partidas de Steam Cloud no se tocan.
- **¿Por qué una carpeta aparece como «sobrante» si es un juego mío?** Una carpeta en `common` que ningún `appmanifest` referencia (p. ej. copiada a mano). Confianza media: revísala.
- **¿Y si el manifiesto apunta a una carpeta que no existe?** Solo se informa; nunca se mueve nada.
- **¿Funciona con Flatpak/Snap?** Busca en las rutas habituales de Linux (incluidas Flatpak y Snap); usa `--steam-root` si la tuya es distinta.

### GUI
Interfaz gráfica oscura (solo `tkinter`, sin dependencias, sin imágenes, sin red): tarjeta con el total recuperable en GB (contador animado), una fila por hallazgo con icono, barra de GB relativa al mayor, insignia de confianza y casilla; botones *Escanear* y *Mover selección a cuarentena* (con un diálogo que dice que es reversible y que no se borra nada), pestaña *Restaurar* y botón EN/ES.
```bash
slc --gui                 # o: steam-library-cleaner --gui
slc-gui                   # comando instalado
python -m steam_library_cleaner.gui
slc-gui --no-animations   # o SLC_NO_ANIMATIONS=1
```
Acepta `--steam-root`, `--library`, `--quarantine-dir` y `--lang`. Las casillas de confianza baja empiezan **desmarcadas**; los hallazgos que requieren `--force` quedan bloqueados salvo que marques «Forzar». Mismas reglas de seguridad que la CLI: solo cuarentena (nunca borra), validación de rutas y rechazo si Steam está en ejecución (salvo «Forzar»). Si falta `tkinter` (en Debian/Ubuntu: paquete `python3-tk`) se muestra un mensaje claro y la CLI sigue funcionando.
**Límites honestos:** la GUI **no** se ha verificado en Windows real ni con Steam real; solo con árboles sintéticos en Linux (pruebas unitarias del controlador y una prueba de humo bajo un servidor X virtual). El aspecto visual no se ha revisado en pantallas/escalados reales. Logotipo, capturas y mockups llegarán en una entrega posterior.

### Limitaciones honestas
Probado únicamente con árboles de Steam sintéticos en un sandbox Linux. **No** se ha probado en Windows real (registro, `tasklist`) ni con Steam/Proton reales. El CI (plantilla en `ci/github-workflows/tests.yml`) no se ha ejecutado. La instalación con `pip` desde `pyproject.toml` no se ha verificado en esta entrega. Empieza siempre con el informe y haz copia de lo importante.

### Desarrollo
`python -m unittest discover -s tests -v` — más detalles en [CONTRIBUTING.md](CONTRIBUTING.md) y [docs/how-it-works.md](docs/how-it-works.md).

### Apoya el proyecto
Marcador de posición: el propietario podrá añadir aquí un enlace de donación más adelante.

---

## English

### The problem
Steam never removes some leftovers: Proton prefixes (`compatdata`) of uninstalled games, shader caches, game folders left in `steamapps/common`, orphaned Workshop content and half-finished downloads. Over the years they add up to tens of GB spread over several disks.

This **free, open-source (MIT)** tool finds them and moves them to a **restorable quarantine**. Python 3.8+ standard library only, no telemetry, no network access.

### Install
```bash
# with pip from GitHub
pip install git+https://github.com/lordciber12/steam-library-cleaner.git
# or without installing, from a clone
PYTHONPATH=src python -m steam_library_cleaner --help
# or a single-file executable archive
python scripts/build_zipapp.py && python dist/steam-library-cleaner.pyz --version
```
Installed commands: `steam-library-cleaner` and `slc`.

### Usage
```bash
slc                                  # = slc scan (report only, changes nothing)
slc scan --json --output report.json
slc scan --csv  --output report.csv
slc quarantine                       # prints the plan (dry-run)
slc quarantine --apply               # asks y/N, then moves to quarantine
slc quarantine --apply --yes         # no prompt (Steam must be closed)
slc list-quarantine
slc restore                          # lists batches
slc restore --batch 20260101-120000  # restore a whole batch
slc restore --batch ID --item 12345  # restore one item (appid or stored name)
```
Common options: `--library PATH` (repeatable), `--steam-root PATH`, `--lang es|en` (auto from locale by default). `quarantine` options: `--kind`, `--appid`, `--include-low`, `--force`, `--quarantine-dir`.

Exit codes: 0 ok, 1 error, 2 usage error, 3 refused (Steam running, not confirmed).

### Safety model
- **Report-only by default** (dry-run). `quarantine` without `--apply` only prints the plan.
- **Never permanently deletes.** The only mutating action is *moving* to `<library>/steamapps/.slc-quarantine/<timestamp>/` (same disk; fallback: user data directory; or `--quarantine-dir`) with a `manifest.json` (original path, size, kind, appid, timestamp) so everything is restorable. **There is deliberately no purge command**: if you want the space back for good, delete the quarantine folder yourself when you are sure.
- `--apply` needs an interactive `y/N` confirmation unless `--yes`.
- Refuses to act while Steam is running (unless `--force`).
- Only accepts paths **strictly inside** `steamapps/{compatdata,shadercache,common,workshop/content,downloading}` of a discovered library, as a direct child; rejects `..`, symlinks, the library root and anything outside. Checked at scan time, at quarantine time and on restore (even with a tampered manifest).
- Sizes never follow symlinks and tolerate permission errors.
- If a library listed in `libraryfolders.vdf` is missing/unmounted, a warning is printed and orphan findings are downgraded to low confidence and need `--force`.
- Ids ≥ 2³¹ (non-Steam shortcuts) → low confidence, excluded from the default selection. Workshop content → low confidence.
- **Personal data:** only `libraryfolders.vdf` and `appmanifest_*.acf` are read. Never `config.vdf`, `loginusers.vdf`, `ssfn*` or `userdata/`. No network, no telemetry. See [SECURITY.md](SECURITY.md).

### What it does NOT do
It does not delete permanently, uninstall games, touch save games/`userdata`, read credentials, use the network, modify Steam manifests, and the GUI is new and lightly tested (see "GUI").

### FAQ
- **Can I lose save games?** Proton prefixes (`compatdata`) of uninstalled games may hold local saves for that game. That is why this is a quarantine, not a delete: review the report and restore if needed. Steam Cloud saves are not touched.
- **Why is a folder listed as "leftover" when it is my game?** It is a folder in `common` that no `appmanifest` references (e.g. copied by hand). Medium confidence: review it.
- **What if a manifest points to a missing folder?** Informational only; nothing is ever moved.
- **Flatpak/Snap?** Common Linux locations (including Flatpak and Snap) are searched; use `--steam-root` for anything else.

### GUI
Dark, gaming-style graphical interface (`tkinter` only: no dependencies, no image files, no network): a hero card with the total reclaimable GB (animated count-up), one row per finding with an icon, a GB bar relative to the largest finding, a confidence badge and a checkbox; *Scan* and *Move selected to quarantine* buttons (with a dialog saying it is reversible and nothing is deleted), a *Restore* tab and an EN/ES toggle.
```bash
slc --gui                 # or: steam-library-cleaner --gui
slc-gui                   # installed command
python -m steam_library_cleaner.gui
slc-gui --no-animations   # or SLC_NO_ANIMATIONS=1
```
It accepts `--steam-root`, `--library`, `--quarantine-dir` and `--lang`. Low-confidence rows start **unchecked**; findings that need `--force` are locked unless you tick "Force". Same safety rules as the CLI: quarantine only (never deletes), path validation, and refusal while Steam is running (unless "Force"). If `tkinter` is missing (Debian/Ubuntu: the `python3-tk` package) a clear message is shown and the CLI keeps working.
**Honest limits:** the GUI has **not** been verified on real Windows or with real Steam; only on synthetic trees on Linux (controller unit tests and a smoke test under a virtual X server). The visual look has not been reviewed on real screens/scaling. Logo, screenshots and mockups come in a later release.

### Honest limitations
Tested only on synthetic Steam trees in a Linux sandbox. **Not** tested on real Windows (registry, `tasklist`) or with real Steam/Proton. CI (template in `ci/github-workflows/tests.yml`) has not run. Installing via `pip` from `pyproject.toml` was not verified in this delivery. Start with the report and back up anything important.

### Development
`python -m unittest discover -s tests -v` — see [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/how-it-works.md](docs/how-it-works.md).

### Support the project
Placeholder: the owner may add a donation link here later.

---
MIT License — Copyright (c) 2026 Anthony Atencio / Elementx Corporation
