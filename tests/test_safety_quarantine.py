import json
import os
import shutil
import tempfile
import unittest

import fakesteam
from steam_library_cleaner import i18n, quarantine, safety, scanner, steam


class Base(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.paths = fakesteam.build(self.tmp)
        self.libs, _ = steam.find_libraries([self.paths["root"]])
        self.result = scanner.scan(self.libs)

    def find(self, appid):
        return [f for f in self.result.findings if f.appid == appid][0]


class SafetyTests(Base):
    def check_refused(self, path):
        with self.assertRaises(safety.UnsafePathError):
            safety.validate_target(path, self.libs)

    def test_valid_target(self):
        f = self.find(777)
        self.assertEqual(safety.validate_target(f.path, self.libs).path, self.paths["root"])

    def test_outside_library(self):
        outside = os.path.join(self.tmp, "home")
        os.makedirs(outside)
        self.check_refused(outside)
        self.check_refused("/etc")
        self.check_refused("")
        self.check_refused("relative/path")

    def test_library_root_and_steamapps_refused(self):
        self.check_refused(self.paths["root"])
        self.check_refused(os.path.join(self.paths["root"], "steamapps"))
        self.check_refused(os.path.join(self.paths["root"], "steamapps", "compatdata"))
        self.check_refused(os.path.join(self.paths["root"], "steamapps", "workshop", "content"))

    def test_dotdot_refused(self):
        p = os.path.join(self.paths["root"], "steamapps", "compatdata", "..", "common", "x")
        self.check_refused(p)

    def test_not_a_direct_child(self):
        self.check_refused(os.path.join(self.paths["root"], "steamapps", "compatdata", "777", "f.dat"))

    def test_other_steamapps_folders_refused(self):
        os.makedirs(os.path.join(self.paths["root"], "steamapps", "temp", "1"))
        self.check_refused(os.path.join(self.paths["root"], "steamapps", "temp", "1"))
        self.check_refused(os.path.join(self.paths["root"], "userdata"))

    def test_symlink_escape_refused(self):
        outside = os.path.join(self.tmp, "outside")
        os.makedirs(outside)
        link = os.path.join(self.paths["root"], "steamapps", "compatdata", "31337")
        try:
            os.symlink(outside, link)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.check_refused(link)

    def test_symlinked_allowed_root_refused(self):
        outside = os.path.join(self.tmp, "elsewhere")
        os.makedirs(os.path.join(outside, "1"))
        lib = os.path.join(self.tmp, "lib3")
        os.makedirs(os.path.join(lib, "steamapps"))
        try:
            os.symlink(outside, os.path.join(lib, "steamapps", "compatdata"))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        libs, _ = steam.find_libraries([self.paths["root"]], [lib])
        with self.assertRaises(safety.UnsafePathError):
            safety.validate_target(os.path.join(lib, "steamapps", "compatdata", "1"), libs)

    def test_quarantine_dir_inside_data_folder_refused(self):
        with self.assertRaises(safety.UnsafePathError):
            safety.validate_quarantine_dir(
                os.path.join(self.paths["root"], "steamapps", "common", "q"), self.libs)

    def test_quarantine_refuses_outside_path_even_if_forged(self):
        outside = os.path.join(self.tmp, "precious")
        fakesteam.make_dir(outside)
        forged = scanner.Finding("orphan_compatdata", 1, "x", outside, 1, "high", "r",
                                 self.paths["root"])
        res = quarantine.quarantine([forged], self.libs)
        self.assertEqual(res.moved, [])
        self.assertEqual(len(res.errors), 1)
        self.assertTrue(os.path.exists(os.path.join(outside, "f.dat")))


class QuarantineTests(Base):
    def test_round_trip(self):
        f = self.find(777)
        orig = f.path
        res = quarantine.quarantine([f], self.libs)
        self.assertEqual(res.errors, [])
        self.assertFalse(os.path.exists(orig))
        self.assertEqual(len(res.moved), 1)
        qroot = os.path.join(self.paths["root"], "steamapps", ".slc-quarantine")
        self.assertTrue(res.locations[0].startswith(qroot))
        with open(os.path.join(res.locations[0], "manifest.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        item = m["items"][0]
        for key in ("original_path", "size_bytes", "kind", "appid", "timestamp"):
            self.assertIn(key, item)
        self.assertEqual(item["original_path"], orig)
        self.assertTrue(os.path.exists(os.path.join(res.locations[0], item["stored_name"], "f.dat")))

        batches = quarantine.list_batches(self.libs)
        self.assertEqual([b.batch_id for b in batches], [res.batch_id])
        restored, errors = quarantine.restore(batches[0], self.libs)
        self.assertEqual((restored, errors), ([orig], []))
        self.assertTrue(os.path.exists(os.path.join(orig, "f.dat")))
        self.assertEqual(quarantine.list_batches(self.libs)[0].items[0]["status"], "restored")

    def test_restore_refuses_overwrite(self):
        f = self.find(777)
        quarantine.quarantine([f], self.libs)
        os.makedirs(f.path)
        restored, errors = quarantine.restore(quarantine.list_batches(self.libs)[0], self.libs)
        self.assertEqual(restored, [])
        self.assertEqual(len(errors), 1)
        self.assertEqual(os.listdir(f.path), [])  # untouched

    def test_restore_rejects_tampered_manifest(self):
        res = quarantine.quarantine([self.find(777)], self.libs)
        mpath = os.path.join(res.locations[0], "manifest.json")
        with open(mpath, encoding="utf-8") as fh:
            m = json.load(fh)
        outside = os.path.join(self.tmp, "outside")
        os.makedirs(outside)
        m["items"][0]["original_path"] = outside
        with open(mpath, "w", encoding="utf-8") as fh:
            json.dump(m, fh)
        restored, errors = quarantine.restore(quarantine.list_batches(self.libs)[0], self.libs)
        self.assertEqual(restored, [])
        self.assertEqual(len(errors), 1)
        m["items"][0]["stored_name"] = "../../steamapps"
        with open(mpath, "w", encoding="utf-8") as fh:
            json.dump(m, fh)
        restored, errors = quarantine.restore(quarantine.list_batches(self.libs)[0], self.libs)
        self.assertEqual(restored, [])

    def test_multi_library_and_custom_dir(self):
        qdir = os.path.join(self.tmp, "myq")
        fs = [self.find(777), self.find(888)]
        res = quarantine.quarantine(fs, self.libs, quarantine_dir=qdir)
        self.assertEqual(res.errors, [])
        self.assertEqual(len(res.moved), 2)
        self.assertEqual(len(res.locations), 1)
        b = quarantine.list_batches(self.libs, qdir)
        self.assertEqual(len(b), 1)
        restored, errors = quarantine.restore(b[0], self.libs, only={"888"})
        self.assertEqual(len(restored), 1)
        self.assertTrue(os.path.exists(fs[1].path))
        self.assertFalse(os.path.exists(fs[0].path))

    def test_quarantine_dir_not_scanned(self):
        quarantine.quarantine([self.find(777)], self.libs)
        libs, _ = steam.find_libraries([self.paths["root"]])
        again = scanner.scan(libs)
        self.assertFalse(any(".slc-quarantine" in f.path for f in again.findings))


if __name__ == "__main__":
    unittest.main()
