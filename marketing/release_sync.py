"""Keeps the site in step with the public releases and announces new ones.

- index.html JSON-LD softwareVersion  → latest release
- llms.txt "Latest release" line      → latest release + date
- /changelog/                         → every release with its notes
- /download/ checksums table         → SHA-256 of each file of the latest release
- direct download links               → pinned to the latest release's tag
- sitemap.xml                         → lastmod for / and /changelog/
- outbox                              → one announcement per new release
"""
from __future__ import annotations

import os
import re

from lib import (PUBLIC_REPO, ROOT, SITE, CONFIG, cta, enqueue_post, esc, github, load_state,
                 log, md_to_html, now, page, parse_ts, save_state, sitemap_upsert,
                 write_if_changed)

# Pages marked up as <span data-latest-version>…</span> show the latest version.
VERSION_SPAN = re.compile(r"(<span data-latest-version>)[^<]*(</span>)")

PLACEHOLDER = re.compile(r"^\s*Automated build of ", re.I)

# The tag is written into pages as the version, so only a plain version number is
# accepted. A release tagged any other way is left off the site.
VERSION_TAG = re.compile(r"v\d+(\.\d+){1,3}")

# /download/ lists the SHA-256 of each file of the latest release between these
# markers, from the digest GitHub computes for every release asset
# ("sha256:<hex>"). Names and digests are written into the page only when they
# have the expected form.
CHECKSUMS = re.compile(r"(<!--release-checksums-->).*?(<!--/release-checksums-->)", re.S)
DIGEST = re.compile(r"sha256:([0-9a-f]{64})")
ASSET_NAME = re.compile(r"[A-Za-z0-9._-]+")
ASSET_ORDER = ("windows-amd64", "windows-arm64", "macos-arm64", "linux-amd64", "linux-arm64")


def releases() -> list:
    rels = github(f"repos/{PUBLIC_REPO}/releases?per_page=100")
    rels = [r for r in rels if not r["draft"] and not r["prerelease"]
            and VERSION_TAG.fullmatch(r["tag_name"]) and r.get("published_at")]
    return sorted(rels, key=lambda r: r["published_at"], reverse=True)


def highlights(body: str, limit: int = 3) -> list:
    """First bullets of the "New" section (fall back to any bullets)."""
    new = re.search(r"###\s*New\s*\n(.*?)(?:\n###|\n---|\Z)", body or "", re.S)
    src = new.group(1) if new else (body or "")
    bullets = [re.sub(r"\s*\(`[^`]*`\)\s*$", "", b).strip()
               for b in re.findall(r"^[-*]\s+(.+)$", src, re.M)]
    return bullets[:limit]


def update_index(version: str) -> bool:
    p = ROOT / "index.html"
    s = p.read_text()
    s2 = re.sub(r'("softwareVersion":\s*")[^"]*(")', rf"\g<1>{version}\g<2>", s)
    return write_if_changed(p, s2)


def update_version_spans(version: str) -> bool:
    """Rewrites every <span data-latest-version> in the site's HTML pages."""
    changed = False
    for p in sorted(ROOT.rglob("*.html")):
        rel = p.relative_to(ROOT).parts
        if rel[0].startswith(".") or rel[0] in ("marketing", "node_modules", "articles", "scripts"):
            continue
        s = p.read_text()
        if "data-latest-version" not in s:
            continue
        s2 = VERSION_SPAN.sub(rf"\g<1>v{version}\g<2>", s)
        changed |= write_if_changed(p, s2)
    return changed


