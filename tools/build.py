"""Build the website and the downloads into dist/. Needs only Python 3.

index.html is the single source of the app. From it this makes:
  dist/                        the website for GitHub Pages
  dist/PlaceMap_portable.html  the page as one file, fonts included
  dist/PlaceMap.bat            the one-click Windows launcher with the page inside
"""
import base64
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"


def build():
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    if page.count("@@PROJECT@@") != 1:
        raise SystemExit("index.html must contain the project placeholder exactly once")

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for folder in ("fonts", "icons", "demo"):
        shutil.copytree(ROOT / folder, DIST / folder)
    for name in ("index.html", "manifest.webmanifest"):
        shutil.copy(ROOT / name, DIST / name)

    def inline(match):
        data = base64.b64encode((ROOT / match[1]).read_bytes()).decode()
        return f"url(data:font/woff2;base64,{data})"

    single, fonts = re.subn(r"url\((fonts/[\w-]+\.woff2)\)", inline, page)
    if not fonts:
        raise SystemExit("no fonts were found in index.html")
    # These only make sense on the website.
    single = re.sub(r"<!-- web -->.*?<!-- /web -->\n?", "", single, flags=re.S)
    (DIST / "PlaceMap_portable.html").write_text(single, encoding="utf-8", newline="\n")

    head = (ROOT / "launcher" / "launcher-head.bat").read_text(encoding="utf-8")
    if "<!DOCTYPE html>" in head:
        raise SystemExit("the launcher head must not contain the page's first line")
    (DIST / "PlaceMap.bat").write_text(head + single, encoding="utf-8", newline="\r\n")

    offline = [p for p in sorted(DIST.rglob("*")) if p.suffix in (".html", ".woff2", ".png", ".svg", ".webmanifest", ".kicad_pcb") and p.name != "PlaceMap_portable.html"]
    worker = (ROOT / "sw.js").read_text(encoding="utf-8")
    digest = hashlib.sha256(worker.encode())
    for p in offline:
        digest.update(p.read_bytes())
    files = ["./"] + [p.relative_to(DIST).as_posix() for p in offline]
    worker = worker.replace("@@VERSION@@", digest.hexdigest()[:12]).replace("/*@@FILES@@*/['./']", json.dumps(files))
    (DIST / "sw.js").write_text(worker, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    build()
    for p in sorted(DIST.rglob("*")):
        if p.is_file():
            print(f"{p.stat().st_size:>9}  {p.relative_to(DIST).as_posix()}")
