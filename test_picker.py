import tempfile
import unittest
from pathlib import Path

from picker import candidates


class CandidatesTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cwd = Path(directory.name).resolve()

    def test_cleans_file_and_web_urls_from_markdown_and_plain_text(self):
        local = "file:///tmp/slipp-map-styles.pCTqpR/index.html"
        web = "https://example.org/report(1).html"
        text = f"[Preview]({local}).\n[Report]({web}).\nPreview ({local})."
        self.assertEqual(
            candidates(text, self.cwd), [("LINK", local, local), ("LINK", web, web)]
        )

    def test_preserves_explicit_url_punctuation_and_ipv6(self):
        url = "http://[::1]/foo?"
        self.assertEqual(candidates(f"<{url}>", self.cwd), [("LINK", url, url)])
        self.assertEqual(
            candidates("[Local](http://[::1]/a(b)).", self.cwd),
            [("LINK", "http://[::1]/a(b)", "http://[::1]/a(b)")],
        )

    def test_resolves_paths_and_preserves_real_filename_punctuation(self):
        folder = self.cwd / "src"
        folder.mkdir()
        plain = folder / "test(1).py"
        quoted = folder / "notes with spaces)."
        plain.touch()
        quoted.touch()
        self.assertEqual(
            candidates(
                "Open (./src/test(1).py). or `src/notes with spaces).`", self.cwd
            ),
            [
                ("PATH", "./src/test(1).py", str(plain)),
                ("PATH", "src/notes with spaces).", str(quoted)),
            ],
        )

    def test_ignores_non_targets(self):
        self.assertEqual(
            candidates("missing.txt javascript:alert(1) . .. / ~", self.cwd), []
        )

    def test_keeps_latest_label_for_duplicate_path(self):
        path = self.cwd / "README.md"
        path.touch()
        self.assertEqual(
            candidates(f"{path}\n./README.md", self.cwd),
            [("PATH", "./README.md", str(path))],
        )


if __name__ == "__main__":
    unittest.main()