def pin_downloads(version: str) -> bool:
    """Points every direct download link at the latest release by its tag.

    A /releases/latest/download/ link serves a new release the moment it is
    published, while the version and the checksums on the pages change only
    when the site syncs: a visitor could check a new file against the old
    hash. Pinned to the tag, the links, the version and the hashes change
    together.
    """
    rx = re.compile(rf"(https://github\.com/{re.escape(PUBLIC_REPO)}/releases/)"
                    r"(?:latest/download|download/v\d+(?:\.\d+){1,3})/")
    changed = False
    for p in sorted(ROOT.rglob("*.html")):
        rel = p.relative_to(ROOT).parts
        if rel[0].startswith(".") or rel[0] in ("marketing", "node_modules", "articles", "scripts"):
            continue
        s = p.read_text()
        s2 = rx.sub(rf"\g<1>download/v{version}/", s)
        if s2 != s:
            changed |= write_if_changed(p, s2)
    return changed


def update_llms(version: str, date: str) -> bool:
    p = ROOT / "llms.txt"
    s = p.read_text()
    line = f"- **Latest release:** {version} ({date}) — changelog: {SITE}/changelog/"
    if re.search(r"^- \*\*Latest release:\*\*.*$", s, re.M):
        s2 = re.sub(r"^- \*\*Latest release:\*\*.*$", line, s, flags=re.M)
    else:
        # Right after the License line in "Key facts".
        s2 = re.sub(r"^(- \*\*License:\*\*.*)$", rf"\1\n{line}", s, count=1, flags=re.M)
    return write_if_changed(p, s2)


def asset_rank(name: str) -> tuple:
    for i, k in enumerate(ASSET_ORDER):
        if k in name:
            return (i, name)
    return (len(ASSET_ORDER), name)


def update_checksums(latest: dict) -> bool:
    p = ROOT / "download" / "index.html"
    if not p.exists():
        return False
    s = p.read_text()
    if not CHECKSUMS.search(s):
        log("download page has no checksum markers; left as is")
        return False
    rows = []
    for a in latest.get("assets") or []:
        name, m = a.get("name", ""), DIGEST.fullmatch(a.get("digest") or "")
        if m and ASSET_NAME.fullmatch(name):
            rows.append((name, m.group(1)))
    tag = esc(latest["tag_name"])
    if rows:
        trs = "\n".join(f'          <tr><th scope="row"><code>{esc(n)}</code></th><td><code class="hash">{h}</code></td></tr>'
                        for n, h in sorted(rows, key=lambda r: asset_rank(r[0])))
        block = f"""
    <div class="table-wrap" style="margin:16px 0 20px">
      <table class="cmp checksums">
        <caption class="sr-only">SHA-256 hashes of the {tag} files</caption>
        <thead>
          <tr><th scope="col">File ({tag})</th><th scope="col">SHA-256</th></tr>
        </thead>
        <tbody>
{trs}
        </tbody>
      </table>
    </div>
"""
    else:
        block = f"""
    <p>GitHub lists no checksums for the files of {tag}. See the
    <a href="{esc(latest.get('html_url') or '')}" rel="noopener">release page</a>.</p>
"""
    return write_if_changed(p, CHECKSUMS.sub(lambda m: m.group(1) + block + m.group(2), s, count=1))


