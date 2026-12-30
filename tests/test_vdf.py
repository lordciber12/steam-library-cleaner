import unittest

import fakesteam  # noqa: F401  (sets sys.path)
from steam_library_cleaner import vdf


class VdfTests(unittest.TestCase):
    def test_nested_and_quotes(self):
        d = vdf.parse('"A"\n{\n "k" "v"\n "n" { "x" "1" }\n}\n')
        self.assertEqual(d["A"]["k"], "v")
        self.assertEqual(d["A"]["n"]["x"], "1")

    def test_escapes_windows_path(self):
        d = vdf.parse(r'"p" { "path" "D:\\Games\\Steam \"x\"" }')
        self.assertEqual(d["p"]["path"], 'D:\\Games\\Steam "x"')

    def test_comments_bom_crlf(self):
        text = '\ufeff// comment\r\n"A"\r\n{\r\n\t"k"\t"v" // trailing\r\n}\r\n'
        self.assertEqual(vdf.parse(text), {"A": {"k": "v"}})

    def test_bytes_input_with_bom(self):
        self.assertEqual(vdf.parse(b'\xef\xbb\xbf"A" { "k" "v" }'), {"A": {"k": "v"}})

    def test_unquoted_tokens(self):
        self.assertEqual(vdf.parse("A { k v }"), {"A": {"k": "v"}})

    def test_malformed_never_raises(self):
        bad = ['"A" {', '"A" { "k"', '}}}', '"unterminated', '{', '"', '\\',
               '"A" { "k" "v', "", "\x00\x01\x02", '"a" "b" "c"', '"A" { { } }',
               None, 5, b"\xff\xfe\x00"]
        for text in bad:
            d, ok = vdf.parse_with_status(text)
            self.assertIsInstance(d, dict)
            if text:
                self.assertFalse(ok, repr(text))
        self.assertEqual(vdf.parse('"A" { "k" "v" '), {"A": {"k": "v"}})

    def test_status_ok(self):
        self.assertTrue(vdf.parse_with_status('"A" { "k" "v" }')[1])

    def test_get_ci(self):
        self.assertEqual(vdf.get_ci({"AppState": 1}, "appstate"), 1)
        self.assertIsNone(vdf.get_ci(None, "x"))

    def test_load_missing_file(self):
        self.assertEqual(vdf.load_file("/nonexistent/file.vdf"), ({}, False))


if __name__ == "__main__":
    unittest.main()
