"""Helpers that build synthetic Steam trees in temporary directories.

Also usable as a script to generate a tree for manual smoke tests:
    python tests/fakesteam.py /tmp/fake-steam
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))


def write(path, text="", size=0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
        if size:
            fh.write("x" * size)


def vdf_escape(p):
    return p.replace("\\", "\\\\")


def make_manifest(lib, appid, name, installdir, create_dir=True):
    acf = ('"AppState"\n{\n\t"appid"\t\t"%d"\n\t"name"\t\t"%s"\n'
           '\t"installdir"\t\t"%s"\n}\n' % (appid, name, installdir))
    write(os.path.join(lib, "steamapps", "appmanifest_%d.acf" % appid), acf)
    if create_dir:
        write(os.path.join(lib, "steamapps", "common", installdir, "game.bin"), size=100)


def make_libraryfolders(root, libs):
    body = ['"libraryfolders"', "{"]
    for i, p in enumerate(libs):
        body.append('\t"%d"\n\t{\n\t\t"path"\t\t"%s"\n\t\t"label"\t\t""\n\t}' % (i, vdf_escape(p)))
    body.append("}")
    write(os.path.join(root, "steamapps", "libraryfolders.vdf"), "\n".join(body) + "\n")


def make_dir(path, size=10, name="f.dat"):
    write(os.path.join(path, name), size=size)


def build(base):
    """Build a two-library tree. Returns a dict of useful paths."""
    root = os.path.join(base, "Steam")
    lib2 = os.path.join(base, "Games", "SteamLibrary")
    os.makedirs(os.path.join(root, "steamapps"))
    os.makedirs(os.path.join(lib2, "steamapps"))
    make_libraryfolders(root, [root, lib2])
    # installed games: 10 in root, 20 in lib2
    make_manifest(root, 10, "Game Ten", "GameTen")
    make_manifest(lib2, 20, "Game Twenty", "GameTwenty")
    # compatdata: 10 (valid), 20 (valid, manifest in the OTHER library), 777 orphan
    for lib, appid in ((root, 10), (root, 20), (root, 777), (lib2, 888),
                       (lib2, 2 ** 31 + 5)):
        make_dir(os.path.join(lib, "steamapps", "compatdata", str(appid)), 1000)
    # shadercache
    make_dir(os.path.join(root, "steamapps", "shadercache", "10"), 50)
    make_dir(os.path.join(root, "steamapps", "shadercache", "999"), 500)
    # leftover game folder + Steam's own shared folder
    make_dir(os.path.join(lib2, "steamapps", "common", "OldGame"), 3000)
    make_dir(os.path.join(root, "steamapps", "common", "Steamworks Shared"), 10)
    # workshop & downloading
    make_dir(os.path.join(root, "steamapps", "workshop", "content", "555"), 70)
    make_dir(os.path.join(root, "steamapps", "workshop", "content", "10"), 70)
    make_dir(os.path.join(lib2, "steamapps", "downloading", "444"), 80)
    # manifest pointing to a missing folder (informational)
    make_manifest(lib2, 30, "Ghost Game", "GhostDir", create_dir=False)
    return {"root": root, "lib2": lib2}


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "fake-steam"
    os.makedirs(target, exist_ok=True)
    paths = build(os.path.abspath(target))
    print(paths["root"])
