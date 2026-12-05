/* EPSS and CISA KEV lookup (/epss-kev-lookup/).
 *
 * Runs in the browser only. The data is built at deploy time by
 * marketing/cve_index.py: one JSON file per CVE year and bucket under the
 * page's data/ folder. The page fetches the files that hold the CVEs a
 * visitor enters and looks them up locally, so the CVE IDs are never sent
 * anywhere. A record is [epss, percentile] or [epss, percentile, signals];
 * signals: k = KEV [name, date added, due date, ransomware 1/0/null],
 * x = Exploit-DB IDs (xn = total), m = Metasploit modules (mn = total),
 * a = active web checks, r = version rules [[product, [[from, fixed]]]]
 * (rn = total), c = CVSS.
 *
 * The order, the EPSS format, the version-range wording and the priority note
 * follow the scanner's own code (domain/vuln, auditcatalog), so the page and
 * the app say the same thing about a CVE.
 */
(function () {
  "use strict";

  var MAX = 500;
  var EXAMPLE = [
    "CVE-2024-7347", "CVE-2023-48795", "CVE-2024-3400", "CVE-2025-4575",
    "CVE-2024-6387", "CVE-2021-41773", "CVE-2022-0778", "CVE-2023-44487"
  ];

  var form = document.getElementById("lookup");
  if (!form || !window.fetch) return;
  var input = document.getElementById("cves");
  var status = document.getElementById("lookup-status");
  var out = document.getElementById("lookup-results");
  var csvBtn = document.getElementById("lookup-csv");
  var base = new URL(form.getAttribute("data-src") || "data/", location.href);
  var metaP = null;
  var shards = {};
  var lastRows = [];

  function json(name) {
    return fetch(new URL(name, base).toString()).then(function (r) {
      if (!r.ok) throw new Error(name + ": HTTP " + r.status);
      return r.json();
    });
  }
  function meta() {
    if (!metaP) metaP = json("meta.json").catch(function (e) { metaP = null; throw e; });
    return metaP;
  }
  function shard(name) {
    if (!shards[name]) shards[name] = json(name + ".json").catch(function (e) { delete shards[name]; throw e; });
    return shards[name];
  }

  function parse(text) {
    var seen = {}, ids = [];
    var rx = /\bCVE-(\d{4})-(\d{4,7})\b/gi, m;
    while ((m = rx.exec(text))) {
      var id = "CVE-" + m[1] + "-" + m[2];
      if (!seen[id]) { seen[id] = 1; ids.push(id); }
    }
    return ids;
  }

  // vuln.FormatEPSS: whole percents in the middle, one decimal at both ends.
  function fmtEPSS(p) {
    if (p == null || p <= 0) return "—";
    if (p < 0.001) return "<0.1%";
    if (p < 0.1) return (p * 100).toFixed(1) + "%";
    if (p < 0.99) return (p * 100).toFixed(0) + "%";
    if (p < 0.999) return (p * 100).toFixed(1) + "%";
    return ">99.9%";
  }
  function fmtPct(p) {
    return p == null ? "" : "percentile " + (Math.floor(p * 1000) / 10).toFixed(1);
  }
  // vuln.PriorityNote
  function note(r) {
    var parts = [];
    if (r.kev) parts.push("actively exploited in the wild (CISA KEV)");
    if (r.exploit) parts.push("public exploit available");
    if (r.e != null && r.e >= 0.10) parts.push("EPSS " + fmtEPSS(r.e) + " (30-day exploitation probability)");
    return parts.length ? "Prioritisation: " + parts.join("; ") + "." : "";
  }
  // auditcatalog.ruleSpans
  function spans(list) {
    var outList = [];
    (list || []).forEach(function (s) {
      var lo = s[0], hi = s[1];
      if (!lo && !hi) return;
      if (!lo) outList.push("before " + hi);
      else if (!hi) outList.push(lo + " and later");
      else outList.push(lo + " up to (but not including) " + hi);
    });
    return outList;
  }

  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach(function (k) {
      if (k === "text") n.textContent = attrs[k];
      else if (k === "class") n.className = attrs[k];
      else n.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) {
      if (c == null || c === "") return;
      n.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    });
    return n;
  }
  function ext(href, text) {
    return el("a", { href: href, target: "_blank", rel: "noopener noreferrer", text: text });
  }

  function row(id, i, rec, m) {
    var s = (rec && rec[2]) || {};
    var r = {
      id: id, i: i, found: !!rec,
      e: rec ? rec[0] : null, p: rec ? rec[1] : null,
      k: s.k || null, x: s.x || [], xn: s.xn || (s.x ? s.x.length : 0),
      m: s.m || [], mn: s.mn || (s.m ? s.m.length : 0),
      a: s.a || [], r: s.r || [], rn: s.rn || (s.r ? s.r.length : 0), c: s.c || null,
      epssDate: m.epss && m.epss.date
    };
    r.kev = !!r.k;
    r.exploit = r.xn > 0 || r.mn > 0;
    return r;
  }

  // KEV, then a public exploit, then EPSS, then CVSS; ties keep the input order.
  function order(a, b) {
    return (b.kev - a.kev) || (b.exploit - a.exploit) ||
      ((b.e == null ? -1 : b.e) - (a.e == null ? -1 : a.e)) ||
      ((b.c || 0) - (a.c || 0)) || (a.i - b.i);
  }

  function kevCell(r) {
    if (!r.k) return el("td", { text: "No" });
    var td = el("td", null, [el("strong", { class: "kev-yes", text: "Yes" })]);
    if (r.k[1]) td.appendChild(el("span", { class: "sub nw", text: "added " + r.k[1] }));
    if (r.k[3] === 1) td.appendChild(el("span", { class: "sub", text: "ransomware use: known" }));
    return td;
  }
  function exploitCell(r) {
    var parts = [];
    if (r.xn) parts.push("Exploit-DB" + (r.xn > 1 ? " (" + r.xn + ")" : ""));
    if (r.mn) parts.push("Metasploit" + (r.mn > 1 ? " (" + r.mn + ")" : ""));
    return parts.length ? el("td", null, [el("strong", { text: parts.join(", ") })]) : el("td", { text: "None found" });
  }
  function detectCell(r) {
    var td = el("td");
    if (r.rn) {
      var names = r.r.slice(0, 2).map(function (x) { return x[0]; }).join(", ");
      td.appendChild(el("span", null, ["Version rule: ", el("strong", { text: names })]));
      if (r.rn > 2) td.appendChild(el("span", { class: "sub", text: "+" + (r.rn - 2) + " more products" }));
    }
    if (r.a.length) td.appendChild(el("span", { class: r.rn ? "sub" : "", text: "Active web check" }));
    if (!r.rn && !r.a.length) td.textContent = "—";
    return td;
  }

  function details(r, open) {
    var d = el("details", open ? { open: "" } : null, [el("summary", { text: r.id })]);
    var dl = el("dl");
    function item(term, kids) { dl.appendChild(el("dt", { text: term })); dl.appendChild(el("dd", null, kids)); }
    var nt = note(r);
    if (nt) item("Scanner's priority note", [nt]);
    if (r.k) {
      item("CISA KEV", [r.k[0] || "Listed"]);
      if (r.k[1]) item("Added to KEV", [r.k[1]]);
      if (r.k[2]) item("CISA due date", [r.k[2]]);
      if (r.k[3] != null) item("Known ransomware use", [r.k[3] === 1 ? "Known" : "Unknown"]);
    } else {
      item("CISA KEV", ["Not listed"]);
    }
    item("EPSS", r.e == null ? ["No score"] :
      [fmtEPSS(r.e) + ", " + fmtPct(r.p) + (r.epssDate ? " (scores of " + r.epssDate + ")" : "")]);
    if (r.xn) {
      var xs = [];
      r.x.forEach(function (id, j) { if (j) xs.push(", "); xs.push(ext("https://www.exploit-db.com/exploits/" + id, "EDB-" + id)); });
      if (r.xn > r.x.length) xs.push(" and " + (r.xn - r.x.length) + " more");
      item("Exploit-DB", xs);
    }
    if (r.mn) {
      var ms = [];
      r.m.forEach(function (mod, j) { if (j) ms.push(", "); ms.push(el("code", { text: mod })); });
      if (r.mn > r.m.length) ms.push(" and " + (r.mn - r.m.length) + " more");
      ms.push(" · ");
      ms.push(ext("https://www.rapid7.com/db/?q=" + encodeURIComponent(r.id) + "&type=metasploit", "Rapid7 module search"));
      item("Metasploit", ms);
    }
    if (r.rn) {
      var ul = el("ul");
      r.r.forEach(function (x) {
        var sp = spans(x[1]);
        ul.appendChild(el("li", null, [el("strong", { text: x[0] }), sp.length ? ": " + sp.join("; ") : ""]));
      });
      if (r.rn > r.r.length) ul.appendChild(el("li", { text: "and " + (r.rn - r.r.length) + " more products" }));
      item("Version rules", [ul, el("span", { class: "sub", text:
        "A scan reports this CVE when it identifies the product at a version in an affected range; " +
        "a distribution build may carry the fix without changing its version." })]);
    }
    if (r.a.length) {
      var as = [];
      r.a.forEach(function (t, j) { if (j) as.push(", "); as.push(el("code", { text: t })); });
      item("Active web check", as);
    }
    if (r.c) item("CVSS", [r.c.toFixed(1)]);
    item("Sources", [
      ext("https://nvd.nist.gov/vuln/detail/" + r.id, "NVD"), " · ",
      ext("https://api.first.org/data/v1/epss?cve=" + r.id, "FIRST EPSS API"),
      r.k ? " · " : "", r.k ? ext("https://www.cisa.gov/known-exploited-vulnerabilities-catalog", "CISA KEV catalog") : null
    ]);
    d.appendChild(dl);
    return d;
  }

  function render(rows, missing, m, truncated) {
    out.textContent = "";
    lastRows = rows;
    csvBtn.hidden = !rows.length;
    var kev = rows.filter(function (r) { return r.kev; }).length;
    var xp = rows.filter(function (r) { return r.exploit; }).length;
    var msg = rows.length ? (rows.length + (rows.length === 1 ? " CVE" : " CVEs") + " in fix-first order: " +
      kev + " in CISA KEV, " + xp + " with a public exploit.") : "None of the CVE IDs was found in the data.";
    if (missing.length) msg += " Not found: " + missing.slice(0, 20).join(", ") + (missing.length > 20 ? " and " + (missing.length - 20) + " more" : "") +
      ". An ID that is reserved, rejected or very new may have no data yet.";
    if (truncated) msg += " Only the first " + MAX + " IDs were looked up.";
    status.textContent = msg;
    if (!rows.length) return;

    var thead = el("thead", null, [el("tr", null, ["#", "CVE", "CISA KEV", "Public exploit", "EPSS", "Detected by the scanner"]
      .map(function (h) { return el("th", { scope: "col", text: h }); }))]);
    var tbody = el("tbody");
    rows.forEach(function (r, j) {
      tbody.appendChild(el("tr", null, [
        el("td", { text: String(j + 1) }),
        el("th", { scope: "row" }, [el("a", { href: "#d-" + r.id, text: r.id })]),
        kevCell(r), exploitCell(r),
        el("td", null, [el("strong", { text: fmtEPSS(r.e) }), r.p == null ? null : el("span", { class: "sub", text: fmtPct(r.p) })]),
        detectCell(r)
      ]));
    });
    var table = el("table", { class: "cmp" }, [el("caption", { class: "sr-only", text: "CVEs in fix-first order" }), thead, tbody]);
    out.appendChild(el("div", { class: "table-wrap" }, [table]));

    var det = el("div", { class: "lookup-details" });
    det.appendChild(el("h2", { text: "Details" }));
    rows.forEach(function (r) {
      var d = details(r, rows.length === 1);
      d.id = "d-" + r.id;
      det.appendChild(d);
    });
    out.appendChild(det);
  }

  function lookup(text) {
    var ids = parse(text);
    var truncated = ids.length > MAX;
    if (truncated) ids = ids.slice(0, MAX);
    if (!ids.length) {
      status.textContent = "No CVE IDs found. Enter IDs such as CVE-2024-3400, one per line or in any text.";
      out.textContent = "";
      csvBtn.hidden = true;
      return;
    }
    status.textContent = "Looking up " + ids.length + (ids.length === 1 ? " CVE…" : " CVEs…");
    if (ids.length <= 50 && history.replaceState) history.replaceState(null, "", "#cve=" + ids.join(","));
    meta().then(function (m) {
      var buckets = m.buckets || 16, names = {};
      ids.forEach(function (id) {
        var p = id.split("-");
        names[p[1] + "-" + (parseInt(p[2], 10) % buckets)] = 1;
      });
      return Promise.all(Object.keys(names).map(function (n) {
        return shard(n).then(function (d) { return [n, d]; }, function () { return [n, {}]; });
      })).then(function (loaded) {
        var data = {};
        loaded.forEach(function (x) { data[x[0]] = x[1]; });
        var rows = [], missing = [];
        ids.forEach(function (id, i) {
          var p = id.split("-");
          var rec = data[p[1] + "-" + (parseInt(p[2], 10) % buckets)][p[2]];
          if (rec) rows.push(row(id, i, rec, m)); else missing.push(id);
        });
        rows.sort(order);
        render(rows, missing, m, truncated);
      });
    }).catch(function () {
      status.textContent = "The lookup data could not be loaded. Try again in a few minutes.";
    });
  }

  function csvField(v) {
    v = v == null ? "" : String(v);
    if (/^[=+\-@\t\r]/.test(v)) v = "'" + v; // keep spreadsheets from reading a value as a formula
    return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v;
  }
  function downloadCSV() {
    var head = ["rank", "cve", "kev", "kev_date_added", "kev_due_date", "kev_ransomware", "epss", "epss_percentile",
      "epss_date", "exploitdb_ids", "metasploit_modules", "version_rule_products", "active_checks", "cvss"];
    var lines = [head.join(",")];
    lastRows.forEach(function (r, j) {
      lines.push([j + 1, r.id, r.kev ? "yes" : "no", r.k ? r.k[1] : "", r.k ? r.k[2] : "",
        r.k && r.k[3] != null ? (r.k[3] === 1 ? "known" : "unknown") : "",
        r.e == null ? "" : r.e, r.p == null ? "" : r.p, r.e == null ? "" : r.epssDate,
        r.x.join(" "), r.m.join(" "), r.r.map(function (x) { return x[0]; }).join("; "), r.a.join(" "), r.c || ""
      ].map(csvField).join(","));
    });
    var blob = new Blob([lines.join("\r\n") + "\r\n"], { type: "text/csv;charset=utf-8" });
    var a = el("a", { href: URL.createObjectURL(blob), download: "epss-kev-lookup.csv" });
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  }

  form.addEventListener("submit", function (ev) { ev.preventDefault(); lookup(input.value); });
  // A row's link opens its details without replacing the #cve= link in the address bar.
  out.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest('a[href^="#d-"]');
    if (!a) return;
    var d = document.getElementById(a.getAttribute("href").slice(1));
    if (!d) return;
    ev.preventDefault();
    d.open = true;
    d.scrollIntoView({ behavior: "smooth", block: "start" });
  });
  document.getElementById("lookup-example").addEventListener("click", function () {
    input.value = EXAMPLE.join("\n");
    lookup(input.value);
  });
  csvBtn.addEventListener("click", downloadCSV);

  var h = decodeURIComponent(location.hash || "");
  if (/^#cve=/i.test(h)) {
    input.value = parse(h).join("\n");
    lookup(input.value);
  }
})();
