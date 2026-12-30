"""Tiny English/Spanish message catalogue (no gettext, stdlib only)."""

import locale
import os

_lang = "en"

MESSAGES = {
    "en": {
        "col_size": "Size", "col_kind": "Kind", "col_appid": "AppID",
        "col_name": "Name", "col_conf": "Confidence", "col_path": "Path",
        "col_flags": "Notes",
        "kind_orphan_compatdata": "Proton prefix",
        "kind_orphan_shadercache": "Shader cache",
        "kind_leftover_common": "Leftover game folder",
        "kind_orphan_workshop": "Workshop content",
        "kind_stale_download": "Stale download",
        "conf_high": "high", "conf_medium": "medium", "conf_low": "low",
        "flag_force": "needs --force", "flag_nonsteam": "non-Steam id",
        "total_reclaimable": "Total reclaimable (default selection): {size}",
        "total_all": "Total of all findings: {size}",
        "no_findings": "No leftovers found.",
        "libraries_found": "Steam libraries examined: {n}",
        "no_steam": "No Steam installation found. Use --steam-root or --library.",
        "warn_missing_library": "Library not found or not mounted: {path}. Orphan findings are downgraded and need --force to quarantine.",
        "warn_not_library": "Not a Steam library (no steamapps folder): {path}",
        "warn_unreadable_manifest": "Could not fully read {n} appmanifest file(s) in {path}; leftover game folders there are downgraded.",
        "warn_skipped_unsafe": "Skipped unsafe path ({why}): {path}",
        "info_missing_installdir": "Info: manifest {appid} ({name}) points to a missing folder: {path} (never moved)",
        "dry_run_notice": "DRY-RUN: nothing was changed. Use 'quarantine --apply' to move items to the quarantine.",
        "plan_header": "Quarantine plan ({n} item(s)):",
        "plan_nothing": "Nothing selected for quarantine.",
        "skipped_force": "{n} item(s) skipped because they need --force.",
        "refuse_steam_running": "Steam appears to be running. Close Steam first (or use --force).",
        "steam_unknown": "Could not determine whether Steam is running; make sure it is closed.",
        "confirm": "Move {n} item(s) ({size}) to the quarantine? [y/N] ",
        "yes_answers": "y,yes,s,si,sí",
        "aborted": "Aborted. Nothing was changed.",
        "moved": "Moved: {path}",
        "move_failed": "FAILED: {path}: {err}",
        "done_quarantine": "Quarantined {ok} item(s), {fail} failed. Batch: {batch}",
        "batch_location": "Batch location: {path}",
        "restore_hint": "Restore with: restore --batch {batch}",
        "no_batches": "No quarantine batches found.",
        "batch_line": "Batch {batch}: {n} item(s), {size}, location {path}",
        "batch_item": "   - [{status}] {name} ({kind}, {appid}) -> {path}",
        "restore_choose": "Specify --batch ID to restore. Batches:",
        "restore_unknown_batch": "Batch not found: {batch}",
        "restored": "Restored: {path}",
        "restore_refused": "REFUSED: {path}: {err}",
        "done_restore": "Restored {ok} item(s), {fail} refused/failed.",
        "err_unsafe": "unsafe path: {why}",
        "err_exists": "destination already exists, refusing to overwrite",
        "err_not_dir": "not a directory",
        "err_generic": "{err}",
        "csv_json_conflict": "Use only one of --json / --csv.",
        "output_written": "Report written to {path}",
        "output_failed": "Could not write {path}: {err}",
    },
    "es": {
        "col_size": "Tamaño", "col_kind": "Tipo", "col_appid": "AppID",
        "col_name": "Nombre", "col_conf": "Confianza", "col_path": "Ruta",
        "col_flags": "Notas",
        "kind_orphan_compatdata": "Prefijo Proton",
        "kind_orphan_shadercache": "Caché de shaders",
        "kind_leftover_common": "Carpeta de juego sobrante",
        "kind_orphan_workshop": "Contenido de Workshop",
        "kind_stale_download": "Descarga obsoleta",
        "conf_high": "alta", "conf_medium": "media", "conf_low": "baja",
        "flag_force": "requiere --force", "flag_nonsteam": "id no-Steam",
        "total_reclaimable": "Total recuperable (selección por defecto): {size}",
        "total_all": "Total de todos los hallazgos: {size}",
        "no_findings": "No se encontraron restos.",
        "libraries_found": "Bibliotecas de Steam examinadas: {n}",
        "no_steam": "No se encontró Steam. Usa --steam-root o --library.",
        "warn_missing_library": "Biblioteca no encontrada o no montada: {path}. Los hallazgos huérfanos bajan de confianza y requieren --force para cuarentena.",
        "warn_not_library": "No es una biblioteca de Steam (sin carpeta steamapps): {path}",
        "warn_unreadable_manifest": "No se pudieron leer por completo {n} appmanifest en {path}; las carpetas sobrantes de esa biblioteca bajan de confianza.",
        "warn_skipped_unsafe": "Ruta insegura omitida ({why}): {path}",
        "info_missing_installdir": "Info: el manifiesto {appid} ({name}) apunta a una carpeta inexistente: {path} (nunca se mueve)",
        "dry_run_notice": "SIMULACIÓN: no se cambió nada. Usa 'quarantine --apply' para mover elementos a la cuarentena.",
        "plan_header": "Plan de cuarentena ({n} elemento(s)):",
        "plan_nothing": "Nada seleccionado para cuarentena.",
        "skipped_force": "{n} elemento(s) omitidos porque requieren --force.",
        "refuse_steam_running": "Steam parece estar en ejecución. Ciérralo primero (o usa --force).",
        "steam_unknown": "No se pudo determinar si Steam está en ejecución; asegúrate de que esté cerrado.",
        "confirm": "¿Mover {n} elemento(s) ({size}) a la cuarentena? [s/N] ",
        "yes_answers": "y,yes,s,si,sí",
        "aborted": "Cancelado. No se cambió nada.",
        "moved": "Movido: {path}",
        "move_failed": "FALLÓ: {path}: {err}",
        "done_quarantine": "En cuarentena: {ok} elemento(s), {fail} fallaron. Lote: {batch}",
        "batch_location": "Ubicación del lote: {path}",
        "restore_hint": "Restaurar con: restore --batch {batch}",
        "no_batches": "No hay lotes de cuarentena.",
        "batch_line": "Lote {batch}: {n} elemento(s), {size}, ubicación {path}",
        "batch_item": "   - [{status}] {name} ({kind}, {appid}) -> {path}",
        "restore_choose": "Indica --batch ID para restaurar. Lotes:",
        "restore_unknown_batch": "Lote no encontrado: {batch}",
        "restored": "Restaurado: {path}",
        "restore_refused": "RECHAZADO: {path}: {err}",
        "done_restore": "Restaurados {ok} elemento(s), {fail} rechazados/fallidos.",
        "err_unsafe": "ruta insegura: {why}",
        "err_exists": "el destino ya existe, no se sobrescribe",
        "err_not_dir": "no es un directorio",
        "err_generic": "{err}",
        "csv_json_conflict": "Usa solo uno de --json / --csv.",
        "output_written": "Informe escrito en {path}",
        "output_failed": "No se pudo escribir {path}: {err}",
    },
}


def detect_language():
    """Guess 'es' or 'en' from environment/locale; default 'en'."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANGUAGE", "LANG"):
        val = os.environ.get(var)
        if val:
            return "es" if val.lower().startswith("es") else "en"
    try:
        loc = locale.getlocale()[0]
    except Exception:
        loc = None
    if loc and loc.lower().startswith("es"):
        return "es"
    return "en"


def set_language(lang):
    global _lang
    _lang = lang if lang in MESSAGES else "en"


def get_language():
    return _lang


def t(key, **kw):
    msg = MESSAGES.get(_lang, MESSAGES["en"]).get(key)
    if msg is None:
        msg = MESSAGES["en"].get(key, key)
    try:
        return msg.format(**kw)
    except (KeyError, IndexError, ValueError):
        return msg
