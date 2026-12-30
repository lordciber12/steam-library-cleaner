"""Rendering of scan results: table, JSON and CSV."""

import csv
import io
import json

from .i18n import t

CSV_FIELDS = ["kind", "appid", "name", "path", "size_bytes", "confidence",
              "reason", "library", "requires_force", "selected_by_default"]


def human_size(n):
    units = ["B", "KB", "MB", "GB", "TB"]
    size = float(n)
    for u in units:
        if size < 1024 or u == units[-1]:
            if u == "B":
                return "%d B" % int(size)
            return "%.2f %s" % (size, u)
        size /= 1024.0


def total_bytes(findings, default_only=False):
    return sum(f.size_bytes for f in findings
               if f.selected_by_default or not default_only)


def _notes(f):
    notes = []
    if f.requires_force:
        notes.append(t("flag_force"))
    if f.non_steam:
        notes.append(t("flag_nonsteam"))
    return ", ".join(notes)


def render_table(findings):
    headers = [t("col_size"), t("col_kind"), t("col_appid"), t("col_name"),
               t("col_conf"), t("col_path"), t("col_flags")]
    rows = []
    for f in sorted(findings, key=lambda x: (-x.size_bytes, x.path)):
        rows.append([human_size(f.size_bytes), t("kind_" + f.kind),
                     "" if f.appid is None else str(f.appid), f.name,
                     t("conf_" + f.confidence), f.path, _notes(f)])
    widths = [len(h) for h in headers]
    for r in rows:
        for i, c in enumerate(r):
            widths[i] = max(widths[i], len(c))
    lines = ["  ".join(h.ljust(widths[i]) for i, h in enumerate(headers)).rstrip()]
    lines.append("  ".join("-" * w for w in widths))
    for r in rows:
        lines.append("  ".join(c.ljust(widths[i]) for i, c in enumerate(r)).rstrip())
    return "\n".join(lines)


def render_text(result):
    out = [t("libraries_found", n=len(result.libraries))]
    out.extend("WARNING: " + w for w in result.warnings)
    out.extend(result.info)
    if not result.findings:
        out.append(t("no_findings"))
    else:
        out.append(render_table(result.findings))
        out.append(t("total_reclaimable",
                     size=human_size(total_bytes(result.findings, True))))
        out.append(t("total_all", size=human_size(total_bytes(result.findings))))
    return "\n".join(out)


def to_json(result):
    doc = {
        "version": 1,
        "libraries": [{"path": l.path, "missing": l.missing} for l in result.libraries],
        "warnings": list(result.warnings),
        "informational_missing_installdirs": result.missing_installdirs,
        "findings": [f.to_dict() for f in result.findings],
        "total_reclaimable_bytes": total_bytes(result.findings, True),
        "total_bytes": total_bytes(result.findings),
    }
    return json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=False)


def _csv_safe(value):
    if value is None:
        return ""
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@"):
        return "'" + value  # avoid spreadsheet formula injection
    return value


def to_csv(findings):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(CSV_FIELDS)
    for f in findings:
        d = f.to_dict()
        w.writerow([_csv_safe(d[k]) for k in CSV_FIELDS])
    return buf.getvalue()
