import os
import shutil
import tempfile
import threading
import unittest
from unittest import mock

import fakesteam
from steam_library_cleaner import gui_model, i18n, safety, scanner
from steam_library_cleaner.gui_model import (GuiModel, SteamRunningError,
                                             count_up_value, ease_out_cubic, size_parts)


class EasingTests(unittest.TestCase):
    def test_ease_out_cubic_endpoints_and_clamp(self):
        self.assertEqual(ease_out_cubic(0), 0.0)
        self.assertEqual(ease_out_cubic(1), 1.0)
        self.assertEqual(ease_out_cubic(-5), 0.0)
        self.assertEqual(ease_out_cubic(7), 1.0)

    def test_ease_out_cubic_monotonic_and_fast_start(self):
        vals = [ease_out_cubic(i / 20.0) for i in range(21)]
        self.assertEqual(vals, sorted(vals))
        self.assertGreater(ease_out_cubic(0.5), 0.5)

    def test_count_up_value(self):
        self.assertEqual(count_up_value(0, 100, 0, 1.0), 0.0)
        self.assertEqual(count_up_value(0, 100, 1.0, 1.0), 100.0)
        self.assertEqual(count_up_value(0, 100, 5.0, 1.0), 100.0)
        self.assertEqual(count_up_value(10, 20, 0.0, 0), 20.0)   # instant
        mid = count_up_value(0, 100, 0.5, 1.0)
        self.assertTrue(50 < mid < 100)
        self.assertEqual(count_up_value(100, 0, 1.0, 1.0), 0.0)  # counts down too

    def test_size_parts(self):
        self.assertEqual(size_parts(0), ("0", "B"))
        self.assertEqual(size_parts(2048), ("2.00", "KB"))
        self.assertEqual(size_parts(3 * 1024 ** 3), ("3.00", "GB"))
        self.assertEqual(size_parts(-5), ("0", "B"))


class ModelBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.paths = fakesteam.build(self.tmp)
        self.steam_running = mock.patch.object(safety, "is_steam_running", return_value=False)
        self.steam_mock = self.steam_running.start()
        self.addCleanup(self.steam_running.stop)
        self.addCleanup(i18n.set_language, "en")
        i18n.set_language("en")
        self.model = GuiModel(steam_root=self.paths["root"])