def render_changelog(rels: list) -> str:
    up = "../"
    sections = []
    for r in rels:
        date = r["published_at"][:10]
        tag = r["tag_name"]
        body = r.get("body") or ""
        if PLACEHOLDER.match(body) or not body.strip():
            notes = "<p>Build release — bug fixes, catalog and dependency updates.</p>"
        else:
            # Drop the download footer and the file/checksum sections: the
            # release page has them, and the changelog has its own CTA.
            body = re.split(r"\n---\s*\n", body)[0]
            body = re.sub(r"(?ms)^#{1,3}\s*(Download|Verifying[^\n]*|Checksums?[^\n]*)\s*\n.*?(?=^#{1,3}\s|\Z)", "", body)
            notes = md_to_html(body, h_offset=1)
        sections.append(f"""    <section id="{esc(tag)}">
      <h2>{esc(tag)} <span class="meta">· {date}</span></h2>
{notes}
      <p><a href="{esc(r['html_url'])}" rel="noopener">Release page &amp; downloads →</a></p>
    </section>""")
    latest = rels[0]
    body = f"""  <article class="article">
    <div class="article-head">
      <span class="eyebrow">Changelog</span>
      <h1>ShadowSecurityScanner changelog</h1>
      <p class="meta">Latest: {esc(latest['tag_name'])} · {latest['published_at'][:10]} · {len(rels)} releases</p>
    </div>
    <p>Every release of the free network vulnerability scanner — new checks, fixes and
    performance work. Builds for Windows, macOS and Linux are attached to each release on
    <a href="https://github.com/{PUBLIC_REPO}/releases" rel="noopener">GitHub</a>.</p>
{chr(10).join(sections)}
{cta(up, "Get the latest build", "Free desktop app for Windows, macOS and Linux.")}
  </article>"""
    return page(
        path="changelog/",
        title="Changelog — ShadowSecurityScanner releases",
        description=f"Release history of ShadowSecurityScanner, the free network vulnerability "
                    f"scanner. Latest: {latest['tag_name']} ({latest['published_at'][:10]}).",
        body=body,
        breadcrumbs=[("Changelog", "changelog/")],
        og_type="website",
        jsonld=[{
            "@type": "SoftwareApplication",
            "name": "ShadowSecurityScanner",
            "applicationCategory": "SecurityApplication",
            "operatingSystem": "Windows, macOS, Linux",
            "softwareVersion": latest["tag_name"].lstrip("v"),
            "datePublished": latest["published_at"][:10],
            "releaseNotes": f"{SITE}/changelog/",
            "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "url": SITE + "/",
        }],
    )


def announce(state: dict, latest: dict) -> None:
    tag = latest["tag_name"]
    if state.get("announced_release") == tag:
        return
    age = (now() - parse_ts(latest["published_at"])).days
    if age > CONFIG["release_announce_max_age_days"]:
        log(f"{tag} is {age} days old — marking announced without posting")
        state["announced_release"] = tag
        return
    hl = highlights(latest.get("body") or "")
    hl_short = "; ".join(hl[:2])
    short = f"ShadowSecurityScanner {tag} is out — free vuln scanner with EPSS + CISA KEV prioritisation."
    if hl_short and len(short) + len(hl_short) + 6 <= 230:
        short += f"\n\nNew: {hl_short}"
    long = (f"ShadowSecurityScanner {tag} is out.\n\n"
            + ("What's new:\n" + "\n".join(f"• {h}" for h in hl) + "\n\n" if hl else "")
            + "Free network vulnerability scanner that ranks findings by real-world "
              "exploitability (FIRST.org EPSS + CISA KEV). Single desktop app for Windows, macOS "
              "and Linux — no cloud, no telemetry; core components MIT-licensed.\n\n"
            + f"Full changelog: {SITE}/changelog/#{tag}")
    enqueue_post(f"release-{tag}", url=latest["html_url"], title=f"ShadowSecurityScanner {tag}",
                 description=CONFIG["one_liner"], short=short, long=long)
    state["announced_release"] = tag


def main() -> bool:
    rels = releases()
    if not rels:
        log("no releases found")
        return False
    latest = rels[0]
    version, date = latest["tag_name"].lstrip("v"), latest["published_at"][:10]
    changed = False
    changed |= update_index(version)
    changed |= update_version_spans(version)
    changed |= update_llms(version, date)
    changed |= update_checksums(latest)
    changed |= pin_downloads(version)
    changed |= write_if_changed(ROOT / "changelog" / "index.html", render_changelog(rels))
    if changed:
        sitemap_upsert([("", date, "weekly", "1.0"), ("changelog/", date, "weekly", "0.6")])
    state = load_state()
    # SKIP_ANNOUNCE=1 keeps the site in step without queuing a social post
    # (the scheduled deploy runs the sync this way; posting stays in marketing.yml).
    if os.environ.get("SKIP_ANNOUNCE") != "1":
        announce(state, latest)
    save_state(state)
    log(f"release sync: latest {latest['tag_name']} ({date}), site changed: {changed}")
    return changed


if __name__ == "__main__":
    main()
