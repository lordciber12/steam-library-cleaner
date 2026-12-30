"""Command line interface.

Exit codes: 0 ok, 1 error (no Steam found, failures), 2 usage error,
3 refused (Steam running, no confirmation, unsafe request).
"""

import argparse
import sys

from . import __version__, i18n, quarantine as q, report, safety, scanner, steam
from .i18n import t

EXIT_OK, EXIT_ERROR, EXIT_USAGE, EXIT_REFUSED = 0, 1, 2, 3
COMMANDS = ("scan", "quarantine", "restore", "list-quarantine")


def _common(p):
    p.add_argument("--library", action="append", default=[], metavar="PATH",
                   help="extra Steam library folder (repeatable)")
    p.add_argument("--steam-root", metavar="PATH", help="Steam installation folder")
    p.add_argument("--lang", choices=("en", "es"), help="message language (default: auto)")
    p.add_argument("--version", action="version", version="steam-library-cleaner " + __version__)


def _output_opts(p):
    p.add_argument("--json", action="store_true", help="machine-readable JSON output")
    p.add_argument("--csv", action="store_true", help="CSV output")
    p.add_argument("--output", metavar="FILE", help="write --json/--csv output to FILE")


def build_parser():
    parser = argparse.ArgumentParser(
        prog="steam-library-cleaner",
        description="Find leftovers Steam never deletes and move them to a restorable "
                    "quarantine. Default is report-only (dry-run). Never deletes.")
    parser.add_argument("--gui", action="store_true",
                        help="open the graphical interface (same as the slc-gui command)")
    sub = parser.add_subparsers(dest="command")
    p = sub.add_parser("scan", help="report leftovers (default command)")
    _common(p)
    _output_opts(p)

    p = sub.add_parser("quarantine", help="move leftovers to quarantine (needs --apply)")
    _common(p)
    _output_opts(p)
    p.add_argument("--apply", action="store_true", help="actually move items (otherwise only prints the plan)")
    p.add_argument("--yes", action="store_true", help="skip the interactive y/N confirmation")
    p.add_argument("--force", action="store_true",
                   help="allow while Steam runs, and for findings from missing libraries")
    p.add_argument("--kind", action="append", choices=scanner.ALL_KINDS,
                   help="restrict to a kind (repeatable)")
    p.add_argument("--appid", action="append", type=int, help="restrict to an appid (repeatable)")
    p.add_argument("--include-low", action="store_true",
                   help="also include low-confidence and non-Steam ids")
    p.add_argument("--quarantine-dir", metavar="DIR", help="store quarantine batches here")

    p = sub.add_parser("restore", help="list batches or restore a batch/item")
    _common(p)
    p.add_argument("--batch", metavar="ID", help="batch id to restore")
    p.add_argument("--item", action="append", metavar="NAME_OR_APPID",
                   help="restore only this stored name or appid (repeatable)")
    p.add_argument("--force", action="store_true", help="allow while Steam is running")
    p.add_argument("--quarantine-dir", metavar="DIR", help="also look for batches here")

    p = sub.add_parser("list-quarantine", help="list quarantine batches")
    _common(p)
    p.add_argument("--quarantine-dir", metavar="DIR", help="also look for batches here")
    return parser


def _discover(args):
    roots = [args.steam_root] if args.steam_root else None
    return steam.find_libraries(roots, args.library)


def _emit(text, args, out):
    if getattr(args, "output", None):
        try:
            with open(args.output, "w", encoding="utf-8", newline="") as fh:
                fh.write(text if text.endswith("\n") else text + "\n")
        except OSError as exc:
            print(t("output_failed", path=args.output, err=exc), file=sys.stderr)
            return False
        print(t("output_written", path=args.output), file=sys.stderr)
    else:
        out.write(text if text.endswith("\n") else text + "\n")
    return True


def _render(result, args, out):
    if args.json and args.csv:
        print(t("csv_json_conflict"), file=sys.stderr)
        return EXIT_USAGE
    if args.json:
        return EXIT_OK if _emit(report.to_json(result), args, out) else EXIT_ERROR
    if args.csv:
        return EXIT_OK if _emit(report.to_csv(result.findings), args, out) else EXIT_ERROR
    ok = _emit(report.render_text(result), args, out)
    return EXIT_OK if ok else EXIT_ERROR


def cmd_scan(args, out):
    libs, warnings = _discover(args)
    if not libs:
        print(t("no_steam"), file=sys.stderr)
        return EXIT_ERROR
    result = scanner.scan(libs)
    result.warnings = warnings + result.warnings
    if args.json and args.csv:
        return _render(result, args, out)
    code = _render(result, args, out)
    if args.json or args.csv:
        for w in result.warnings:
            print("WARNING: " + w, file=sys.stderr)
    return code


def _is_yes(answer):
    return answer.strip().lower() in [a for a in t("yes_answers").split(",")]