class ScanAndSelectionTests(ModelBase):
    def test_scan_sync_and_default_selection(self):
        self.model.scan_sync()
        self.assertTrue(self.model.findings)
        for f in self.model.findings:
            self.assertEqual(self.model.is_selected(f), f.selected_by_default)
        lows = [f for f in self.model.findings if f.confidence == "low"]
        self.assertTrue(lows)
        self.assertFalse(any(self.model.is_selected(f) for f in lows))
        self.assertEqual(self.model.reclaimable_bytes,
                         sum(f.size_bytes for f in self.model.findings if f.selected_by_default))
        self.assertEqual(self.model.selected_bytes, self.model.reclaimable_bytes)
        self.assertGreaterEqual(self.model.total_bytes, self.model.reclaimable_bytes)

    def test_toggle_and_bulk_selection(self):
        self.model.scan_sync()
        low = [f for f in self.model.findings if f.confidence == "low"][0]
        self.assertTrue(self.model.toggle(low))
        self.assertTrue(self.model.is_selected(low))
        self.model.toggle(low)
        self.assertFalse(self.model.is_selected(low))
        self.model.select_all()
        self.assertEqual(len(self.model.selection), len(self.model.findings))
        self.model.select_none()
        self.assertEqual(self.model.selected_bytes, 0)
        self.model.select_default()
        self.assertEqual(self.model.selected_bytes, self.model.reclaimable_bytes)

    def test_forced_findings_not_selectable_without_force(self):
        os.makedirs(os.path.join(self.tmp, "Gone"))  # unrelated
        fakesteam.make_libraryfolders(self.paths["root"],
                                      [self.paths["root"], self.paths["lib2"],
                                       os.path.join(self.tmp, "Unmounted")])
        self.model.scan_sync()
        forced = [f for f in self.model.findings if f.requires_force]
        self.assertTrue(forced)
        for f in forced:
            self.assertFalse(self.model.is_selected(f))
            self.assertFalse(self.model.set_selected(f, True))
        self.model.select_all()
        self.assertFalse(any(self.model.is_selected(f) for f in forced))
        self.model.select_all(force=True)
        self.assertTrue(all(self.model.is_selected(f) for f in forced))
        self.model.drop_unselectable(False)
        self.assertFalse(any(self.model.is_selected(f) for f in forced))

    def test_bar_fractions_relative_to_largest(self):
        self.model.scan_sync()
        fr = self.model.bar_fractions()
        self.assertEqual(max(fr), 1.0)
        self.assertTrue(all(0.0 <= x <= 1.0 for x in fr))
        biggest = max(self.model.findings, key=lambda f: f.size_bytes)
        self.assertEqual(self.model.bar_fraction(biggest), 1.0)
        small = min(self.model.findings, key=lambda f: f.size_bytes)
        self.assertAlmostEqual(self.model.bar_fraction(small),
                               small.size_bytes / float(biggest.size_bytes))

    def test_bar_fraction_empty_model(self):
        self.assertEqual(self.model.bar_fractions(), [])
        f = scanner.Finding("orphan_compatdata", 1, "x", "/nowhere", 0, "high", "r", "/l")
        self.assertEqual(self.model.bar_fraction(f), 0.0)

    def test_sorting(self):
        self.model.scan_sync()
        sizes = [f.size_bytes for f in self.model.findings]
        self.assertEqual(sizes, sorted(sizes, reverse=True))
        self.model.sort("name")
        names = [gui_model.display_name(f).lower() for f in self.model.findings]
        self.assertEqual(names, sorted(names))
        self.model.sort("kind")
        kinds = [f.kind for f in self.model.findings]
        self.assertEqual(kinds, sorted(kinds))
        self.model.sort("size", reverse=True)
        sizes = [f.size_bytes for f in self.model.findings]
        self.assertEqual(sizes, sorted(sizes))
        with self.assertRaises(ValueError):
            self.model.sort("nope")

    def test_no_steam_found_gives_warning_not_crash(self):
        m = GuiModel(steam_root=os.path.join(self.tmp, "nothing-here"))
        m.scan_sync()
        self.assertEqual(m.findings, [])
        self.assertTrue(m.warnings)


class AsyncScanTests(ModelBase):
    def test_scan_async_runs_in_background_and_calls_back(self):
        done = threading.Event()
        box = {}

        def on_done(result):
            box["thread"] = threading.current_thread()
            box["n"] = len(result.findings)
            done.set()
        th = self.model.scan_async(on_done)
        self.assertTrue(done.wait(10))
        th.join(5)
        self.assertIsNot(box["thread"], threading.main_thread())
        self.assertEqual(box["n"], len(self.model.findings))
        self.assertFalse(self.model.scanning)

    def test_scan_async_error_callback(self):
        done = threading.Event()
        errs = []
        with mock.patch.object(scanner, "scan", side_effect=RuntimeError("boom")):
            self.model.scan_async(lambda r: done.set(),
                                  lambda e: (errs.append(e), done.set()))
            self.assertTrue(done.wait(10))
        self.assertEqual(str(errs[0]), "boom")
        self.assertFalse(self.model.scanning)

    def test_superseded_scan_is_dropped(self):
        gate = threading.Event()
        calls = []
        started = threading.Event()
        real = scanner.scan

        def slow(libs):
            if not calls:
                calls.append(1)
                started.set()
                gate.wait(10)
            return real(libs)
        with mock.patch.object(scanner, "scan", side_effect=slow):
            first_done = []
            second = threading.Event()
            t1 = self.model.scan_async(lambda r: first_done.append(r))
            self.assertTrue(started.wait(10))
            self.model.scan_async(lambda r: second.set())
            self.assertTrue(second.wait(10))
            gate.set()
            t1.join(10)
        self.assertEqual(first_done, [])


