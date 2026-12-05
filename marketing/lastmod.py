"""Sets each sitemap <lastmod> to the date the page's file last changed in git.

Run in CI before the deploy, from a checkout with full history (fetch-depth 0).
A page with no git history keeps the date it already has.
"""
from __future__ import annotations

import datetime
import re
import subprocess

from lib import ROOT, SITE

URL = re.compile(r"<url>\s*<loc>([^<]+)</loc>.*?</url>", re.S)


def page_file(loc: str) -> str:
    path = loc[len(SITE):].lstrip("/")
    if path == "":
        return "index.html"
    return path + "index.html" if path.endswith("/") else path


def uncommitted() -> set:
    """Files changed in the working tree but not committed yet (the sync writes them)."""
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"],
                         cwd=ROOT, capture_output=True, text=True).stdout
    return {line[3:].strip() for line in out.splitlines() if line.strip()}


def last_change(rel: str) -> str | None:
    out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", rel],
                         cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return out or None


def main() -> bool:
    p = ROOT / "sitemap.xml"
    text = p.read_text()
    dirty = uncommitted()
    today = datetime.date.today().isoformat()

    def fix(m: re.Match) -> str:
        block = m.group(0)
        rel = page_file(m.group(1))
        date = today if rel in dirty else last_change(rel)
        if not date:
            return block
        if "<lastmod>" in block:
            return re.sub(r"<lastmod>[^<]*</lastmod>", f"<lastmod>{date}</lastmod>", block)
        return block.replace("</loc>", f"</loc>\n    <lastmod>{date}</lastmod>", 1)

    new = URL.sub(fix, text)
    if new != text:
        p.write_text(new)
        print("sitemap lastmod updated")
    return new != text


if __name__ == "__main__":
    main()
