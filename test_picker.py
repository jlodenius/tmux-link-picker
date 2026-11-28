import tempfile
import unittest
from pathlib import Path

from picker import hint_labels, hint_positions, pane_frame, visible_targets


class TargetsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cwd = Path(directory.name).resolve()

    def test_hints_mark_each_occurrence_and_strip_markdown_punctuation(self):
        url = "file:///tmp/slipp-map-styles.pCTqpR/index.html"
        rows = [f"[Preview]({url}).", f"Preview ({url})."]
        self.assertEqual(
            list(visible_targets(rows, rows, self.cwd)),
            [(0, 10, url, url), (1, 9, url, url)],
        )

    def test_soft_wrapped_url_has_one_hint_at_its_start(self):
        rows = ["a wide 測 https://ex", "ample.org/a(b)).  ", "next "]
        joined = ["a wide 測 https://example.org/a(b)).", "next"]
        url = "https://example.org/a(b)"
        self.assertEqual(
            list(visible_targets(rows, joined, self.cwd)), [(0, 10, url, url)]
        )

    def test_resolves_paths_and_keeps_quoted_punctuation(self):
        (self.cwd / "notes with spaces).").touch()
        (self.cwd / "test(1).py").touch()
        rows = ["Open (./test(1).py). or `notes with spaces).`"]
        self.assertEqual(
            [item[2:] for item in visible_targets(rows, rows, self.cwd)],
            [
                ("./test(1).py", str(self.cwd / "test(1).py")),
                ("notes with spaces).", str(self.cwd / "notes with spaces).")),
            ],
        )

    def test_preserves_explicit_url_punctuation_and_ipv6(self):
        url = "http://[::1]/foo?"
        rows = [f"<{url}>"]
        self.assertEqual(
            list(visible_targets(rows, rows, self.cwd)), [(0, 1, url, url)]
        )

    def test_hints_fit_without_overlapping(self):
        rows = ["https://a.org https://b.org"]
        targets = list(visible_targets(rows, rows, self.cwd))
        hints = list(hint_positions(rows, targets, len(rows[0])))
        self.assertEqual(
            [(key, col, label) for key, _, col, label, _ in hints],
            [("a", 0, "https://a.org"), ("s", 14, "https://b.org")],
        )

    def test_hint_keys_are_unique_and_unambiguous(self):
        names = list(hint_labels(40))[:40]
        self.assertEqual(len(set(names)), 40)
        self.assertTrue(all(len(name) == 2 for name in names))


class PaneFrameTest(unittest.TestCase):
    def test_keeps_background_across_text_and_blank_rows(self):
        green = "\x1b[48;2;32;54;33m"
        self.assertEqual(
            "".join(pane_frame([f"{green}one  ", "     ", "two  ", "\x1b[49mplain"])),
            f"\x1b[0m\x1b[2J\x1b[1;1H{green}one  "
            "\x1b[2;1H     \x1b[3;1Htwo  \x1b[4;1H\x1b[49mplain",
        )


if __name__ == "__main__":
    unittest.main()
