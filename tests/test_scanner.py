import json
import os
import shutil
import tempfile
import unittest

import fakesteam
from steam_library_cleaner import i18n, scanner, steam, report


class ScannerTests(unittest.TestCase):
    def setUp(self):
        i18n.set_language("en")
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.paths = fakesteam.build(self.tmp)

    def scan(self):
        libs, warnings = steam.find_libraries([self.paths["root"]])
        return libs, warnings, scanner.scan(libs)

    def by(self, result, kind):
        return dict((f.appid if f.appid is not None else f.name, f)
                    for f in result.findings if f.kind == kind)

    def test_libraries_from_vdf(self):
        libs, warnings, _ = self.scan()
        self.assertEqual(len(libs), 2)
        self.assertEqual(warnings, [])
        self.assertEqual(sorted(libs[0].manifests) + sorted(libs[1].manifests), [10, 20, 30])

    def test_orphan_compatdata_multi_library(self):
        _, _, r = self.scan()
        comp = self.by(r, scanner.KIND_COMPATDATA)
        # 10 and 20 have manifests (20 lives in the other library)
        self.assertEqual(sorted(comp), [777, 888, 2 ** 31 + 5])
        self.assertEqual(comp[777].confidence, "high")
        self.assertEqual(comp[777].name, "unknown")
        self.assertEqual(comp[777].size_bytes, 1000)
        self.assertTrue(comp[777].selected_by_default)

    def test_non_steam_id_low_and_not_default(self):
        _, _, r = self.scan()
        f = self.by(r, scanner.KIND_COMPATDATA)[2 ** 31 + 5]
        self.assertEqual(f.confidence, "low")
        self.assertFalse(f.selected_by_default)

    def test_shadercache(self):
        _, _, r = self.scan()
        self.assertEqual(list(self.by(r, scanner.KIND_SHADERCACHE)), [999])

    def test_leftover_common_and_steamworks_shared_ignored(self):
        _, _, r = self.scan()
        left = self.by(r, scanner.KIND_COMMON)
        self.assertEqual(list(left), ["OldGame"])
        self.assertEqual(left["OldGame"].confidence, "medium")

    def test_workshop_low_and_downloading(self):
        _, _, r = self.scan()
        ws = self.by(r, scanner.KIND_WORKSHOP)
        self.assertEqual(list(ws), [555])
        self.assertEqual(ws[555].confidence, "low")
        self.assertFalse(ws[555].selected_by_default)
        self.assertEqual(list(self.by(r, scanner.KIND_DOWNLOAD)), [444])

    def test_missing_install_dir_informational_only(self):
        _, _, r = self.scan()
        self.assertEqual([m["appid"] for m in r.missing_installdirs], [30])
        self.assertFalse(any("GhostDir" in f.path for f in r.findings))

    def test_sorted_by_size_desc(self):
        _, _, r = self.scan()
        sizes = [f.size_bytes for f in r.findings]
        self.assertEqual(sizes, sorted(sizes, reverse=True))

    def test_missing_library_downgrades(self):
        shutil.rmtree(self.paths["lib2"])
        libs, warnings, r = self.scan()
        self.assertTrue(any("not found" in w for w in warnings))
        orphans = [f for f in r.findings if f.kind == scanner.KIND_COMPATDATA]
        self.assertTrue(orphans)
        for f in orphans:
            self.assertEqual(f.confidence, "low")
            self.assertTrue(f.requires_force)
            self.assertFalse(f.selected_by_default)

    def test_malformed_acf_is_conservative(self):
        fakesteam.write(os.path.join(self.paths["lib2"], "steamapps", "appmanifest_4242.acf"),
                        '"AppState" { "appid" ')
        fakesteam.make_dir(os.path.join(self.paths["lib2"], "steamapps", "compatdata", "4242"))
        _, warnings, r = self.scan()
        # appid from the file name still counts as installed
        self.assertNotIn(4242, self.by(r, scanner.KIND_COMPATDATA))
        left = self.by(r, scanner.KIND_COMMON)["OldGame"]
        self.assertEqual(left.confidence, "low")
        self.assertTrue(left.requires_force)

    def test_symlink_not_followed_in_size_and_escape_skipped(self):
        outside = os.path.join(self.tmp, "outside")
        fakesteam.make_dir(outside, size=100000)
        comp = os.path.join(self.paths["root"], "steamapps", "compatdata")
        try:
            os.symlink(outside, os.path.join(comp, "31337"))
            os.symlink(outside, os.path.join(comp, "777", "link"))
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        _, _, r = self.scan()
        comp_f = self.by(r, scanner.KIND_COMPATDATA)
        self.assertNotIn(31337, comp_f)  # symlink escape is skipped
        self.assertTrue(any("symlink" in w for w in r.warnings))
        self.assertLess(comp_f[777].size_bytes, 2000)  # link target not counted

    def test_scan_changes_nothing(self):
        def snapshot():
            out = []
            for d, dirs, files in os.walk(self.tmp):
                out.extend(os.path.join(d, x) for x in dirs + files)
            return sorted(out)
        before = snapshot()
        self.scan()
        self.assertEqual(before, snapshot())

    def test_explicit_library_and_dedupe(self):
        libs, _ = steam.find_libraries([self.paths["root"]],
                                       [self.paths["lib2"], self.paths["root"]])
        self.assertEqual(len(libs), 2)

    def test_not_a_library_warns(self):
        libs, warnings = steam.find_libraries([], [os.path.join(self.tmp, "nope")])
        self.assertEqual(libs, [])
        self.assertTrue(warnings)

    def test_human_size(self):
        self.assertEqual(report.human_size(512), "512 B")
        self.assertEqual(report.human_size(1024 ** 3), "1.00 GB")

    def test_json_and_csv(self):
        _, _, r = self.scan()
        doc = json.loads(report.to_json(r))
        self.assertEqual(len(doc["findings"]), len(r.findings))
        for key in ("kind", "appid", "name", "path", "size_bytes", "confidence", "reason"):
            self.assertIn(key, doc["findings"][0])
        csv_text = report.to_csv(r.findings)
        self.assertEqual(len(csv_text.strip().splitlines()), len(r.findings) + 1)

    def test_table_spanish(self):
        _, _, r = self.scan()
        i18n.set_language("es")
        try:
            self.assertIn("Tamaño", report.render_table(r.findings))
        finally:
            i18n.set_language("en")


if __name__ == "__main__":
    unittest.main()
