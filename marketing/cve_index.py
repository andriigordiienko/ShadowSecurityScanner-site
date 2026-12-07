"""Builds the data behind /epss-kev-lookup/ at deploy time.

usage: cve_index.py <feed-dir> <page-dir> [--dataset DIR] [--epss-csv FILE] [--kev-json FILE]

<feed-dir> holds the catalog feed the deploy has just checked against its
manifest (catalog-manifest.json and its packs). <page-dir> is the lookup page
in the assembled site (_site/epss-kev-lookup). The script writes
<page-dir>/data/meta.json and one shard per CVE year and bucket, and puts the
data's counts and dates into <page-dir>/index.html between the stats markers.
--dataset DIR also writes the open dataset: every CVE in CISA's KEV catalog
with its EPSS score, public exploits and the scanner's detection, as
DIR/kev-epss.csv and DIR/kev-epss.json, and puts its counts into
DIR/index.html between the dataset markers. It is written only when both
CISA's catalog and FIRST's scores were read: a fallback would publish gaps.
--epss-csv and --kev-json read local copies instead of downloading (tests).

Every value is copied from a source: EPSS from FIRST's daily CSV, KEV from
CISA's catalog, public exploits from the Exploit-DB and Metasploit packs, and
detection from the scanner's own version rules and active web checks. Nothing
here writes prose about a CVE (marketing/README.md: CVE text is never
generated).

The page looks a CVE up by fetching the one shard that holds it, so the CVE
IDs a visitor enters are not sent to any server. The bucket count is fixed:
a cached meta.json from the last deploy still names the right files.
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import io
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import http  # noqa: E402

EPSS_URL = "https://epss.cyentia.com/epss_scores-current.csv.gz"  # what the scanner's epssenrich reads
KEV_URL = "https://raw.githubusercontent.com/cisagov/kev-data/develop/known_exploited_vulnerabilities.json"
BUCKETS = 16  # per CVE year; the page computes the same int(number) % BUCKETS
CVE_RX = re.compile(r"^CVE-(\d{4})-(\d{4,7})$")
EDB_RX = re.compile(r"exploit-db\.com/exploits/(\d+)")
MSF_RX = re.compile(r"^Metasploit module (\S+) exploits ")
START = "<!--lookup-stats-->"
END = "<!--/lookup-stats-->"
DS_START = "<!--dataset-stats-->"
DS_END = "<!--/dataset-stats-->"
DS_NAME = "kev-epss"
DS_FIELDS = [  # (column, what it holds): the JSON's "fields" and the CSV's header
    ("cve", "CVE ID"),
    ("vendor", "CISA's vendorProject"),
    ("product", "CISA's product"),
    ("name", "CISA's vulnerabilityName"),
    ("date_added", "Date CISA added the CVE to the catalog"),
    ("due_date", "CISA's due date for US federal agencies (under BOD 26-04 since June 10, 2026; BOD 22-01 before)"),
    ("known_ransomware_use", "CISA's knownRansomwareCampaignUse: Known or Unknown"),
    ("cwes", "CISA's CWE IDs"),
    ("epss", "FIRST EPSS probability of exploitation in the next 30 days, 0 to 1"),
    ("epss_percentile", "Share of scored CVEs with the same or a lower EPSS score, 0 to 1"),
    ("epss_date", "Date of the EPSS scores"),
    ("exploitdb_ids", "Exploit-DB entries that name the CVE"),
    ("metasploit_modules", "Metasploit modules that name the CVE"),
    ("version_rule_products", "Products for which a ShadowSecurityScanner version rule reports the CVE"),
    ("active_checks", "ShadowSecurityScanner active web checks that test for the CVE"),
]
CAP_EDB, CAP_MSF, CAP_RULES = 10, 5, 20


def warn(msg: str) -> None:
    print(f"::warning::{msg}", flush=True)


def cve_key(cve: str):
    """('2024', '3400') for a well-formed CVE ID, else None (the packs carry a
    few typos such as CVE-1012-5358, which no lookup can ask for)."""
    m = CVE_RX.match(cve.strip().upper())
    if not m or not 1999 <= int(m.group(1)) <= dt.date.today().year + 1:
        return None
    return m.group(1), m.group(2)


def fetch(url: str) -> bytes:
    for attempt in range(3):
        try:
            return http("GET", url, timeout=180)[1]
        except Exception as e:  # noqa: BLE001 — any failure is retried, then reported
            if attempt == 2:
                raise
            print(f"{url}: {e}; retrying", flush=True)
            time.sleep(10 * (attempt + 1))
    raise AssertionError("unreachable")


def load_pack(feed: Path, name: str):
    p = feed / name
    if not p.exists():
        warn(f"{name} is not in the feed; its signal is left out")
        return None
    raw = p.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return json.loads(raw)


def epss_scores(feed_rules, csv_path: str | None):
    """{cve: (epss, percentile)}, the score date and where the scores came from.
    FIRST's CSV covers every scored CVE; without it, the scores the version
    rules carry are the fallback (only the CVEs those rules cover)."""
    try:
        raw = Path(csv_path).read_bytes() if csv_path else fetch(EPSS_URL)
        text = gzip.decompress(raw).decode("utf-8") if raw[:2] == b"\x1f\x8b" else raw.decode("utf-8")
        head, _, body = text.partition("\n")
        m = re.search(r"score_date:(\d{4}-\d{2}-\d{2})", head)
        model = re.search(r"model_version:([^,]+)", head)
        scores = {}
        for row in csv.DictReader(io.StringIO(body)):
            scores[row["cve"].strip().upper()] = (float(row["epss"]), float(row["percentile"]))
        if len(scores) < 100000:
            raise ValueError(f"only {len(scores)} rows")
        return scores, {"date": m.group(1) if m else "", "model": model.group(1) if model else "",
                        "source": "FIRST", "count": len(scores)}
    except Exception as e:  # noqa: BLE001
        warn(f"EPSS download failed ({e}); using the scores in the version rules")
    scores = {}
    for rules in (feed_rules or {}).get("products", {}).values():
        for r in rules:
            if r.get("epss"):
                scores[r["id"]] = (max(r["epss"], scores.get(r["id"], (0, None))[0]), None)
    return scores, {"date": (feed_rules or {}).get("epssDate", ""), "model": "",
                    "source": "the scanner's version rules", "count": len(scores)}


def kev_entries(feed: Path, json_path: str | None):
    """{cve: [name, date added, due date, ransomware 1/0]}, the catalog's own
    version, and {cve: CISA's entry} for the dataset. The feed's KEV pack has
    names only, so it is the fallback, with no entries for the dataset."""
    try:
        raw = Path(json_path).read_bytes() if json_path else fetch(KEV_URL)
        cat = json.loads(raw)
        out, full = {}, {}
        for v in cat["vulnerabilities"]:
            cve = v["cveID"].strip().upper()
            out[cve] = [
                v.get("vulnerabilityName", ""), v.get("dateAdded", ""), v.get("dueDate", ""),
                1 if str(v.get("knownRansomwareCampaignUse", "")).lower() == "known" else 0]
            full[cve] = v
        if len(out) < 1000:
            raise ValueError(f"only {len(out)} entries")
        return out, {"source": "CISA KEV catalog", "version": cat.get("catalogVersion", ""),
                     "released": cat.get("dateReleased", ""), "count": len(out)}, full
    except Exception as e:  # noqa: BLE001
        warn(f"CISA KEV download failed ({e}); using the catalog feed's KEV pack")
    pack = load_pack(feed, "kev.json.gz") or {"entries": []}
    out = {}
    for e in pack["entries"]:
        for c in e.get("cves") or []:
            out[c.strip().upper()] = [e.get("name", ""), None, None, None]
    return out, {"source": "ShadowSecurityScanner KEV pack", "version": str(pack.get("version", "")),
                 "released": "", "count": len(out)}, {}


def main(argv: list[str]) -> int:
    args, opts = [], {}
    it = iter(argv)
    for a in it:
        if a in ("--epss-csv", "--kev-json", "--dataset"):
            opts[a] = next(it)
        else:
            args.append(a)
    if len(args) != 2:
        print(__doc__)
        return 2
    feed, page = Path(args[0]), Path(args[1])
    manifest = json.loads((feed / "catalog-manifest.json").read_text())
    versions = {p["file"]: p.get("version") for p in manifest.get("packs", [])}

    sig: dict[str, dict] = {}

    def s(cve: str) -> dict | None:
        if cve_key(cve) is None:
            return None
        return sig.setdefault(cve.strip().upper(), {})

    meta = {"built": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "buckets": BUCKETS, "feed": manifest.get("latest_version")}

    rules = load_pack(feed, "cverules.json")
    if rules:
        n_rules = 0
        for product, items in rules.get("products", {}).items():
            for r in items:
                d = s(r.get("id", ""))
                if d is None:
                    continue
                n_rules += 1
                spans = [[rg.get("introduced", ""), rg.get("fixed", "")] for rg in (r.get("ranges") or [])]
                if not spans and (r.get("introduced") or r.get("fixed")):
                    spans = [[r.get("introduced", ""), r.get("fixed", "")]]
                d.setdefault("r", []).append([product, spans])
                if r.get("cvss"):
                    d["c"] = max(d.get("c", 0), float(r["cvss"]))
        meta["rules"] = {"rules": n_rules, "products": len(rules.get("products", {})),
                         "version": rules.get("version"), "cves": sum(1 for d in sig.values() if "r" in d)}

    probes = load_pack(feed, "nuclei_probes.json.gz")
    if probes:
        n_checks = 0
        for c in probes.get("checks") or []:
            cves = set(x.strip().upper() for x in (c.get("finding") or {}).get("cves") or [])
            m = re.match(r"^nuclei-(CVE-\d{4}-\d{4,7})$", c.get("id", ""), re.I)
            if m:
                cves.add(m.group(1).upper())
            hit = False
            for cve in cves:
                d = s(cve)
                if d is not None:
                    d.setdefault("a", []).append(re.sub(r"^nuclei-", "", c["id"]))
                    hit = True
            n_checks += hit
        meta["active"] = {"checks": n_checks, "version": versions.get("nuclei_probes.json.gz"),
                          "cves": sum(1 for d in sig.values() if "a" in d)}

    edb = load_pack(feed, "exploitdb.json.gz")
    if edb:
        for e in edb.get("entries") or []:
            ids = [int(m.group(1)) for r in e.get("references") or [] for m in [EDB_RX.search(r.get("url", ""))] if m]
            for cve in e.get("cves") or []:
                d = s(cve)
                if d is not None and ids:
                    d.setdefault("x", set()).update(ids)
        meta["exploitdb"] = {"version": versions.get("exploitdb.json.gz"),
                             "cves": sum(1 for d in sig.values() if "x" in d)}

    msf = load_pack(feed, "metasploit.json.gz")
    if msf:
        for e in msf.get("entries") or []:
            m = MSF_RX.match(e.get("description", ""))
            for cve in e.get("cves") or []:
                d = s(cve)
                if d is not None and m:
                    d.setdefault("m", set()).add(m.group(1))
        meta["metasploit"] = {"version": versions.get("metasploit.json.gz"),
                              "cves": sum(1 for d in sig.values() if "m" in d)}

    kev, meta["kev"], kev_full = kev_entries(feed, opts.get("--kev-json"))
    for cve, row in kev.items():
        d = s(cve)
        if d is not None:
            d["k"] = row

    scores, meta["epss"] = epss_scores(rules, opts.get("--epss-csv"))

    # One record per CVE: [epss, percentile] or [epss, percentile, signals].
    shards: dict[str, dict[str, list]] = {}
    for cve in set(scores) | set(sig):
        key = cve_key(cve)
        if key is None:
            continue
        year, num = key
        e, p = scores.get(cve, (None, None))
        rec = [e, p]
        d = sig.get(cve)
        if d:
            out = {}
            if "k" in d:
                out["k"] = d["k"]
            if "x" in d:
                ids = sorted(d["x"])
                out["x"] = ids[:CAP_EDB]
                if len(ids) > CAP_EDB:
                    out["xn"] = len(ids)
            if "m" in d:
                mods = sorted(d["m"])
                out["m"] = mods[:CAP_MSF]
                if len(mods) > CAP_MSF:
                    out["mn"] = len(mods)
            if "a" in d:
                out["a"] = sorted(set(d["a"]))
            if "r" in d:
                rs = sorted(d["r"], key=lambda x: x[0].lower())
                out["r"] = rs[:CAP_RULES]
                if len(rs) > CAP_RULES:
                    out["rn"] = len(rs)
            if d.get("c"):
                out["c"] = round(d["c"], 1)
            rec.append(out)
        shards.setdefault(f"{year}-{int(num) % BUCKETS}", {})[num] = rec

    data = page / "data"
    data.mkdir(parents=True, exist_ok=True)
    years = sorted({k.split("-")[0] for k in shards})
    meta["years"] = [int(years[0]), int(years[-1])] if years else []
    meta["cves"] = sum(len(v) for v in shards.values())
    meta["kev"]["cves"] = sum(1 for d in sig.values() if "k" in d)
    biggest = 0
    for name, recs in shards.items():
        body = json.dumps(recs, separators=(",", ":"), sort_keys=True)
        biggest = max(biggest, len(body))
        (data / f"{name}.json").write_text(body, encoding="utf-8")
    (data / "meta.json").write_text(json.dumps(meta, indent=1, sort_keys=True), encoding="utf-8")
    print(f"lookup data: {meta['cves']:,} CVEs in {len(shards)} shards (largest {biggest:,} bytes); "
          f"EPSS {meta['epss']['date']} from {meta['epss']['source']}; KEV {meta['kev']['count']:,}")

    stamp(page / "index.html", meta)
    if opts.get("--dataset"):
        if kev_full and meta["epss"]["source"] == "FIRST":
            write_dataset(Path(opts["--dataset"]), kev_full, sig, scores, meta)
        else:
            warn("the dataset needs CISA's catalog and FIRST's scores; it is not written")
    return 0


def dataset_rows(kev_full: dict, sig: dict, scores: dict, epss_date: str) -> list[dict]:
    """One row per CVE in CISA's catalog, newest addition first. Every value is
    a source's own: CISA's fields as CISA spells them, FIRST's scores, the
    Exploit-DB and Metasploit references and the scanner's rules and checks."""
    rows = []
    for cve, v in kev_full.items():
        d = sig.get(cve, {})
        e, p = scores.get(cve, (None, None))
        rows.append({
            "cve": cve,
            "vendor": v.get("vendorProject", ""),
            "product": v.get("product", ""),
            "name": v.get("vulnerabilityName", ""),
            "date_added": v.get("dateAdded", ""),
            "due_date": v.get("dueDate", ""),
            "known_ransomware_use": v.get("knownRansomwareCampaignUse", ""),
            "cwes": [c for c in v.get("cwes") or [] if isinstance(c, str)],
            "epss": e,
            "epss_percentile": p,
            "epss_date": epss_date if e is not None else "",
            "exploitdb_ids": sorted(d.get("x", ())),
            "metasploit_modules": sorted(d.get("m", ())),
            "version_rule_products": sorted({prod for prod, _ in d.get("r", [])}, key=str.lower),
            "active_checks": sorted(set(d.get("a", []))),
        })
    rows.sort(key=lambda r: (r["date_added"], r["cve"]), reverse=True)
    return rows


def write_dataset(out: Path, kev_full: dict, sig: dict, scores: dict, meta: dict) -> None:
    rows = dataset_rows(kev_full, sig, scores, meta["epss"]["date"])
    out.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow([f for f, _ in DS_FIELDS])
    for r in rows:
        cells = []
        for f, _ in DS_FIELDS:
            x = r[f]
            if isinstance(x, list):  # IDs and names joined; a product name never holds "; "
                x = "; ".join(str(i) for i in x)
            elif x is None:
                x = ""
            cells.append(x)
        w.writerow(cells)
    (out / f"{DS_NAME}.csv").write_text(buf.getvalue(), encoding="utf-8")
    doc = {
        "name": "CISA KEV with EPSS scores, public exploits and scanner detection",
        "url": "https://shadowsecurityscanner.com/kev/#dataset",
        "built": meta["built"],
        "sources": {
            "kev": {"url": KEV_URL, "version": meta["kev"].get("version"), "released": meta["kev"].get("released")},
            "epss": {"url": EPSS_URL, "date": meta["epss"].get("date"), "model": meta["epss"].get("model")},
            "exploitdb": {"via": "ShadowSecurityScanner catalog feed", "version": meta.get("exploitdb", {}).get("version")},
            "metasploit": {"via": "ShadowSecurityScanner catalog feed", "version": meta.get("metasploit", {}).get("version")},
            "detection": {"via": "ShadowSecurityScanner catalog feed", "version": meta.get("feed")},
        },
        "license": "https://shadowsecurityscanner.com/license/#kev-dataset",
        "terms": ("Values are copied from the sources named here; each source keeps its own terms. The detection "
                  "columns and the compilation are CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/): "
                  "credit ShadowSecurityScanner, https://shadowsecurityscanner.com/kev/. CISA's KEV fields are "
                  "CC0 1.0; FIRST asks that EPSS be credited."),
        "count": len(rows),
        "fields": dict(DS_FIELDS),
        "vulnerabilities": rows,
    }
    (out / f"{DS_NAME}.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    stats = {"rows": len(rows), "epss": sum(r["epss"] is not None for r in rows),
             "exploit": sum(bool(r["exploitdb_ids"] or r["metasploit_modules"]) for r in rows),
             "detected": sum(bool(r["version_rule_products"] or r["active_checks"]) for r in rows)}
    print(f"dataset: {stats['rows']:,} KEV CVEs, {stats['epss']:,} with EPSS, {stats['exploit']:,} with a public "
          f"exploit, {stats['detected']:,} detected by the scanner -> {out / DS_NAME}.csv/.json")
    stamp_dataset(out / "index.html", meta, stats)


def stamp_dataset(index: Path, meta: dict, stats: dict) -> None:
    """The dataset's counts and dates, in the page that describes it."""
    if not index.exists():
        warn(f"{index} not found; the dataset counts are not stamped")
        return
    html = index.read_text(encoding="utf-8")
    if DS_START not in html or DS_END not in html:
        warn(f"{index} has no dataset markers; the counts are not stamped")
        return
    text = (f"Rebuilt on {day(meta['built'])}: {stats['rows']:,} CVEs from KEV catalog version "
            f"{meta['kev'].get('version') or 'unknown'}, EPSS scores dated {day(meta['epss']['date'])}. "
            f"{stats['exploit']:,} have a public exploit on Exploit-DB or in Metasploit, and "
            f"{stats['detected']:,} have a ShadowSecurityScanner version rule or active web check.")
    a, b = html.index(DS_START) + len(DS_START), html.index(DS_END)
    index.write_text(html[:a] + text + html[b:], encoding="utf-8")


def day(iso: str) -> str:
    """"2026-12-05…" → "December 5, 2026"; anything else as it is."""
    try:
        d = dt.date.fromisoformat((iso or "")[:10])
    except ValueError:
        return iso
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def stamp(index: Path, meta: dict) -> None:
    """Writes the data's counts and dates into the page, so they are in the
    HTML that search engines read, not only in what the script renders."""
    if not index.exists():
        warn(f"{index} not found; the counts are not stamped")
        return
    html = index.read_text(encoding="utf-8")
    if START not in html or END not in html:
        warn(f"{index} has no stats markers; the counts are not stamped")
        return

    def n(x):
        return f"{x:,}"

    parts = [f"EPSS scores for {n(meta['epss']['count'])} CVEs from {meta['epss']['source']}"
             + (f", dated {day(meta['epss']['date'])}" if meta["epss"].get("date") else "")]
    k = meta["kev"]
    parts.append(f"{n(k['cves'])} CVEs in the CISA KEV catalog"
                 + (f" (version {k['version']})" if k.get("version") else ""))
    if "exploitdb" in meta or "metasploit" in meta:
        parts.append(f"public exploits for {n(meta.get('exploitdb', {}).get('cves', 0))} CVEs on Exploit-DB "
                     f"and {n(meta.get('metasploit', {}).get('cves', 0))} in Metasploit modules")
    if "rules" in meta:
        parts.append(f"ShadowSecurityScanner version rules for {n(meta['rules']['cves'])} CVEs "
                     f"in {n(meta['rules']['products'])} products")
    if "active" in meta:
        parts.append(f"active web checks for {n(meta['active']['cves'])} CVEs")
    text = (f"The data was rebuilt on {day(meta['built'])}: " + "; ".join(parts[:-1])
            + ("; and " if len(parts) > 1 else "") + parts[-1] + ".")
    a, b = html.index(START) + len(START), html.index(END)
    index.write_text(html[:a] + text + html[b:], encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