def cmd_quarantine(args, out, input_fn=None):
    if args.json and args.csv:
        print(t("csv_json_conflict"), file=sys.stderr)
        return EXIT_USAGE
    libs, warnings = _discover(args)
    if not libs:
        print(t("no_steam"), file=sys.stderr)
        return EXIT_ERROR
    result = scanner.scan(libs)
    for w in warnings + result.warnings:
        print("WARNING: " + w, file=sys.stderr)

    selected = list(_select_for_quarantine(result, args))
    needs = [f for f in selected if f.requires_force]
    if needs and not args.force:
        print(t("skipped_force", n=len(needs)), file=sys.stderr)
        selected = [f for f in selected if not f.requires_force]

    if args.json or args.csv:
        plan = scanner.ScanResult()
        plan.libraries = libs
        plan.findings = selected
        plan.warnings = warnings + result.warnings
        return _render(plan, args, out) if not args.apply else _render_then_continue(
            plan, args, out, selected, libs, input_fn)

    if not selected:
        out.write(t("plan_nothing") + "\n")
        return EXIT_OK
    out.write(t("plan_header", n=len(selected)) + "\n")
    out.write(report.render_table(selected) + "\n")
    out.write(t("total_all", size=report.human_size(report.total_bytes(selected))) + "\n")
    if not args.apply:
        out.write(t("dry_run_notice") + "\n")
        return EXIT_OK
    return _apply(args, out, selected, libs, input_fn)


def _render_then_continue(plan, args, out, selected, libs, input_fn):
    code = _render(plan, args, out)
    if code != EXIT_OK:
        return code
    return _apply(args, out, selected, libs, input_fn)


def _select_for_quarantine(result, args):
    for f in result.findings:
        if args.kind and f.kind not in args.kind:
            continue
        if args.appid and f.appid not in args.appid:
            continue
        if args.include_low or args.appid:
            yield f
        elif f.selected_by_default:
            yield f
        elif (args.force and f.requires_force and not f.non_steam
              and f.kind != scanner.KIND_WORKSHOP):
            yield f


def _apply(args, out, selected, libs, input_fn):
    if not selected:
        out.write(t("plan_nothing") + "\n")
        return EXIT_OK
    running = safety.is_steam_running()
    if running and not args.force:
        print(t("refuse_steam_running"), file=sys.stderr)
        return EXIT_REFUSED
    if running is None:
        print(t("steam_unknown"), file=sys.stderr)
    if not args.yes:
        try:
            answer = (input_fn or input)(t("confirm", n=len(selected),
                                size=report.human_size(report.total_bytes(selected))))
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if not _is_yes(answer):
            print(t("aborted"), file=sys.stderr)
            return EXIT_REFUSED
    res = q.quarantine(selected, libs, quarantine_dir=args.quarantine_dir)
    for f, dst in res.moved:
        out.write(t("moved", path=f.path) + "\n")
    for path, err in res.errors:
        out.write(t("move_failed", path=path, err=err) + "\n")
    out.write(t("done_quarantine", ok=len(res.moved), fail=len(res.errors),
                batch=res.batch_id) + "\n")
    for loc in res.locations:
        out.write(t("batch_location", path=loc) + "\n")
    if res.moved:
        out.write(t("restore_hint", batch=res.batch_id) + "\n")
    return EXIT_ERROR if res.errors else EXIT_OK


def _print_batches(batches, out, with_items=True):
    if not batches:
        out.write(t("no_batches") + "\n")
        return
    for b in batches:
        total = 0
        for i in b.items:
            if isinstance(i, dict) and isinstance(i.get("size_bytes"), int):
                total += i["size_bytes"]
        out.write(t("batch_line", batch=b.batch_id, n=len(b.items),
                    size=report.human_size(total), path=b.path) + "\n")
        if with_items:
            for i in b.items:
                if isinstance(i, dict):
                    out.write(t("batch_item", status=i.get("status"),
                                name=i.get("name"), kind=i.get("kind"),
                                appid="-" if i.get("appid") is None else i.get("appid"), path=i.get("original_path")) + "\n")


def cmd_list(args, out):
    libs, warnings = _discover(args)
    _print_batches(q.list_batches(libs, args.quarantine_dir), out)
    return EXIT_OK


def cmd_restore(args, out):
    libs, warnings = _discover(args)
    batches = q.list_batches(libs, args.quarantine_dir)
    if not args.batch:
        out.write(t("restore_choose") + "\n")
        _print_batches(batches, out)
        return EXIT_OK
    chosen = [b for b in batches if b.batch_id == args.batch or
              b.batch_id.startswith(args.batch + "-")]
    chosen = [b for b in chosen if b.batch_id == args.batch] or chosen
    if not chosen:
        print(t("restore_unknown_batch", batch=args.batch), file=sys.stderr)
        return EXIT_ERROR
    running = safety.is_steam_running()
    if running and not args.force:
        print(t("refuse_steam_running"), file=sys.stderr)
        return EXIT_REFUSED
    ok = fail = 0
    for b in chosen:
        restored, errors = q.restore(b, libs, set(args.item) if args.item else None)
        for p in restored:
            out.write(t("restored", path=p) + "\n")
        for p, e in errors:
            out.write(t("restore_refused", path=p, err=e) + "\n")
        ok += len(restored)
        fail += len(errors)
    out.write(t("done_restore", ok=ok, fail=fail) + "\n")
    return EXIT_ERROR if fail else EXIT_OK


def main(argv=None, out=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    out = out or sys.stdout
    if "--gui" in argv:
        from . import gui  # lazy: tkinter is optional
        return gui.main(argv)
    if not any(a in COMMANDS for a in argv) and not any(a in ("-h", "--help") for a in argv):
        argv = ["scan"] + argv
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else EXIT_USAGE
    i18n.set_language(args.lang or i18n.detect_language())
    try:
        if args.command == "scan":
            return cmd_scan(args, out)
        if args.command == "quarantine":
            return cmd_quarantine(args, out)
        if args.command == "restore":
            return cmd_restore(args, out)
        if args.command == "list-quarantine":
            return cmd_list(args, out)
        parser.print_help()
        return EXIT_USAGE
    except KeyboardInterrupt:
        return 130
