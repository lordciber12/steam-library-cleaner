import importlib
import io
import os
import shutil
import sys
import tempfile
import time
import unittest
from unittest import mock

import fakesteam
from steam_library_cleaner import cli, i18n, safety

TK_BLOCKED = {"tkinter": None, "tkinter.ttk": None, "tkinter.font": None,
              "tkinter.messagebox": None}


class NoTkinterTests(unittest.TestCase):
    """Simulate a Python without tkinter: import works, main() explains and exits 1."""

    def setUp(self):
        self.addCleanup(i18n.set_language, "en")

    def import_without_tk(self):
        pkg = importlib.import_module("steam_library_cleaner")
        real = importlib.import_module("steam_library_cleaner.gui")
        self.addCleanup(setattr, pkg, "gui", real)  # importing sets the package attribute
        with mock.patch.dict(sys.modules, TK_BLOCKED):
            sys.modules.pop("steam_library_cleaner.gui", None)
            return importlib.import_module("steam_library_cleaner.gui")

    def test_import_fails_gracefully(self):
        mod = self.import_without_tk()
        self.assertIsNone(mod.tk)

    def test_main_prints_clear_message_and_returns_1(self):
        mod = self.import_without_tk()
        err = io.StringIO()
        with mock.patch("sys.stderr", err):
            code = mod.main(["--lang", "en"])
        self.assertEqual(code, 1)
        self.assertIn("tkinter", err.getvalue())
        self.assertIn("python3-tk", err.getvalue())

    def test_message_in_spanish(self):
        mod = self.import_without_tk()
        err = io.StringIO()
        with mock.patch("sys.stderr", err):
            self.assertEqual(mod.main(["--lang", "es"]), 1)
        self.assertIn("interfaz gráfica", err.getvalue())

    def test_cli_gui_flag_dispatches_to_gui_main(self):
        from steam_library_cleaner import gui
        with mock.patch.object(gui, "main", return_value=0) as m:
            self.assertEqual(cli.main(["--gui", "--no-animations"]), 0)
        m.assert_called_once_with(["--gui", "--no-animations"])


class HelperTests(unittest.TestCase):
    def test_animations_disabled(self):
        from steam_library_cleaner import gui
        self.assertTrue(gui.animations_disabled(True, {}))
        self.assertTrue(gui.animations_disabled(False, {"SLC_NO_ANIMATIONS": "1"}))
        self.assertFalse(gui.animations_disabled(False, {"SLC_NO_ANIMATIONS": "0"}))
        self.assertFalse(gui.animations_disabled(False, {}))

    def test_blend_and_rounded_points(self):
        from steam_library_cleaner import gui
        self.assertEqual(gui.blend("#000000", "#ffffff", 0), "#000000")
        self.assertEqual(gui.blend("#000000", "#ffffff", 1), "#ffffff")
        self.assertEqual(gui.blend("#000000", "#ffffff", 0.5), "#808080")
        self.assertEqual(len(gui.rounded_points(0, 0, 10, 10, 4)) % 2, 0)

    def test_parser(self):
        from steam_library_cleaner import gui
        a = gui.build_parser().parse_args(["--gui", "--no-animations", "--steam-root", "/x",
                                           "--library", "/a", "--lang", "es"])
        self.assertTrue(a.no_animations)
        self.assertEqual((a.steam_root, a.library, a.lang), ("/x", ["/a"], "es"))


def _tk_available():
    try:
        import tkinter
    except ImportError:
        return "tkinter is not installed"
    try:
        root = tkinter.Tk()
        root.destroy()
    except tkinter.TclError as exc:
        return "no display available (%s); try xvfb-run" % exc
    return None


_SKIP_REASON = _tk_available()


