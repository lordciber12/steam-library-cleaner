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
        "gui_title": "Steam Library Cleaner",
        "gui_subtitle": "Reclaim space safely. Nothing is ever deleted.",
        "gui_tab_clean": "Clean", "gui_tab_restore": "Restore",
        "gui_scan": "Scan", "gui_scanning": "Scanning your libraries...",
        "gui_quarantine": "Move selected to quarantine",
        "gui_reclaimable": "RECLAIMABLE",
        "gui_selected": "{n} selected \u00b7 {size}",
        "gui_found": "{n} finding(s) in {libs} librar(ies)",
        "gui_empty": "Press Scan to look for leftovers.",
        "gui_nothing_found": "Your libraries are clean. Nothing found.",
        "gui_select_default": "Recommended", "gui_select_none": "None",
        "gui_select_all": "All",
        "gui_sort": "Sort:", "gui_sort_size": "Size", "gui_sort_name": "Name",
        "gui_sort_kind": "Kind",
        "gui_force": "Force (Steam running / missing libraries)",
        "gui_confirm_title": "Move to quarantine?",
        "gui_confirm_body": "Move {n} item(s) ({size}) to the quarantine?\n\nThis is reversible: nothing is deleted. You can restore them from the Restore tab.",
        "gui_nothing_selected": "Nothing selected.",
        "gui_refused_title": "Refused",
        "gui_done_title": "Done",
        "gui_error_title": "Error",
        "gui_restore_batch": "Restore batch", "gui_refresh": "Refresh",
        "gui_no_batches": "No quarantine batches yet.",
        "gui_batch_row": "{batch} \u00b7 {n} item(s) \u00b7 {size}",
        "gui_restore_confirm": "Restore batch {batch} to its original locations?",
        "gui_status_ready": "Ready. Dry-run by default: nothing changes until you confirm.",
        "gui_status_scan_failed": "Scan failed: {err}",
        "gui_lang_button": "ES",
        "gui_no_display": "Cannot open a window (no display available): {err}",
        "gui_no_tk": "The graphical interface needs Python's tkinter, which is not installed. On Debian/Ubuntu install the 'python3-tk' package; on Windows/macOS reinstall Python with Tcl/Tk support. The command-line interface still works.",
        "gui_warnings": "{n} warning(s)",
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
        "gui_title": "Steam Library Cleaner",
        "gui_subtitle": "Recupera espacio con seguridad. Nunca se borra nada.",
        "gui_tab_clean": "Limpiar", "gui_tab_restore": "Restaurar",
        "gui_scan": "Escanear", "gui_scanning": "Examinando tus bibliotecas...",
        "gui_quarantine": "Mover selección a cuarentena",
        "gui_reclaimable": "RECUPERABLE",
        "gui_selected": "{n} seleccionados \u00b7 {size}",
        "gui_found": "{n} hallazgo(s) en {libs} biblioteca(s)",
        "gui_empty": "Pulsa Escanear para buscar restos.",
        "gui_nothing_found": "Tus bibliotecas están limpias. No se encontró nada.",
        "gui_select_default": "Recomendados", "gui_select_none": "Ninguno",
        "gui_select_all": "Todos",
        "gui_sort": "Orden:", "gui_sort_size": "Tamaño", "gui_sort_name": "Nombre",
        "gui_sort_kind": "Tipo",
        "gui_force": "Forzar (Steam en ejecución / bibliotecas ausentes)",
        "gui_confirm_title": "¿Mover a cuarentena?",
        "gui_confirm_body": "¿Mover {n} elemento(s) ({size}) a la cuarentena?\n\nEs reversible: no se borra nada. Puedes restaurarlos desde la pestaña Restaurar.",
        "gui_nothing_selected": "No hay nada seleccionado.",
        "gui_refused_title": "Rechazado",
        "gui_done_title": "Hecho",
        "gui_error_title": "Error",
        "gui_restore_batch": "Restaurar lote", "gui_refresh": "Actualizar",
        "gui_no_batches": "Aún no hay lotes de cuarentena.",
        "gui_batch_row": "{batch} \u00b7 {n} elemento(s) \u00b7 {size}",
        "gui_restore_confirm": "¿Restaurar el lote {batch} a sus ubicaciones originales?",
        "gui_status_ready": "Listo. Simulación por defecto: nada cambia hasta que confirmes.",
        "gui_status_scan_failed": "Falló el escaneo: {err}",
        "gui_lang_button": "EN",
        "gui_no_display": "No se puede abrir una ventana (sin pantalla disponible): {err}",
        "gui_no_tk": "La interfaz gráfica necesita tkinter de Python, que no está instalado. En Debian/Ubuntu instala el paquete 'python3-tk'; en Windows/macOS reinstala Python con soporte Tcl/Tk. La línea de comandos sigue funcionando.",
        "gui_warnings": "{n} aviso(s)",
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
