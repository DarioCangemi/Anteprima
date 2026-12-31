import pathlib
import subprocess
import tempfile
import unittest
from prepare_public import package, REQUIRED

class TestPackage(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name) / "repo"
        self.root.mkdir()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        for name in REQUIRED | {"notizie/prova.html", "foto/prova.webp", "articles.json", "scrivi.txt",
                                "feeds.json", "redazione/private.html", "update.py", ".env", "foto/segreto.txt"}:
            f = self.root / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text('<html><head><script defer src="https://static.cloudflareinsights.com/beacon.min.js"></script></head></html>' if name.endswith(".html") else "test")
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True)

    def test_preview_allowlist(self):
        out = self.root / "dist"
        package(self.root, out)
        for name in ("articles.json", "scrivi.txt", "feeds.json", "redazione/private.html", "update.py", ".env", "foto/segreto.txt", "ads.txt"):
            self.assertFalse((out / name).exists(), name)
        self.assertTrue((out / "notizie/prova.html").exists())
        self.assertNotIn("beacon.min.js", (out / "index.html").read_text())
        self.assertIn("noindex", (out / "_headers").read_text())
        with self.assertRaises(ValueError):
            package(self.root, out)

    def test_real_id_only(self):
        with self.assertRaises(ValueError):
            package(self.root, self.root / "bad", publisher="pub-placeholder")
        out = self.root / "prod"
        package(self.root, out, production=True, publisher="pub-1234567890123456")
        self.assertIn("ca-pub-1234567890123456", (out / "index.html").read_text())
        self.assertNotIn("adsbygoogle", (out / "index.html").read_text())
        self.assertIn("DIRECT", (out / "ads.txt").read_text())
        self.assertFalse((out / "_headers").exists())

    def test_incomplete(self):
        subprocess.run(["git", "-C", str(self.root), "rm", "-f", "privacy.html"], check=True, stdout=subprocess.DEVNULL)
        with self.assertRaises(ValueError):
            package(self.root, self.root / "invalid")

if __name__ == "__main__":
    unittest.main()
