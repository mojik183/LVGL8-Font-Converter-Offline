import unittest
from app.converter import build_command


class CommandBuilderTests(unittest.TestCase):
    def test_builds_ranges_per_font(self):
        sources = [
            {"path": r"C:\fonts\Text.ttf", "ranges": ["0x20-0x7E"]},
            {"path": r"C:\fonts\Icons.ttf", "ranges": ["0xF001", "0xF010-0xF020"]},
        ]
        opts = {"size": 18, "bpp": 4, "output": r"C:\out\font.c", "align": 4}
        args = build_command(sources, opts, validate=False)
        self.assertEqual(args.count("--font"), 2)
        self.assertEqual(args.count("--range"), 3)
        self.assertIn("--format", args)
        self.assertIn("lvgl", args)

    def test_optional_flags(self):
        sources = [{"path": "font.ttf", "ranges": ["0x20-0x7E"]}]
        opts = {"size": 16, "bpp": 2, "output": "out.c",
                "no_compress": True, "no_kerning": True}
        args = build_command(sources, opts, validate=False)
        self.assertIn("--no-compress", args)
        self.assertIn("--no-kerning", args)


if __name__ == "__main__":
    unittest.main()
