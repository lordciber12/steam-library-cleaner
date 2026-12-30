#!/usr/bin/env python3
"""Build dist/steam-library-cleaner.pyz (a single-file zipapp, stdlib only)."""

import argparse
import os
import shutil
import sys
import tempfile
import zipapp

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = "import sys\nfrom steam_library_cleaner.cli import main\n\nsys.exit(main())\n"


def build(output):
    stage = tempfile.mkdtemp(prefix="slc-zipapp-")
    try:
        shutil.copytree(os.path.join(ROOT, "src", "steam_library_cleaner"),
                        os.path.join(stage, "steam_library_cleaner"),
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        with open(os.path.join(stage, "__main__.py"), "w") as fh:
            fh.write(MAIN)
        os.makedirs(os.path.dirname(os.path.abspath(output)), exist_ok=True)
        zipapp.create_archive(stage, output, interpreter="/usr/bin/env python3")
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return output


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default=os.path.join(ROOT, "dist", "steam-library-cleaner.pyz"))
    args = p.parse_args(argv)
    print("built " + build(args.output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
