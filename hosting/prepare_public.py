"""Package an isolated, read-only snapshot of Anteprima's public static site."""
from __future__ import annotations
import argparse
import pathlib
import re
import shutil
import subprocess

ROOT_FILES = {
    "index.html", "archivio.html", "cerca.html", "consigli.html", "da-vedere.html",
    "chi-siamo.html", "contatti.html", "privacy.html", "pubblicita.html", "sostieni.html",
    "redazione-social.html", "404.html", "cerca.json", "rss.xml", "sitemap.xml",
    "news-sitemap.xml", "robots.txt", "favicon.ico", "manifest.webmanifest",
}
HTML_DIRS = {"notizie", "sezione", "argomenti", "settimana"}
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif", ".ico"}
REQUIRED = {"index.html", "privacy.html", "chi-siamo.html", "contatti.html",
            "rss.xml", "sitemap.xml", "news-sitemap.xml", "robots.txt", "cerca.json",
            "foto/anteprima-icon.png", "argomenti/index.html", "settimana/index.html"}
MAX_FILES = 20000
MAX_FILE_BYTES = 25 * 1024 * 1024
BEACON = re.compile(r'<script\b[^>]*\bsrc=["\']https://static\.cloudflareinsights\.com/beacon\.min\.js["\'][^>]*>\s*</script>', re.I)

def allowed(name: str) -> bool:
    path = pathlib.PurePosixPath(name)
    if path.is_absolute() or any(p in {"..", "."} or p.startswith(".") for p in path.parts):
        return False
    if len(path.parts) == 1:
        return name in ROOT_FILES or bool(re.fullmatch(r"google[0-9a-fA-F]+\.html", name))
    if path.parts[0] in HTML_DIRS:
        return path.suffix.lower() == ".html"
    return path.parts[0] == "foto" and path.suffix.lower() in IMAGE_SUFFIXES

def tracked(root: pathlib.Path) -> list[str]:
    raw = subprocess.check_output(["git", "-C", str(root), "ls-files", "-z"])
    return [p.decode("utf-8") for p in raw.split(b"\0") if p]

def package(root: pathlib.Path, output: pathlib.Path, *, production=False, publisher=None):
    root, output = root.resolve(), output.resolve()
    if output.exists():
        raise ValueError("Choose a new, empty output directory; no existing directory is overwritten.")
    if publisher and not re.fullmatch(r"pub-[0-9]{16}", publisher):
        raise ValueError("Use the real AdSense pub- plus 16 digits; never a placeholder.")
    names = sorted(set(p for p in tracked(root) if allowed(p)))
    missing = REQUIRED - set(names)
    if missing:
        raise ValueError("Public site incomplete: " + ", ".join(sorted(missing)))
    if not any(n.startswith("notizie/") for n in names):
        raise ValueError("No article pages.")
    count = len(names) + (2 if publisher else 1)
    if count > MAX_FILES:
        raise ValueError("Free tier asset limit exceeded.")
    size = 0
    for name in names:
        src = root / name
        if not src.is_file() or src.is_symlink() or not src.resolve().is_relative_to(root):
            raise ValueError("Unexpected or unsafe asset: " + name)
        if src.stat().st_size > MAX_FILE_BYTES:
            raise ValueError("Free tier individual asset limit exceeded: " + name)
        size += src.stat().st_size
    output.mkdir(parents=True, exist_ok=False)
    for name in names:
        src, dst = root / name, output / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not production and name.lower().endswith(".html"):
            dst.write_text(BEACON.sub("", src.read_text(encoding="utf-8")), encoding="utf-8")
        else:
            shutil.copyfile(src, dst)
    if publisher:
        # Ownership verification only, never an ad loader or auto-ads.
        home = output / "index.html"
        html = home.read_text(encoding="utf-8")
        if "</head>" not in html or "google-adsense-account" in html:
            raise ValueError("Unexpected homepage markup; inspect before adding verification.")
        home.write_text(html.replace("</head>", f'<meta name="google-adsense-account" content="ca-{publisher}">\n</head>', 1), encoding="utf-8")
        (output / "ads.txt").write_text(f"google.com, {publisher}, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")
    # Staging only: block indexing and do not send preview analytics to production.
    if not production:
        (output / "_headers").write_text("/*\n  X-Robots-Tag: noindex, nofollow\n", encoding="utf-8")
    print(f"{len(names)} public source assets, {size:,} bytes; preview={not production}")
    return names

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path.cwd())
    parser.add_argument("--output", type=pathlib.Path, default=pathlib.Path("dist-anteprima"))
    parser.add_argument("--production", action="store_true", help="Only after preview, policy and domain approval.")
    parser.add_argument("--publisher-id", help="Optional REAL AdSense pub-ID; does not load ads.")
    args = parser.parse_args()
    package(args.root, args.output, production=args.production, publisher=args.publisher_id)
