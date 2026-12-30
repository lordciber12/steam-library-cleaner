import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import fakesteam
from steam_library_cleaner import cli, safety, i18n

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.paths = fakesteam.build(self.tmp)
        p = mock.patch.object(safety, "is_steam_running", return_value=False)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(i18n.set_language, "en")

    def run_cli(self, *args, **kw):
        out = io.StringIO()
        argv = list(args) + ["--steam-root", self.paths["root"], "--lang", kw.get("lang", "en")]
        with mock.patch("sys.stderr", io.StringIO()) as err:
            code = cli.main(argv, out)
        return code, out.getvalue(), err.getvalue()

    def tree(self):
        res = []
        for d, dirs, files in os.walk(self.tmp):
            res.extend(os.path.join(d, x) for x in dirs + files)
        return sorted(res)

    def test_default_command_is_scan(self):
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("Total reclaimable", out)

    def test_json_output_file(self):
        target = os.path.join(self.tmp, "out", "r.json")
        os.makedirs(os.path.dirname(target))
        code, out, _ = self.run_cli("scan", "--json", "--output", target)
        self.assertEqual(code, 0)
        with open(target, encoding="utf-8") as fh:
            self.assertIn("findings", json.load(fh))

    def test_csv_stdout(self):
        code, out, _ = self.run_cli("scan", "--csv")
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("kind,appid"))

    def test_json_csv_conflict(self):
        self.assertEqual(self.run_cli("scan", "--json", "--csv")[0], 2)

    def test_spanish(self):
        code, out, _ = self.run_cli("scan", lang="es")
        self.assertIn("Total recuperable", out)

    def test_dry_run_changes_nothing(self):
        before = self.tree()
        code, out, _ = self.run_cli("quarantine")
        self.assertEqual(code, 0)
        self.assertIn("DRY-RUN", out)
        self.assertEqual(before, self.tree())

    def test_apply_needs_confirmation(self):
        before = self.tree()
        with mock.patch("builtins.input", return_value="n"):
            code, out, err = self.run_cli("quarantine", "--apply")
        self.assertEqual(code, cli.EXIT_REFUSED)
        self.assertEqual(before, self.tree())

    def test_apply_eof_aborts(self):
        before = self.tree()
        with mock.patch("builtins.input", side_effect=EOFError):
            code, out, err = self.run_cli("quarantine", "--apply")
        self.assertEqual(code, cli.EXIT_REFUSED)
        self.assertEqual(before, self.tree())

    def test_apply_interactive_yes(self):
        with mock.patch("builtins.input", return_value="y"):
            code, out, err = self.run_cli("quarantine", "--apply")
        self.assertEqual(code, 0)
        self.assertFalse(os.path.exists(os.path.join(
            self.paths["root"], "steamapps", "compatdata", "777")))

    def test_refuses_when_steam_running(self):
        before = self.tree()
        with mock.patch.object(safety, "is_steam_running", return_value=True):
            code, out, err = self.run_cli("quarantine", "--apply", "--yes")
            self.assertEqual(code, cli.EXIT_REFUSED)
            self.assertEqual(before, self.tree())
            code, out, err = self.run_cli("quarantine", "--apply", "--yes", "--force")
            self.assertEqual(code, 0)

    def test_default_selection_leaves_low_confidence(self):
        code, out, _ = self.run_cli("quarantine", "--apply", "--yes")
        self.assertEqual(code, 0)
        sa = lambda lib, *p: os.path.join(self.paths[lib], "steamapps", *p)  # noqa: E731
        self.assertTrue(os.path.isdir(sa("lib2", "compatdata", str(2 ** 31 + 5))))
        self.assertTrue(os.path.isdir(sa("root", "workshop", "content", "555")))
        # installed game data untouched
        self.assertTrue(os.path.isdir(sa("root", "compatdata", "10")))
        self.assertTrue(os.path.isdir(sa("lib2", "common", "GameTwenty")))
        self.assertTrue(os.path.isfile(sa("lib2", "appmanifest_30.acf")))
        # selected leftovers were moved
        self.assertFalse(os.path.exists(sa("root", "compatdata", "777")))
        self.assertFalse(os.path.exists(sa("lib2", "common", "OldGame")))

    def test_missing_library_needs_force(self):
        shutil.rmtree(self.paths["lib2"])
        before = self.tree()
        code, out, err = self.run_cli("quarantine", "--apply", "--yes")
        self.assertEqual(code, 0)
        self.assertEqual(before, self.tree())
        self.run_cli("quarantine", "--apply", "--yes", "--force")
        self.assertNotEqual(before, self.tree())

    def test_full_round_trip_via_cli(self):
        before = self.tree()
        self.assertEqual(self.run_cli("quarantine", "--apply", "--yes")[0], 0)
        self.assertNotEqual(before, self.tree())
        code, out, _ = self.run_cli("list-quarantine")
        self.assertIn("Batch", out)
        batch = out.split()[1].rstrip(":")
        code, out, _ = self.run_cli("restore", "--batch", batch)
        self.assertEqual(code, 0)
        keep = lambda paths: [p for p in paths if ".slc-quarantine" not in p]  # noqa: E731
        self.assertEqual(keep(before), keep(self.tree()))

    def test_restore_unknown_batch(self):
        self.assertEqual(self.run_cli("restore", "--batch", "nope")[0], 1)

    def test_no_steam_found(self):
        out = io.StringIO()
        with mock.patch("sys.stderr", io.StringIO()):
            code = cli.main(["scan", "--steam-root", os.path.join(self.tmp, "none")], out)
        self.assertEqual(code, 1)

    def test_module_entry_and_version(self):
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
        r = subprocess.run([sys.executable, "-m", "steam_library_cleaner", "--version"],
                           env=env, stdout=subprocess.PIPE, universal_newlines=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("0.1.0", r.stdout)

    def test_zipapp_build(self):
        target = os.path.join(self.tmp, "slc.pyz")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "build_zipapp.py"),
                            "--output", target], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, universal_newlines=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        r = subprocess.run([sys.executable, target, "--version"], stdout=subprocess.PIPE,
                           universal_newlines=True)
        self.assertEqual(r.returncode, 0)
        self.assertIn("0.1.0", r.stdout)


if __name__ == "__main__":
    unittest.main()
