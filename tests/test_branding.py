"""Branding assets: SVG well-formedness, generators are deterministic, PNG is valid."""

import glob
import importlib.util
import os
import re
import struct
import sys
import tempfile
import unittest
import xml.dom.minidom
import zlib

import fakesteam  # noqa: F401  (puts src/ on sys.path)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, "scripts", name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def svg_files():
    return sorted(glob.glob(os.path.join(ROOT, "assets", "*.svg"))
                  + glob.glob(os.path.join(ROOT, "docs", "images", "*.svg")))


class SvgTests(unittest.TestCase):
    def test_expected_files_exist(self):
        for rel in ("assets/logo.svg", "assets/logo-dark.svg", "assets/banner.svg", "assets/social-preview.svg"):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, rel)), rel)
        for kind in ("main", "quarantine", "restore"):
            for lang in ("en", "es"):
                rel = "docs/images/mockup-%s-%s.svg" % (kind, lang)
                self.assertTrue(os.path.isfile(os.path.join(ROOT, rel)), rel)

    def test_all_svgs_are_wellformed_and_self_contained(self):
        files = svg_files()
        self.assertGreaterEqual(len(files), 9)
        for path in files:
            with self.subTest(path=os.path.basename(path)):
                with open(path, "rb") as fh:
                    raw = fh.read()
                dom = xml.dom.minidom.parseString(raw)  # raises if malformed
                self.assertEqual(dom.documentElement.tagName, "svg")
                self.assertEqual(dom.documentElement.getAttribute("xmlns"), "http://www.w3.org/2000/svg")
                body = raw.decode("utf-8").replace("http://www.w3.org/2000/svg", "")
                self.assertNotIn("http://", body)   # no external references
                self.assertNotIn("https://", body)
                self.assertNotIn("<image", body)
                self.assertNotIn("@import", body)
                self.assertNotIn("<script", body)

    def test_banner_has_both_languages(self):
        with open(os.path.join(ROOT, "assets", "banner.svg"), encoding="utf-8") as fh:
            s = fh.read()
        self.assertIn("Reclaim space safely", s)
        self.assertIn("Recupera espacio", s)


class MockupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_script("make_mockups")

    def test_deterministic(self):
        self.assertEqual(self.mod.build_all(), self.mod.build_all())

    def test_committed_files_match_generator(self):
        for name, svg in self.mod.build_all().items():
            with self.subTest(name=name):
                with open(os.path.join(ROOT, "docs", "images", name), encoding="utf-8", newline="") as fh:
                    self.assertEqual(fh.read(), svg, "run: python3 scripts/make_mockups.py")

    def test_labelled_as_mockup_in_both_languages(self):
        files = self.mod.build_all()
        self.assertIn("ILLUSTRATIVE MOCKUP", files["mockup-main-en.svg"])
        self.assertIn("NOT A REAL SCREENSHOT", files["mockup-restore-en.svg"])
        self.assertIn("MOCKUP ILUSTRATIVO", files["mockup-main-es.svg"])
        self.assertIn("NO ES UNA CAPTURA REAL", files["mockup-quarantine-es.svg"])

    def test_cli_writes_files_and_restores_language(self):
        from steam_library_cleaner import i18n
        i18n.set_language("es")
        self.addCleanup(i18n.set_language, "en")
        with tempfile.TemporaryDirectory() as d:
            old = sys.stdout
            sys.stdout = open(os.devnull, "w")
            try:
                self.assertEqual(self.mod.main(["--out", d]), 0)
            finally:
                sys.stdout.close()
                sys.stdout = old
            self.assertEqual(len(os.listdir(d)), 6)
        self.assertEqual(i18n.get_language(), "es")

    def test_palette_matches_gui(self):
        from steam_library_cleaner import gui
        for name in ("BG", "SURFACE", "SURFACE_HI", "BORDER", "TEXT", "MUTED", "BLUE", "TEAL",
                     "RED", "AMBER", "TRACK", "CONF_COLOR", "KIND_COLOR"):
            self.assertEqual(getattr(self.mod, name), getattr(gui, name), name)


class IconTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_script("make_assets")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = os.path.join(cls.tmp.name, "icon.png")
        cls.data = cls.mod.make_icon(cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def parse(self, data):
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        pos, chunks = 8, []
        while pos < len(data):
            length, = struct.unpack(">I", data[pos:pos + 4])
            tag = data[pos + 4:pos + 8]
            body = data[pos + 8:pos + 8 + length]
            crc, = struct.unpack(">I", data[pos + 8 + length:pos + 12 + length])
            self.assertEqual(crc, zlib.crc32(tag + body) & 0xffffffff, tag)
            chunks.append((tag, body))
            pos += 12 + length
        self.assertEqual(pos, len(data))
        return chunks

    def test_valid_256_rgba_png(self):
        chunks = self.parse(self.data)
        self.assertEqual([c[0] for c in chunks][0], b"IHDR")
        self.assertEqual(chunks[-1][0], b"IEND")
        w, h, depth, ctype = struct.unpack(">IIBB", chunks[0][1][:10])
        self.assertEqual((w, h, depth, ctype), (256, 256, 8, 6))
        raw = zlib.decompress(b"".join(b for t, b in chunks if t == b"IDAT"))
        self.assertEqual(len(raw), 256 * (1 + 256 * 4))
        self.assertEqual(raw[1:5], b"\x00\x00\x00\x00")   # transparent outside the rounded tile
        mid = 128 * (1 + 256 * 4) + 1 + 128 * 4
        self.assertEqual(raw[mid + 3], 255)               # opaque in the middle

    def test_committed_icon_is_valid_and_matches_generator(self):
        with open(os.path.join(ROOT, "assets", "icon.png"), "rb") as fh:
            committed = fh.read()
        self.parse(committed)
        self.assertEqual(committed, self.data, "run: python3 scripts/make_assets.py")


class GuiIconFallbackTests(unittest.TestCase):
    def test_find_icon_in_repo_and_missing(self):
        from steam_library_cleaner import gui
        path = gui.find_icon()
        self.assertTrue(path and os.path.isfile(path))
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(gui.find_icon([d]))
            self.assertFalse(gui.apply_window_icon(object(), [d]))   # no icon: quiet no-op

    def test_apply_window_icon_survives_bad_image(self):
        from steam_library_cleaner import gui
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "icon.png"), "wb") as fh:
                fh.write(b"not a png")
            self.assertFalse(gui.apply_window_icon(object(), [d]))   # tk missing or load fails: False


class ReadmeTests(unittest.TestCase):
    def test_readme_images_exist_and_mockups_are_labelled(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as fh:
            readme = fh.read()
        refs = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", readme)
        refs = [r for r in refs if not r.startswith("https://img.shields.io/")]  # remote badges
        self.assertTrue(refs)
        for ref in refs:
            self.assertFalse(ref.startswith("http"), ref)
            self.assertTrue(os.path.isfile(os.path.join(ROOT, ref)), ref)
        self.assertIn("illustrative mockups, not real screenshots", readme.lower())
        self.assertIn("mockups ilustrativos, no capturas reales", readme.lower())


if __name__ == "__main__":
    unittest.main()
