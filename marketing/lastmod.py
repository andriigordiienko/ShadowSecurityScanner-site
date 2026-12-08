"""Sets each sitemap <lastmod>, and each page's JSON-LD dateModified, to the
date the page's main content last changed in git.

"Main content" is what a reader or a search engine would call the page: its
<title>, meta description, JSON-LD and everything in <body> except the site
header, the breadcrumb trail and the site footer. A commit that only touches
the shared header or footer (a new link in the footer nav, say) does not move
the date, so a site-wide template change no longer marks every page as updated
on the same day. Google uses <lastmod> only while it stays accurate.

datePublished and dateModified entries are ignored when comparing versions, so
adding or writing them never counts as a content change.

Run in CI before the deploy, from a checkout with full history (fetch-depth 0).
A page with no git history keeps the date it already has. A page the release
sync changed in this run (uncommitted) gets today's date if its main content
differs from the last commit.
"""
from __future__ import annotations

import datetime
import hashlib
import re
import subprocess

from lib import ROOT, SITE

URL = re.compile(r"<url>\s*<loc>([^<]+)</loc>.*?</url>", re.S)
DATE_MODIFIED = re.compile(r'("dateModified":\s*")(\d{4}-\d{2}-\d{2})(")')
# Publication and modification dates are metadata about the content, not
# content: adding or rewriting them must not move the date.
_DATES = re.compile(r'"date(?:Published|Modified)":\s*"[^"]*",?')

_TITLE = re.compile(r"<title>.*?</title>", re.S)
_DESC = re.compile(r'<meta name="description"[^>]*>')
_JSONLD = re.compile(r'<script type="application/ld\+json">.*?</script>', re.S)
_BODY = re.compile(r"<body[^>]*>(.*)</body>", re.S)
_CHROME = [
    re.compile(r'<header class="site-header">.*?</header>', re.S),
    re.compile(r'<nav class="breadcrumbs".*?</nav>', re.S),
    re.compile(r'<footer class="site-footer">.*?</footer>', re.S),
]


def page_file(loc: str) -> str:
    path = loc[len(SITE):].lstrip("/")
    if path == "":
        return "index.html"
    return path + "index.html" if path.endswith("/") else path


def content_key(html: str | None) -> str | None:
    """A hash of the page's main content, or None when there is no page."""
    if html is None:
        return None
    parts = [m.group(0) for m in (_TITLE.search(html), _DESC.search(html)) if m]
    parts += _JSONLD.findall(html)
    body = _BODY.search(html)
    body = body.group(1) if body else html
    for chrome in _CHROME:
        body = chrome.sub("", body)
    parts.append(body)
    text = _DATES.sub("", "\n".join(parts))
    text = re.sub(r"\s+", " ", text).strip()
    return hashlib.sha256(text.encode()).hexdigest()


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def uncommitted() -> set:
    """Files changed in the working tree but not committed yet (the sync writes them)."""
    out = git("status", "--porcelain", "--untracked-files=all").stdout
    return {line[3:].strip() for line in out.splitlines() if line.strip()}


def at(rev: str, rel: str) -> str | None:
    """The file as it was in a commit, or None if it did not exist there."""
    r = git("show", f"{rev}:{rel}")
    return r.stdout if r.returncode == 0 else None


def last_change(rel: str, dirty: set, today: str) -> str | None:
    """Date of the newest commit that changed the page's main content."""
    if rel in dirty:
        path = ROOT / rel
        now = path.read_text() if path.exists() else None
        if content_key(now) != content_key(at("HEAD", rel)):
            return today
    log = [line.split(" ", 1) for line in
           git("log", "--format=%H %cs", "--", rel).stdout.splitlines() if " " in line]
    if not log:
        return None
    keys: dict[int, str | None] = {}

    def key(i: int) -> str | None:
        if i not in keys:
            keys[i] = content_key(at(log[i][0], rel))
        return keys[i]

    # log[0] is the newest commit that touched the file. The content changed in
    # log[i] when its version differs from the one before it, log[i + 1]; the
    # oldest commit created the page.
    for i in range(len(log)):
        if i == len(log) - 1 or key(i) != key(i + 1):
            return log[i][1]
    return log[-1][1]


def set_date_modified(rel: str, date: str) -> bool:
    """Writes the date into the page's JSON-LD dateModified, if it has one."""
    path = ROOT / rel
    if not path.exists():
        return False
    text = path.read_text()
    new = DATE_MODIFIED.sub(lambda m: m.group(1) + date + m.group(3), text)
    if new != text:
        path.write_text(new)
        return True
    return False


def main() -> bool:
    p = ROOT / "sitemap.xml"
    text = p.read_text()
    dirty = uncommitted()
    today = datetime.date.today().isoformat()
    pages_changed = []

    def fix(m: re.Match) -> str:
        block = m.group(0)
        rel = page_file(m.group(1))
        date = last_change(rel, dirty, today)
        if not date:
            return block
        if set_date_modified(rel, date):
            pages_changed.append(rel)
        if "<lastmod>" in block:
            return re.sub(r"<lastmod>[^<]*</lastmod>", f"<lastmod>{date}</lastmod>", block)
        return block.replace("</loc>", f"</loc>\n    <lastmod>{date}</lastmod>", 1)

    new = URL.sub(fix, text)
    if new != text:
        p.write_text(new)
        print("sitemap lastmod updated")
    if pages_changed:
        print(f"dateModified updated on {len(pages_changed)} page(s): {', '.join(pages_changed)}")
    return new != text or bool(pages_changed)


if __name__ == "__main__":
    main()
