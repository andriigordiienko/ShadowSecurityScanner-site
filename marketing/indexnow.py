"""Tells the search engines that use IndexNow (Bing, Yandex, Seznam, Naver, Yep
and others) which pages changed, so they recrawl them in hours, not weeks.

deploy.yml runs it twice:

  indexnow.py changed        in the build job, before the deploy: lists the
                             sitemap URLs whose page changed since the commit
                             that is live now, and writes them to GITHUB_OUTPUT
                             as urls=<JSON list>.
  indexnow.py stamp <file>   writes the commit being deployed into the
                             published sitemap.xml, as an XML comment, for the
                             next run's "changed".
  indexnow.py ping           after the deploy: posts the URLs in $URLS (that
                             JSON list) to the IndexNow API.

"changed" diffs the live commit (from the stamp; on the first run, $BEFORE_SHA,
the push's previous commit) against HEAD, plus what the release sync changed in
the working tree. With neither, it falls back to comparing <lastmod> dates
with the live sitemap. Neither step fails the deploy: a ping that does not go
through only means the search engines see the change on their next crawl.

Ownership: the site root holds <key>.txt, which contains the key itself. The
API fetches that file to check that the ping comes from the site.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from lastmod import page_file, uncommitted
from lib import ROOT, SITE, gh_output, http, log, warn

ENDPOINT = "https://api.indexnow.org/indexnow"
KEY_FILE = re.compile(r"^[0-9a-f]{32}\.txt$")
URL = re.compile(r"<url>\s*<loc>([^<]+)</loc>(?:\s*<lastmod>([^<]*)</lastmod>)?", re.S)
STAMP = re.compile(r"<!-- deployed from ([0-9a-f]{40}) -->")


def key() -> str:
    files = [p for p in ROOT.iterdir() if KEY_FILE.match(p.name)]
    if len(files) != 1:
        raise ValueError(f"expected one IndexNow key file in the site root, found {len(files)}")
    k = files[0].read_text().strip()
    if files[0].name != k + ".txt":
        raise ValueError(f"{files[0].name} does not hold its own key")
    return k


def lastmods(xml: str) -> dict:
    return {loc.strip(): (mod or "").strip() for loc, mod in URL.findall(xml)}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def changed() -> list:
    key()  # a missing or wrong key file would make every ping fail
    new = lastmods((ROOT / "sitemap.xml").read_text())
    live_xml = http("GET", f"{SITE}/sitemap.xml", timeout=30)[1].decode("utf-8", "replace")
    live = lastmods(live_xml)
    if not live:
        raise ValueError("the live sitemap lists no URLs")
    m = STAMP.search(live_xml)
    since = m.group(1) if m else os.environ.get("BEFORE_SHA", "").strip()
    if since and set(since) != {"0"}:
        try:
            files = set(git("diff", "--name-only", since, "HEAD").splitlines()) | uncommitted()
            log(f"IndexNow: pages changed since {since[:12]}")
            return sorted(u for u in new if u not in live or page_file(u) in files)
        except subprocess.CalledProcessError as e:
            warn(f"IndexNow: no diff against {since[:12]} ({e.stderr.strip()}); comparing sitemap dates")
    return sorted(u for u, mod in new.items() if live.get(u) != mod)


def stamp(path: str) -> None:
    p = Path(path)
    s = p.read_text()
    head = git("rev-parse", "HEAD").strip()
    if not s.startswith("<?xml") or "?>\n" not in s:
        raise ValueError(f"{path} does not start with an XML declaration")
    p.write_text(s.replace("?>\n", f"?>\n<!-- deployed from {head} -->\n", 1))
    log(f"IndexNow: stamped {path} with {head[:12]}")


def ping(urls: list) -> None:
    if not urls:
        log("IndexNow: no changed pages")
        return
    k = key()
    body = {"host": SITE.split("://", 1)[1], "key": k, "keyLocation": f"{SITE}/{k}.txt",
            "urlList": urls[:10000]}
    status = http("POST", ENDPOINT, json_body=body,
                  headers={"Content-Type": "application/json; charset=utf-8"}, timeout=30)[0]
    log(f"IndexNow: HTTP {status} for {len(urls)} URL(s)")


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if cmd == "changed":
            urls = changed()
            for u in urls:
                log(f"  changed: {u}")
            log(f"IndexNow: {len(urls)} changed page(s)")
            gh_output(urls=json.dumps(urls))
        elif cmd == "stamp" and len(sys.argv) == 3:
            stamp(sys.argv[2])
        elif cmd == "ping":
            ping(json.loads(os.environ.get("URLS") or "[]"))
        else:
            sys.exit("usage: indexnow.py changed | stamp <sitemap.xml> | ping")
    except Exception as e:  # never fail the deploy over a notification
        warn(f"IndexNow {cmd}: {e}")
        if cmd == "changed":
            gh_output(urls="[]")


if __name__ == "__main__":
    main()