class QuarantineTests(ModelBase):
    def test_plan_skips_forced_without_force(self):
        self.model.scan_sync()
        forced = scanner.Finding("orphan_compatdata", 9, "x", "/p", 1, "low", "r",
                                 self.paths["root"], requires_force=True)
        self.model.findings.append(forced)
        self.model.selection.add(forced.path)
        plan = self.model.plan(force=False)
        self.assertIn(forced, plan.skipped_force)
        self.assertNotIn(forced, plan.items)
        self.assertIn(forced, self.model.plan(force=True).items)

    def test_execute_moves_to_quarantine_never_deletes(self):
        self.model.scan_sync()
        chosen = self.model.selected_findings
        self.assertTrue(chosen)
        res = self.model.execute()
        self.assertEqual(len(res.moved), len(chosen))
        self.assertFalse(res.errors)
        for f, dst in res.moved:
            self.assertFalse(os.path.exists(f.path))
            self.assertTrue(os.path.isdir(dst))      # kept, not deleted
            self.assertIn(".slc-quarantine", dst)
            self.assertNotIn(f, self.model.findings)
        self.assertEqual(self.model.selection, set())

    def test_execute_refuses_when_steam_running(self):
        self.steam_mock.return_value = True
        self.model.scan_sync()
        before = [f.path for f in self.model.selected_findings]
        with self.assertRaises(SteamRunningError):
            self.model.execute()
        self.assertTrue(all(os.path.isdir(p) for p in before))
        res = self.model.execute(force=True)   # explicit force is allowed
        self.assertTrue(res.moved)

    def test_execute_with_nothing_selected_is_noop(self):
        self.steam_mock.return_value = True
        self.model.scan_sync()
        self.model.select_none()
        res = self.model.execute()
        self.assertEqual((res.moved, res.errors), ([], []))

    def test_unsafe_path_rejected_by_core_guards(self):
        outside = os.path.join(self.tmp, "outside")
        fakesteam.make_dir(outside)
        self.model.scan_sync()
        bad = scanner.Finding("orphan_compatdata", 5, "x", outside, 1, "high", "r",
                              self.paths["root"])
        self.model.findings.append(bad)
        self.model.selection = {bad.path}
        res = self.model.execute()
        self.assertEqual(res.moved, [])
        self.assertEqual(len(res.errors), 1)
        self.assertTrue(os.path.isdir(outside))

    def test_batches_and_restore_roundtrip(self):
        self.model.scan_sync()
        res = self.model.execute()
        originals = [f.path for f, _ in res.moved]
        rows = self.model.batches()
        self.assertTrue(rows)
        self.assertEqual(sum(r["pending"] for r in rows), len(originals))
        restored = []
        for r in rows:
            ok, errors = self.model.restore_batch(r["batch"])
            restored += ok
            self.assertFalse(errors)
        self.assertEqual(sorted(restored), sorted(originals))
        self.assertTrue(all(os.path.isdir(p) for p in originals))
        self.assertEqual(sum(r["pending"] for r in self.model.batches()), 0)

    def test_restore_refused_when_steam_running(self):
        self.model.scan_sync()
        self.model.execute()
        self.steam_mock.return_value = True
        batch = self.model.batches()[0]["batch"]
        with self.assertRaises(SteamRunningError):
            self.model.restore_batch(batch)


class LanguageTests(ModelBase):
    def test_toggle_language(self):
        self.model.set_language("en")
        en = self.model.t("gui_scan")
        self.assertEqual(self.model.toggle_language(), "es")
        es = self.model.t("gui_scan")
        self.assertNotEqual(en, es)
        self.assertEqual(self.model.toggle_language(), "en")

    def test_gui_keys_present_in_both_languages(self):
        en = set(k for k in i18n.MESSAGES["en"] if k.startswith("gui_"))
        es = set(k for k in i18n.MESSAGES["es"] if k.startswith("gui_"))
        self.assertTrue(en)
        self.assertEqual(en, es)

    def test_model_module_does_not_import_tkinter(self):
        with open(gui_model.__file__, encoding="utf-8") as fh:
            src = fh.read()
        self.assertNotIn("import tkinter", src)
        self.assertNotIn("from tkinter", src)


if __name__ == "__main__":
    unittest.main()
