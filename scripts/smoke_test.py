#!/usr/bin/env python3
"""CLI smoke test on a generated fake Steam tree (never touches a real Steam).

Runs: scan, scan --json, quarantine (dry-run), quarantine --apply --yes,
list-quarantine, restore. Prints each command with its exit code; exits non-zero
on any unexpected result.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import fakesteam  # noqa: E402


def run(args, expect=0):
    cmd = [sys.executable, "-m", "steam_library_cleaner"] + args
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
    p = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       universal_newlines=True)
    print("$ slc %s -> exit %d" % (" ".join(args[:-2] if "--steam-root" in args else args), p.returncode))
    if p.returncode != expect:
        print(p.stdout, p.stderr)
        raise SystemExit("unexpected exit code")
    return p.stdout


def snapshot(base):
    return sorted(os.path.join(d, x) for d, dirs, files in os.walk(base) for x in dirs + files)


def main():
    base = tempfile.mkdtemp(prefix="slc-smoke-")
    try:
        paths = fakesteam.build(base)
        sr = ["--steam-root", paths["root"], "--lang", "en"]
        before = snapshot(base)
        print(run(["scan"] + sr))
        doc = json.loads(run(["scan", "--json"] + sr))
        assert doc["findings"], "no findings"
        print(run(["quarantine"] + sr))
        assert snapshot(base) == before, "dry-run changed the tree"
        print(run(["quarantine", "--apply", "--yes", "--force"] + sr))
        assert snapshot(base) != before, "quarantine moved nothing"
        out = run(["list-quarantine"] + sr)
        print(out)
        batch = out.split()[1].rstrip(":")
        print(run(["restore", "--batch", batch] + sr))
        keep = lambda ps: [p for p in ps if ".slc-quarantine" not in p]  # noqa: E731
        assert keep(snapshot(base)) == keep(before), "restore did not recover the tree"
        print("SMOKE OK")
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    main()
