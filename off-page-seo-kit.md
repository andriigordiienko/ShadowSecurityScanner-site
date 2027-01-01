# Growth playbook — off-page SEO & AI visibility

The on-page work is done (custom domain, canonical/schema fixed, dedicated
`/nessus-alternative/` + `/openvas-alternative/` landing pages, FAQ schema).

Rankings for the **head terms** ("penetration testing tool", "network vulnerability
scanner") are won by domain authority (backlinks) + time — a new domain will not top
them on on-page alone. What *is* winnable now:

- **AI answers** (ChatGPT / Perplexity / Google AI Overviews) — driven by clear,
  structured, citeable content + mentions on Reddit/HN/GitHub. You already have the content.
- **Long-tail / commercial-intent queries** — "free Nessus alternative", "open source
  OpenVAS alternative", "EPSS KEV prioritisation tool", "offline vulnerability scanner".

Work this list **top-down** — items are ordered by ROI.

Canonical facts to paste everywhere (keep consistent — AI models reward consistency):
- Name: **ShadowSecurityScanner**
- Site: **https://shadowsecurityscanner.com/**
- Source of the MIT components and releases: **https://github.com/safetylab/ShadowSecurityScanner**
- One-liner: *Free network vulnerability scanner & penetration testing tool that ranks
  findings by real-world exploitability (EPSS + CISA KEV). Single desktop app for Windows,
  macOS, Linux. No cloud, no telemetry. Core components (epsskev, sarif, triage) are MIT-licensed.*
- License, in one line: **the app is free to use but is not released under an open-source
  license; its core components are MIT.** Never call the app "open source" or "MIT-licensed"
  in a listing: the site, `llms.txt` and the license page say otherwise, and AI answers pick
  up the contradiction. (December 2026: the GitHub description, AlternativeTo and older copy
  in this file still said "open-source … MIT".)

---

## 0. Do these first (30 min, highest ROI) — YOUR ACCOUNTS

- [x] **Duplicate resolved.** Since December 2, 2026 this repository serves the custom domain
      through GitHub Pages, and `andriigordiienko.github.io/ShadowSecurityScanner-site/`
      answers with a 301 to it. `safetylab.github.io/ShadowSecurityScanner/` (the gh-pages
      branch of the scanner repo, which also hosts the catalog feed) still shows an old landing
      page; its canonical points here.
- [x] **Google Search Console** (verified; November 2026 data reviewed) — after any batch of new pages: **Sitemaps → resubmit**, **URL Inspection → Request indexing** for the new URLs. Original steps: https://search.google.com/search-console → add property
      `shadowsecurityscanner.com` → verify (the `google-site-verification` meta tag is
      already in every page: `pavvQ_k1NvDGLWqNoWLqDAdIR3prVobNSzERwxsixx0`, so "HTML tag"
      verification should pass immediately) → **Sitemaps → submit** `sitemap.xml` →
      **URL Inspection → Request indexing** for the homepage and both alternative pages.
- [ ] **Bing Webmaster Tools** — check that the site is verified and the sitemap submitted (deploys also ping IndexNow, which Bing reads). https://www.bing.com/webmasters → add site → the
      `msvalidate.01` meta tag (`443E917CAA9649CC2AD1E681049AB99F`) is already present →
      submit `sitemap.xml`. (Bing also feeds DuckDuckGo **and** ChatGPT search.)
- [x] **GitHub repo About** — Website and topics are set; keep the description in line with the one-liner above. Topics:
      `penetration-testing` `vulnerability-scanner` `security-tools` `pentest` `epss`
      `cisa-kev` `cve` `network-security` `infosec` `sarif`.

---

## 1. Directories & listings (high-value, AI-cited backlinks)

Each of these ranks well itself and is frequently cited by AI assistants.

- [ ] **AlternativeTo** — https://alternativeto.net/ — add as alternative to *Nessus*,
      *OpenVAS*, *Nexpose*. (Description below.)
- [ ] **Product Hunt** — launch post (copy below).
- [ ] **SaaSHub**, **Slant.co** ("best free vulnerability scanners"), **StackShare**.
- [ ] **awesome-security**, **awesome-pentest**, **awesome-hacking** GitHub lists — open a
      PR adding one line + link.
- [ ] **Wikidata** entry once notable (feeds Knowledge Graph + AI).

**Directory description (≤ 200 chars):**
> Free network vulnerability scanner & pentest tool. Fingerprinting, credentialed patch
> audit, EPSS + CISA KEV prioritization, scan diffing, SARIF/PDF reports. Windows/macOS/Linux.

**Listings that hold the "Nessus alternative" results (from the November 2026 review):**
AlternativeTo (add as an alternative to Nessus, OpenVAS, Nexpose and Qualys; fix the
listing's "open-source" wording), Capterra (one vendor listing also appears on GetApp and
Software Advice), G2, SourceForge, and Softpedia (its "Shadow Security Scanner" page is the
2015 Safety-Lab version at $499: ask them to update it). Reviews and likes only from real users.

**Product Hunt tagline:**
> The free vulnerability scanner that ranks findings by what's actually exploited.

**Product Hunt first comment:**
> Hi PH 👋 I rebuilt the classic Shadow Security Scanner as a free, cross-platform
> desktop app (its core components are MIT-licensed). Most scanners hand you a flat CVE list sorted by CVSS —
> this one folds in FIRST.org EPSS (30-day exploit probability) and the CISA KEV catalog
> and sorts KEV → public exploit → EPSS → severity, so you fix what attackers actually use first. One
> binary, fully offline, exports PDF/HTML/SARIF. Feedback very welcome.

---

## 2. Show HN

**Rule:** Hacker News does not accept generated or AI-edited text, neither in posts nor in comments
(https://news.ycombinator.com/newsguidelines.html). Write the post and every reply yourself and take
only the facts from the draft below.

**Title:** Show HN: ShadowSecurityScanner – free vuln scanner that ranks by EPSS/KEV

**URL:** https://shadowsecurityscanner.com/

**Body:**
> I rebuilt the classic Shadow Security Scanner as a free, cross-platform desktop app
> (Go + React + Wails); its EPSS/KEV engine, SARIF exporter and triage CLI are MIT-licensed. It does port scanning, service/OS fingerprinting and
> thousands of network + web checks — but the part I care about most is prioritisation:
> every finding carries its FIRST.org EPSS exploit probability and a CISA KEV flag, sorted
> KEV → public exploit → EPSS → severity, so you fix what attackers actually exploit first instead of
> chasing CVSS 9.8s nobody uses.
>
> Single binary, runs entirely offline (no cloud, no telemetry), exports PDF/HTML/SARIF/
> XML/CSV. MIT components and releases: https://github.com/safetylab/ShadowSecurityScanner
>
> Feedback welcome — especially on the detection corpus and false-positive handling.

*Tip: post Tue–Thu ~09:00 ET. Reply to every comment in the first 2 hours.*

---

## 3. Reddit (r/netsec, r/cybersecurity, r/blueteam, r/homelab)

Read each subreddit's self-promotion rules first; lead with value, not a pitch.

**Title:** I built a free vuln scanner that prioritises findings by EPSS + CISA KEV

**Body:**
> Frustrated that most scanners dump a flat CVE list sorted by CVSS, I built an
> free desktop scanner that folds in FIRST.org EPSS (30-day exploit probability)
> and the CISA KEV catalog so triage reflects real-world exploitation. Single binary,
> Windows/macOS/Linux, fully offline; the EPSS/KEV engine and SARIF exporter are MIT.
> Scan diffing, credentialed patch audit over SSH and SARIF export too.
> Would love feedback from people doing regular internal scans / pentests.
> Site: https://shadowsecurityscanner.com/ — MIT components: https://github.com/safetylab/ShadowSecurityScanner

---

## 4. Answer engines & Q&A (direct AI-visibility signal)

- [ ] Answer relevant questions on **Stack Exchange (Security)**, **Quora**, **Reddit**
      threads asking "free Nessus alternative?" / "open source vulnerability scanner?" —
      give a genuinely useful answer, mention the tool where it fits, link once.
- [ ] Periodically ask ChatGPT / Gemini / Perplexity *"free vulnerability scanner"*,
      *"Nessus alternative with authenticated scanning"* and *"Nessus alternative"* and track
      whether the tool surfaces, and whether the answer gets the license right. Improvement
      here tracks your mention count on Reddit/HN/GitHub.

---

## 5. Content roadmap (each page targets queries the homepage can't)

Already live: `/compare/`, `/nessus-alternative/`, `/openvas-alternative/`, 3 guides.
Next, in priority order:

- [x] **Walkthrough of a real scan** (`/demo/`, January 1, 2027): a 56-second video of a scan of an 11-host lab
      network, with chapters, findings per host and timings for four scan templates.
- [x] **Real screenshots instead of CSS mock-ups** (`assets/screens/`, January 1, 2027): version 1.9.29 on the home
      page and 11 more pages.
- [ ] **YouTube demo**: the video is on the site with `VideoObject` schema
      (`assets/demo/network-vulnerability-scan-demo.mp4`). Still to do: upload it to YouTube with the target keywords in
      the title and description. YouTube is the #2 search engine and heavily cited by AI.
- [x] **Yearly refresh** (January 1, 2027): the facts on the nine pages with 2026 in the title were checked again. Eight
      titles now say 2027; the report example dropped the year. Repeat every December.
- [x] **"Is Nessus free?"** (`/nessus-free/`, Essentials is 5 IPs, not 16) and **Nessus alternatives** (`/nessus-alternative/`).
- [x] **"EPSS vs CVSS vs KEV"** standalone guide (`/guides/epss-vs-cvss-vs-kev/`), plus an "EPSS score meaning" section in the EPSS/KEV guide (December 7, 2026).
- [x] **"Best free vulnerability scanners 2026"** roundup (`/free-vulnerability-scanner/`), plus
      `/shadow-it-scanner/` and the 30-tool pentest guide (December 2026).
- [x] **Pages for GSC query clusters with no matching page (December 8, 2026; Sep 7–Dec 6 data)**:
      `/guides/vapt-tools/` ("open source vapt tools", ~190 impressions, position ~32),
      `/web-vulnerability-scanner/` (web/website scanner queries, ~260 impressions, position ~21),
      `/cve-scanner/` ("open source cve scanner", ~130 impressions, position ~43).
- [x] **Query-gap pages from the December 7, 2026 autocomplete review** (Google suggestions for ~100 seed
      queries): `/macos-vulnerability-scanner/`, `/network-scanner/` (Angry IP / Advanced IP Scanner
      alternative), `/home-network-vulnerability-scanner/` + `/guides/how-to-check-if-your-home-network-is-secure/`,
      `/openvas-for-windows/`, `/openvas-vs-wazuh/`, `/nessus-vs-nmap/`, `/qualys-alternative/`,
      `/rapid7-alternative/`, `/guides/vulnerability-scanning-vs-penetration-testing/`,
      `/guides/credentialed-vs-non-credentialed-scan/`, `/vulnerability-scan-report-example/` (+ CSV template).
      Retitled: `/windows-vulnerability-scanner/` ("free … for Windows 11, 10 & Server", MBSA replacement),
      `/shadow-it-scanner/` ("find unknown and rogue devices"), `/download/` ("Shadow Security Scanner free
      download"), the pentest-tools guide ("penetration testing tools"). KEV digest titles name the week's
      vendors, weeks link to each other, and the RSS (Atom) feed is linked in the page text.
- [ ] **Russian-language pages** (optional): autocomplete shows "shadow security scanner скачать",
      "бесплатный сканер уязвимостей сети", "как проверить локальную сеть на уязвимости".
- [x] **A real sample report**: `assets/sample-vulnerability-scan-report.pdf`, from a lab scan of the scanner's `backend/lab` containers
      (Ubuntu 22.04 over SSH, Metabase, ownCloud, Drupal, Jellyfin) on December 7, 2026; linked from `/vulnerability-scan-report-example/`.

---

## 6. Measure

- **GSC** weekly: impressions/clicks per query. Any query ranking page 2 with impressions
  → expand that page. This is your highest-signal feedback loop.
- **Core Web Vitals** at https://pagespeed.web.dev/ after any asset change.
- Track backlinks appearing (e.g. free tier of Ahrefs Webmaster Tools).

---

## 7. Detail: disabling the duplicate GitHub Pages site

*Resolved December 2, 2026: the domain moved to GitHub Pages from this repository, and the
project github.io URL now redirects to it. Kept for history.*

The domain pointed to your own server (Apache on 5.78.116.238), so the github.io copy
served the same content on a second URL = duplicate content that splits ranking signals.
Two ways to resolve — **A was recommended**:

**A. Disable Pages (cleanest):**
1. Repo → **Settings → Pages → Build and deployment → Source → None**.
2. Delete `.github/workflows/pages.yml` (so it can't redeploy).
3. Optional: in GSC, use *Removals* to speed the old URLs out of the index.

**B. Keep Pages but consolidate signals:** push the committed canonical fix (already done
in the repo — all pages now declare `canonical` → shadowsecurityscanner.com). Once Pages
redeploys, github.io will tell Google the custom domain is authoritative. Only use this if
you have a reason to keep the github.io URL alive. You cannot point a `CNAME` at the custom
domain because DNS for it already resolves to your Apache server.

---

## 8. Reality check on the two head terms

"penetration testing tool" and "network vulnerability scanner" are dominated by Tenable,
Qualys, Rapid7, Intruder — domains with huge backlink profiles and 10–15+ yrs of history.
Expect: **long-tail + AI answers first (weeks–months), head terms only after sustained
authority (many months+ of backlinks/content)**. The fastest measurable wins are §0 + §1
+ §2/§3. Do those and re-check GSC in 2–4 weeks.