@unittest.skipIf(_SKIP_REASON, "GUI smoke test skipped: %s" % _SKIP_REASON)
class WindowSmokeTests(unittest.TestCase):
    def setUp(self):
        import tkinter
        from steam_library_cleaner import gui
        self.gui = gui
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.paths = fakesteam.build(self.tmp)
        p = mock.patch.object(safety, "is_steam_running", return_value=False)
        self.steam = p.start()
        self.addCleanup(p.stop)
        self.addCleanup(i18n.set_language, "en")
        i18n.set_language("en")
        self.root = tkinter.Tk()
        self.addCleanup(self._destroy)
        self.args = gui.build_parser().parse_args(
            ["--steam-root", self.paths["root"], "--lang", "en"] + self.extra_args())
        self.app = gui.create_app(self.root, self.args)
        self.dialogs = []
        self.answer = True
        self.app.ask_yes_no = lambda title, text: (self.dialogs.append(("ask", title, text)),
                                                   self.answer)[1]
        self.app.show_info = lambda title, text: self.dialogs.append(("info", title, text))
        self.app.show_error = lambda title, text: self.dialogs.append(("error", title, text))

    def extra_args(self):
        return ["--no-animations"]

    def _destroy(self):
        try:
            self.root.destroy()
        except Exception:
            pass

    def pump(self, until, timeout=10):
        end = time.time() + timeout
        while time.time() < end:
            self.root.update()
            if until():
                return True
            time.sleep(0.01)
        return False

    def scan(self):
        self.app.on_scan()
        self.assertTrue(self.pump(lambda: self.app.scanned_once and not self.app.model.scanning))

    def test_scan_shows_rows_and_total(self):
        self.scan()
        m = self.app.model
        self.assertTrue(m.findings)
        self.assertEqual(len(self.app.list.rows), len(m.findings))
        self.assertEqual(self.app.hero.shown, float(m.reclaimable_bytes))  # no animation: instant

    def test_toggle_updates_selection(self):
        self.scan()
        m = self.app.model
        f = m.findings[0]
        was = m.is_selected(f)
        self.app.on_toggle(f)
        self.assertNotEqual(m.is_selected(f), was)

    def test_confirmation_declined_changes_nothing(self):
        self.scan()
        self.answer = False
        paths = [f.path for f in self.app.model.selected_findings]
        self.app.on_quarantine()
        self.assertEqual(self.dialogs[0][0], "ask")
        self.assertIn("reversible", self.dialogs[0][2])
        self.assertIn("nothing is deleted", self.dialogs[0][2])
        self.assertTrue(all(os.path.isdir(p) for p in paths))

    def test_quarantine_then_restore(self):
        self.scan()
        paths = [f.path for f in self.app.model.selected_findings]
        self.app.on_quarantine()
        self.assertEqual([d[0] for d in self.dialogs], ["ask", "info"])
        self.assertTrue(all(not os.path.exists(p) for p in paths))
        self.app.show_tab("restore")
        self.assertTrue(self.app.batch_rows)
        self.app.batch_list.selection_set(0)
        self.app.batch_list.event_generate("<<ListboxSelect>>")
        self.root.update()
        first = self.app.batch_rows[0]
        self.app.on_restore()   # restores the selected batch via the confirmation dialog
        self.assertEqual(self.dialogs[-1][0], "info")
        self.assertEqual(self.dialogs[-2][0], "ask")
        self.app.refresh_batches()
        self.assertNotIn(first["id"] + first["path"],
                         [r["id"] + r["path"] for r in self.app.batch_rows if r["pending"]])
        for r in self.app.batch_rows:  # restore the rest (one batch per library)
            self.app.model.restore_batch(r["batch"])
        self.assertTrue(all(os.path.isdir(p) for p in paths))

    def test_refused_while_steam_running(self):
        self.steam.return_value = True
        self.scan()
        paths = [f.path for f in self.app.model.selected_findings]
        self.app.on_quarantine()
        self.assertEqual(self.dialogs[0][0], "error")
        self.assertTrue(all(os.path.isdir(p) for p in paths))

    def test_language_toggle_and_tabs(self):
        self.app.on_toggle_language()
        self.assertEqual(self.app.model.language, "es")
        self.assertEqual(self.app.btn_scan.text, i18n.MESSAGES["es"]["gui_scan"])
        self.app.on_toggle_language()
        self.assertEqual(self.app.btn_scan.text, i18n.MESSAGES["en"]["gui_scan"])
        for tab in ("restore", "clean"):
            self.app.show_tab(tab)
            self.root.update()

    def test_sort_and_bulk_buttons(self):
        self.scan()
        for key in ("name", "kind", "size"):
            self.app.on_sort(key)
        self.app.on_select_all()
        self.app.on_select_none()
        self.app.on_select_default()
        self.root.update()
        self.assertEqual(self.app.model.selected_bytes, self.app.model.reclaimable_bytes)

    def test_button_click_calls_command(self):
        calls = []
        btn = self.gui.CanvasButton(self.root, self.app.anim, self.app.fonts["btn"], "x",
                                    lambda: calls.append(1), width=80, height=30)
        btn.pack()
        self.root.update()
        btn.event_generate("<ButtonPress-1>", x=5, y=5)
        btn.event_generate("<ButtonRelease-1>", x=5, y=5)
        self.assertEqual(calls, [1])
        btn.set_enabled(False)
        btn.event_generate("<ButtonPress-1>", x=5, y=5)
        btn.event_generate("<ButtonRelease-1>", x=5, y=5)
        self.assertEqual(calls, [1])


@unittest.skipIf(_SKIP_REASON, "GUI smoke test skipped: %s" % _SKIP_REASON)
class AnimatedWindowTests(WindowSmokeTests):
    """Same checks with animations on, plus animation lifecycle."""

    def extra_args(self):
        return []

    def setUp(self):
        self._env = mock.patch.dict(os.environ)
        self._env.start()
        os.environ.pop("SLC_NO_ANIMATIONS", None)
        self.addCleanup(self._env.stop)
        WindowSmokeTests.setUp(self)

    def test_scan_shows_rows_and_total(self):
        self.scan()
        self.assertTrue(self.pump(lambda: self.app.anim.active == 0))
        self.assertEqual(self.app.hero.shown, float(self.app.model.reclaimable_bytes))
        self.assertEqual(self.app.list.bar_progress, 1.0)

    def test_animations_cancelled_on_destroy(self):
        self.scan()
        self.app.hero.set_scanning(True)
        self.root.update()
        self.assertGreater(self.app.anim.active, 0)
        self.root.destroy()
        self.assertEqual(self.app.anim.active, 0)

    def test_env_var_disables_animations(self):
        os.environ["SLC_NO_ANIMATIONS"] = "1"
        app = self.gui.create_app(self.root, self.args)
        self.assertFalse(app.anim.enabled)


if __name__ == "__main__":
    unittest.main()
