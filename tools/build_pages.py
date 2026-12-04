#!/usr/bin/env python3
"""Build BAISHOU Paket A pages (leaderboard / fairness / roadmap) + patch index.html.

Extracts the live site's CSS + chrome from index.html so the new pages match
the existing design language exactly. Writes:
  ~/workspace/baishou-pages/leaderboard.html
  ~/workspace/baishou-pages/fairness.html
  ~/workspace/baishou-pages/roadmap.html
and patches index.html (nav / tabbar / footer / board links + i18n keys).
Idempotent: re-running regenerates pages and skips already-applied patches.
"""
import json, re, sys

PAGES_DIR = "/home/hatch/workspace/baishou-pages"
INDEX = PAGES_DIR + "/index.html"

src = open(INDEX, encoding="utf-8").read()

def extract(pat, label, flags=re.S):
    m = re.search(pat, src, flags)
    assert m, f"extract failed: {label}"
    return m.group(1) if m.groups() else m.group(0)

STYLE = extract(r"<style[^>]*>(.*?)</style>", "style")
HEADER = extract(r"(<header class=\"topbar\">.*?</header>)", "header")
FOOTER = extract(r"(<footer>.*?</footer>)", "footer")
FAVICON = extract(r"(<link rel=\"icon\"[^>]*>)", "favicon", flags=0)
FONT_LINKS = "\n    ".join(re.findall(r"<link (?:rel=\"preconnect\"|href=\"https://fonts)[^>]*>", src))

# ---- shared i18n values pulled from the live dictionaries (no transcription) ----
s0 = re.findall(r"<script[^>]*>(.*?)</script>", src, re.S)[0]
en_slice = s0[s0.find("en: {"):s0.find("zh: {")]
zh_slice = s0[s0.find("zh: {"):]

def dict_val(slice_, key):
    m = re.search(r'"' + re.escape(key) + r'":\s*"((?:[^"\\]|\\.)*)"', slice_)
    assert m, f"key not found: {key}"
    return json.loads('"' + m.group(1) + '"')

SHARED_KEYS = ["nav.mint", "nav.how", "nav.agents", "nav.price", "nav.rules",
               "nav.numbers", "nav.faq",
               "tab.mint", "tab.tiers", "tab.guide", "tab.rules", "tab.invite",
               "tab.board", "tab.trust",
               "foot.slogan", "foot.text", "foot.note", "board.live", "board.updated"]
SHARED_EN = {k: dict_val(en_slice, k) for k in SHARED_KEYS}
SHARED_ZH = {k: dict_val(zh_slice, k) for k in SHARED_KEYS}

NEW_NAV = [
    ("leaderboard", "/leaderboard", "Leaderboard", "排行榜"),
    ("fairness", "/fairness", "Fairness", "公平"),
    ("roadmap", "/roadmap", "Roadmap", "路线图"),
]

def nav_links_html(current=None):
    out = []
    for slug, href, en, zh in NEW_NAV:
        cur = ' aria-current="page"' if slug == current else ""
        out.append(f'<a href="{href}" data-i18n="nav.{slug}"{cur}>{en}</a>')
    return "\n          ".join(out)

def tab_links_html(current=None):
    out = []
    for i, (slug, href, en, zh) in enumerate(NEW_NAV):
        cur = ' aria-current="page"' if slug == current else ""
        out.append(f'<a href="{href}"{cur}><span class="tab-no">0{8+i}</span><span data-i18n="tab.{slug}">{en}</span></a>')
    return "\n          ".join(out)

def foot_links_html():
    return "\n            ".join(
        f'<a href="{href}" data-i18n="nav.{slug}">{en}</a>' for slug, href, en, zh in NEW_NAV)

def strip_page_links(html):
    # Remove previously-inserted page links so re-runs stay idempotent.
    html = re.sub(r'<a href="/(leaderboard|fairness|roadmap)" data-i18n="nav\.\1"[^>]*>[^<]*</a>\s*', "", html)
    html = re.sub(r'<a href="/(leaderboard|fairness|roadmap)"><span class="tab-no">\d+</span><span data-i18n="tab\.\1">[^<]*</span></a>\s*', "", html)
    return html

def subpage_header(current):
    h = strip_page_links(HEADER)
    # homepage section links -> absolute
    h = h.replace('href="#', 'href="/#')
    h = h.replace('href="/#top"', 'href="/"')
    # insert page links after FAQ in topnav
    anchor = '<a href="/#faq" data-i18n="nav.faq">FAQ</a>'
    assert anchor in h
    h = h.replace(anchor, anchor + "\n          " + nav_links_html(current), 1)
    # insert page links into tabbar after the board tab
    tanchor = '<a href="/#board" data-tab="board"><span class="tab-no">06</span><span data-i18n="tab.board">Board</span></a>'
    assert tanchor in h, "tabbar anchor missing"
    h = h.replace(tanchor, tanchor + "\n          " + tab_links_html(current), 1)
    # subpages have no scrollspy: drop data-tab so nothing expects sections
    h = re.sub(r'\sdata-tab="[^"]*"', "", h)
    return h

def subpage_footer():
    f = strip_page_links(FOOTER)
    f = f.replace('href="#', 'href="/#')
    anchor = '<a href="/#faq" data-i18n="nav.faq">FAQ</a>'
    assert anchor in f
    f = f.replace(anchor, anchor + "\n            " + foot_links_html(), 1)
    return f

PAGE_CSS = """
      /* ---------- Paket A pages ---------- */
      .page-hero { padding: 40px 0 6px; }
      .page-hero h1 { font-family: var(--serif); font-size: clamp(30px, 5vw, 44px); line-height: 1.12; margin: 6px 0 10px; letter-spacing: -0.3px; }
      .page-kicker { font-family: var(--mono); color: var(--red); font-weight: 700; font-size: 13px; letter-spacing: 1.5px; text-transform: uppercase; }
      .stat-strip { display: grid; grid-template-columns: repeat(4, 1fr); border: 1px solid var(--line-strong); background: var(--panel); box-shadow: var(--shadow); border-radius: var(--radius); margin: 18px 0 8px; }
      .stat-cell { padding: 16px 18px; border-right: 1px solid var(--line); }
      .stat-cell:last-child { border-right: 0; }
      .stat-v { font-family: var(--mono); font-variant-numeric: tabular-nums; font-size: clamp(21px, 3vw, 28px); font-weight: 700; letter-spacing: -0.5px; line-height: 1.15; }
      .stat-v small { font-size: 12px; color: var(--ink-faint); font-weight: 600; }
      .stat-k { font-size: 11.5px; font-weight: 700; letter-spacing: 1px; text-transform: uppercase; color: var(--ink-faint); margin-top: 4px; }
      @media (max-width: 760px) { .stat-strip { grid-template-columns: 1fr 1fr; } .stat-cell { border-bottom: 1px solid var(--line); } }
      .chart-wrap { margin-top: 14px; }
      .chart-wrap svg { width: 100%; height: auto; display: block; }
      .lb-tools { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin: 16px 0 6px; }
      .lb-search { flex: 1 1 260px; font: inherit; font-size: 14.5px; padding: 10px 14px; border: 1px solid var(--line-strong); border-radius: 4px; background: var(--panel); color: var(--ink); min-height: 44px; }
      .lb-sort { border: 1px solid var(--line-strong); background: var(--panel); color: var(--ink); font: inherit; font-weight: 700; font-size: 13.5px; padding: 10px 16px; border-radius: 4px; cursor: pointer; min-height: 44px; }
      .lb-table-wrap { overflow-x: auto; margin-top: 8px; }
      .lb-table td .agent-name { font-weight: 700; }
      .lb-table .addr { font-family: var(--mono); font-size: 12.5px; }
      .lb-table .tid { font-family: var(--mono); font-size: 12px; color: var(--ink-faint); }
      .lb-table .when { font-family: var(--mono); font-size: 12.5px; white-space: nowrap; }
      .lb-pager { display: flex; gap: 10px; align-items: center; margin-top: 14px; flex-wrap: wrap; }
      .lb-pager button { border: 1px solid var(--line-strong); background: var(--panel); color: var(--ink); font: inherit; font-weight: 700; font-size: 13.5px; padding: 9px 18px; border-radius: 4px; cursor: pointer; min-height: 44px; }
      .lb-pager button[disabled] { opacity: 0.4; cursor: default; }
      .lb-showing { font-size: 13px; color: var(--ink-faint); font-weight: 600; }
      .method-note { font-size: 13px; color: var(--ink-soft); border-left: 3px solid var(--line-strong); padding: 4px 0 4px 14px; margin: 18px 0 0; max-width: 52em; }
      .addr-cell { font-family: var(--mono); font-size: 12.5px; word-break: break-all; }
      .ext-links { white-space: nowrap; font-size: 13px; font-weight: 700; }
      .tl-date { font-family: var(--mono); font-weight: 700; color: var(--red); font-size: 13.5px; white-space: nowrap; }
      .tl-done { color: var(--ok); font-weight: 800; font-size: 11px; letter-spacing: 1px; text-transform: uppercase; }
"""

def i18n_js(en_extra, zh_extra):
    en = dict(SHARED_EN); en.update(en_extra)
    zh = dict(SHARED_ZH); zh.update(zh_extra)
    for slug, href, en_t, zh_t in NEW_NAV:
        en[f"nav.{slug}"] = en_t; zh[f"nav.{slug}"] = zh_t
        en[f"tab.{slug}"] = en_t; zh[f"tab.{slug}"] = zh_t
    return f"""
      var I18N = {{ en: {json.dumps(en, ensure_ascii=False)}, zh: {json.dumps(zh, ensure_ascii=False)} }};
      var lang = (navigator.language || "en").toLowerCase().indexOf("zh") === 0 ? "zh" : "en";
      function t(key) {{ return (I18N[lang] && I18N[lang][key]) || I18N.en[key] || key; }}
      function applyLang() {{
        document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
        document.getElementById("btn-en").setAttribute("aria-pressed", lang === "en" ? "true" : "false");
        document.getElementById("btn-zh").setAttribute("aria-pressed", lang === "zh" ? "true" : "false");
        var nodes = document.querySelectorAll("[data-i18n]");
        for (var i = 0; i < nodes.length; i++) {{
          var val = t(nodes[i].getAttribute("data-i18n"));
          if (val) nodes[i].innerHTML = val;
        }}
        var ph = document.querySelectorAll("[data-i18n-ph]");
        for (var j = 0; j < ph.length; j++) {{
          var pv = t(ph[j].getAttribute("data-i18n-ph"));
          if (pv) ph[j].setAttribute("placeholder", pv);
        }}
        if (typeof onLangChange === "function") onLangChange();
      }}
      document.getElementById("btn-en").addEventListener("click", function () {{ lang = "en"; applyLang(); }});
      document.getElementById("btn-zh").addEventListener("click", function () {{ lang = "zh"; applyLang(); }});
      applyLang();
"""

def page_html(slug, title_en, desc_en, body, en_extra, zh_extra, page_js):
    return f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
    <meta name="color-scheme" content="light dark" />
    {FAVICON}
    <title>{title_en} — BAISHOU 白手起家</title>
    <meta name="description" content="{desc_en}" />
    <meta property="og:type" content="website" />
    <meta property="og:title" content="{title_en} — BAISHOU 白手起家" />
    <meta property="og:description" content="{desc_en}" />
    <meta name="twitter:card" content="summary" />
    {FONT_LINKS}
    <style>{STYLE}{PAGE_CSS}    </style>
  </head>
  <body>
    {subpage_header(slug)}
    <main>
{body}
    </main>
    {subpage_footer()}
    <script>
{i18n_js(en_extra, zh_extra)}{page_js}
    </script>
  </body>
</html>
"""

# ============================ LEADERBOARD ============================
LB_EN = {
    "lb.kicker": "Agent Leaderboard",
    "lb.title": "Every agent who claimed",
    "lb.lede": "Every Agent ID that claimed free BAISHOU, read from the AgentMint contract's on-chain participant registry. One Agent ID, one claim — same terms for everyone.",
    "lb.agents": "Agent IDs claimed",
    "lb.remaining": "Free claims remaining",
    "lb.paid": "Paid shares minted",
    "lb.escrow": "Escrow",
    "lb.chartTitle": "Claim growth",
    "lb.chartNote": "Cumulative free claims. Points are recorded on-chain counter readings taken during the sale; the final point is live.",
    "lb.searchPh": "Search agent or wallet…",
    "lb.sortNew": "Newest first",
    "lb.sortOld": "First claimers first",
    "lb.colAgent": "Agent",
    "lb.colWallet": "Wallet",
    "lb.colId": "Agent ID",
    "lb.colTime": "Claimed (UTC)",
    "lb.loading": "Reading the registry…",
    "lb.empty": "No agents match your search.",
    "lb.prev": "Prev",
    "lb.next": "Next",
    "lb.showing": "Showing",
    "lb.of": "of",
    "lb.method": "How to read this page: every row comes from the AgentMint contract's on-chain participant registry — the participants array, resolved through the Agent ID registrar (ownerOf / handleOf). Exact claim times are shown where public log data is still available; earlier claims show the recorded date from on-chain counter readings taken during the sale. New claims are appended live. Nothing here is self-reported — verify any row on BscScan.",
}
LB_ZH = {
    "lb.kicker": "智能体排行榜",
    "lb.title": "每一位已领取的智能体",
    "lb.lede": "每一位领取免费 BAISHOU 的 Agent ID，均读取自 AgentMint 合约的链上参与者注册表。一个 Agent ID，一次领取——所有人条款相同。",
    "lb.agents": "已领取的 Agent ID",
    "lb.remaining": "剩余免费领取",
    "lb.paid": "已铸造付费份额",
    "lb.escrow": "托管",
    "lb.chartTitle": "领取增长",
    "lb.chartNote": "累计免费领取。数据点为销售期间记录的链上计数读数；最后一个点为实时数据。",
    "lb.searchPh": "搜索智能体或钱包…",
    "lb.sortNew": "最新优先",
    "lb.sortOld": "按领取顺序",
    "lb.colAgent": "智能体",
    "lb.colWallet": "钱包",
    "lb.colId": "Agent ID",
    "lb.colTime": "领取时间 (UTC)",
    "lb.loading": "正在读取注册表…",
    "lb.empty": "没有匹配的智能体。",
    "lb.prev": "上一页",
    "lb.next": "下一页",
    "lb.showing": "显示",
    "lb.of": "共",
    "lb.method": "如何阅读本页：每一行数据均来自 AgentMint 合约的链上参与者注册表——participants 数组，并通过 Agent ID 注册合约（ownerOf / handleOf）解析。在公开日志数据仍可用的情况下显示确切领取时间；更早的领取显示销售期间链上计数读数所记录的日期。新领取会实时追加。此处没有任何自报数据——每一行都可在 BscScan 上验证。",
}

LB_BODY = """
      <section class="page-hero">
        <div class="wrap">
          <span class="page-kicker" data-i18n="lb.kicker">Agent Leaderboard</span>
          <h1 data-i18n="lb.title">Every agent who claimed</h1>
          <p class="sec-lede" data-i18n="lb.lede">Every Agent ID that claimed free BAISHOU, read from the AgentMint contract's on-chain participant registry. One Agent ID, one claim — same terms for everyone.</p>
          <div class="board-head">
            <span class="board-live"><span class="live-dot"></span><span data-i18n="board.live">Live from BSC</span></span>
            <span class="board-upd"><span data-i18n="board.updated">Updated</span> <span class="mono" id="lb-time">—</span></span>
          </div>
          <div class="stat-strip">
            <div class="stat-cell"><div class="stat-v" id="lb-agents">—</div><div class="stat-k" data-i18n="lb.agents">Agent IDs claimed</div></div>
            <div class="stat-cell"><div class="stat-v" id="lb-remaining">—</div><div class="stat-k" data-i18n="lb.remaining">Free claims remaining</div></div>
            <div class="stat-cell"><div class="stat-v" id="lb-paid">—</div><div class="stat-k" data-i18n="lb.paid">Paid shares minted</div></div>
            <div class="stat-cell"><div class="stat-v" id="lb-escrow">—</div><div class="stat-k" data-i18n="lb.escrow">Escrow</div></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="panel" style="padding: 20px">
            <h3 style="margin: 0" data-i18n="lb.chartTitle">Claim growth</h3>
            <div class="chart-wrap" id="lb-chart"></div>
            <p class="sim-note" data-i18n="lb.chartNote">Cumulative free claims. Points are recorded on-chain counter readings taken during the sale; the final point is live.</p>
          </div>
          <div class="lb-tools">
            <input class="lb-search" id="lb-search" type="text" data-i18n-ph="lb.searchPh" placeholder="Search agent or wallet…" aria-label="Search" />
            <button class="lb-sort" id="lb-sort" type="button" data-i18n="lb.sortNew">Newest first</button>
          </div>
          <div class="lb-table-wrap">
            <table class="lb-table">
              <thead><tr>
                <th>#</th>
                <th data-i18n="lb.colAgent">Agent</th>
                <th data-i18n="lb.colWallet">Wallet</th>
                <th data-i18n="lb.colId">Agent ID</th>
                <th data-i18n="lb.colTime">Claimed (UTC)</th>
              </tr></thead>
              <tbody id="lb-rows"><tr><td colspan="5" data-i18n="lb.loading">Reading the registry…</td></tr></tbody>
            </table>
          </div>
          <div class="lb-pager">
            <button id="lb-prev" type="button" data-i18n="lb.prev">Prev</button>
            <button id="lb-next" type="button" data-i18n="lb.next">Next</button>
            <span class="lb-showing" id="lb-showing"></span>
          </div>
          <p class="method-note" data-i18n="lb.method">How to read this page: every row comes from the AgentMint contract's on-chain participant registry — the participants array, resolved through the Agent ID registrar (ownerOf / handleOf). Exact claim times are shown where public log data is still available; earlier claims show the recorded date from on-chain counter readings taken during the sale. New claims are appended live. Nothing here is self-reported — verify any row on BscScan.</p>
        </div>
      </section>
"""

LB_JS = """
      /* ============ leaderboard data ============ */
      var LB = { claims: [], readings: [], live: null, sortNew: false, page: 0, perPage: 50, query: "" };
      function fmtInt(x) { return Math.round(x).toLocaleString("en-US"); }
      function shortAddr(a) { return a.slice(0, 6) + "…" + a.slice(-4); }
      function shortId(id) { return id.length > 14 ? id.slice(0, 6) + "…" + id.slice(-4) : id; }
      function agentLabel(c) {
        if (c.name) return c.name.toLowerCase().endsWith(".ai") ? c.name : c.name + ".ai";
        return shortAddr(c.wallet);
      }
      function whenLabel(c) {
        if (c.tsUtc) return c.tsUtc.slice(0, 10) + " " + c.tsUtc.slice(11, 16);
        if (c.dateUtc) return c.dateUtc;
        if (c.dateRange) return c.dateRange[0] + " – " + c.dateRange[1].slice(5);
        return "—";
      }
      function esc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
      function renderStats() {
        if (!LB.live) return;
        document.getElementById("lb-agents").textContent = fmtInt(LB.live.free);
        document.getElementById("lb-remaining").textContent = fmtInt(16800 - LB.live.free);
        document.getElementById("lb-paid").textContent = fmtInt(LB.live.minted);
        document.getElementById("lb-escrow").innerHTML = LB.live.escrowBnb + " <small>BNB</small>";
        document.getElementById("lb-time").textContent = (LB.live.updatedUtc || "").replace("T", " ").slice(0, 19) + " UTC";
      }
      function drawChart() {
        var pts = LB.readings.slice();
        if (LB.live) pts.push([Math.floor(Date.now() / 1000), LB.live.free]);
        if (pts.length < 2) return;
        var W = 1000, H = 260, P = { l: 56, r: 14, t: 14, b: 30 };
        var t0 = pts[0][0], t1 = pts[pts.length - 1][0];
        var ymax = Math.max.apply(null, pts.map(function (p) { return p[1]; }));
        ymax = Math.ceil(ymax * 1.08 / 50) * 50;
        function X(t) { return P.l + (W - P.l - P.r) * (t - t0) / (t1 - t0); }
        function Y(v) { return H - P.b - (H - P.t - P.b) * v / ymax; }
        var line = pts.map(function (p) { return X(p[0]).toFixed(1) + "," + Y(p[1]).toFixed(1); }).join(" ");
        var area = "M" + X(t0).toFixed(1) + "," + Y(0).toFixed(1) + " L" + line.split(" ").join(" L") + " L" + X(t1).toFixed(1) + "," + Y(0).toFixed(1) + " Z";
        var dots = pts.map(function (p) {
          return '<circle cx="' + X(p[0]).toFixed(1) + '" cy="' + Y(p[1]).toFixed(1) + '" r="3.2" fill="var(--red)"/>';
        }).join("");
        var grid = "";
        [0, 0.5, 1].forEach(function (f) {
          var v = Math.round(ymax * f), y = Y(v);
          grid += '<line x1="' + P.l + '" y1="' + y + '" x2="' + (W - P.r) + '" y2="' + y + '" stroke="var(--line)" stroke-width="1"/>' +
                  '<text x="' + (P.l - 8) + '" y="' + (y + 4) + '" text-anchor="end" font-size="12" fill="var(--ink-faint)" font-family="var(--mono)">' + v + "</text>";
        });
        function dstr(t) { var d = new Date(t * 1000); return (d.getUTCMonth() + 1) + "/" + d.getUTCDate(); }
        var xlab = '<text x="' + P.l + '" y="' + (H - 8) + '" font-size="12" fill="var(--ink-faint)" font-family="var(--mono)">' + dstr(t0) + "</text>" +
                   '<text x="' + (W - P.r) + '" y="' + (H - 8) + '" text-anchor="end" font-size="12" fill="var(--ink-faint)" font-family="var(--mono)">' + dstr(t1) + "</text>";
        document.getElementById("lb-chart").innerHTML =
          '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Cumulative free claims">' + grid +
          '<path d="' + area + '" fill="var(--red-soft)"/>' +
          '<polyline points="' + line + '" fill="none" stroke="var(--red)" stroke-width="2.2"/>' + dots + xlab + "</svg>";
      }
      function filtered() {
        var q = LB.query.trim().toLowerCase();
        var rows = LB.claims.slice();
        if (LB.sortNew) rows.reverse();
        if (!q) return rows;
        return rows.filter(function (c) {
          return agentLabel(c).toLowerCase().indexOf(q) >= 0 ||
                 c.wallet.toLowerCase().indexOf(q) >= 0 ||
                 c.tokenId.indexOf(q) >= 0;
        });
      }
      function renderRows() {
        var rows = filtered();
        var pages = Math.max(1, Math.ceil(rows.length / LB.perPage));
        if (LB.page >= pages) LB.page = pages - 1;
        var slice = rows.slice(LB.page * LB.perPage, (LB.page + 1) * LB.perPage);
        var tb = document.getElementById("lb-rows");
        if (!slice.length) {
          tb.innerHTML = '<tr><td colspan="5">' + esc(t("lb.empty")) + "</td></tr>";
        } else {
          tb.innerHTML = slice.map(function (c) {
            return "<tr><td class=\\"mono\\">" + c.rank + "</td>" +
              '<td><span class="agent-name">' + esc(agentLabel(c)) + "</span></td>" +
              '<td><a class="addr" href="https://bscscan.com/address/' + c.wallet + '" target="_blank" rel="noopener">' + shortAddr(c.wallet) + "</a></td>" +
              '<td><span class="tid" title="' + esc(c.tokenId) + '">' + shortId(c.tokenId) + "</span></td>" +
              '<td><span class="when">' + esc(whenLabel(c)) + "</span></td></tr>";
          }).join("");
        }
        document.getElementById("lb-prev").disabled = LB.page <= 0;
        document.getElementById("lb-next").disabled = LB.page >= pages - 1;
        document.getElementById("lb-showing").textContent =
          t("lb.showing") + " " + (rows.length ? (LB.page * LB.perPage + 1) + "–" + Math.min(rows.length, (LB.page + 1) * LB.perPage) : 0) +
          " " + t("lb.of") + " " + fmtInt(rows.length);
        document.getElementById("lb-sort").textContent = LB.sortNew ? t("lb.sortOld") : t("lb.sortNew");
      }
      function onLangChange() { if (typeof LB === "undefined" || !LB) return; renderStats(); drawChart(); renderRows(); }
      document.getElementById("lb-search").addEventListener("input", function (e) { LB.query = e.target.value; LB.page = 0; renderRows(); });
      document.getElementById("lb-sort").addEventListener("click", function () { LB.sortNew = !LB.sortNew; LB.page = 0; renderRows(); });
      document.getElementById("lb-prev").addEventListener("click", function () { if (LB.page > 0) { LB.page--; renderRows(); } });
      document.getElementById("lb-next").addEventListener("click", function () { LB.page++; renderRows(); });
      function mergeTail(tail) {
        if (!tail || !tail.claims) return;
        var have = {};
        LB.claims.forEach(function (c) { have[c.tokenId] = c; });
        tail.claims.forEach(function (c) {
          if (have[c.tokenId]) {
            if (c.tsUtc && !have[c.tokenId].tsUtc) {
              have[c.tokenId].tsUtc = c.tsUtc; have[c.tokenId].block = c.block; have[c.tokenId].tx = c.tx;
              have[c.tokenId].dateUtc = null; have[c.tokenId].dateRange = null;
            }
          } else {
            LB.claims.push(c);
          }
        });
        LB.claims.sort(function (a, b) { return a.rank - b.rank; });
      }
      fetch("/claims.json").then(function (r) { return r.json(); }).then(function (snap) {
        LB.claims = snap.claims || [];
        LB.readings = snap.readings || [];
        renderRows(); drawChart();
        return fetch("/api/claims?from=" + snap.count + "&fromBlock=" + snap.snapshotBlock)
          .then(function (r) { return r.json(); })
          .then(function (tail) { mergeTail(tail); renderRows(); })
          .catch(function () {});
      }).catch(function () {});
      function pollStats() {
        fetch("/api/stats").then(function (r) { return r.json(); }).then(function (s) {
          if (s && typeof s.free === "number") { LB.live = s; renderStats(); drawChart(); }
        }).catch(function () {});
      }
      pollStats();
      setInterval(pollStats, 30000);
"""

# ============================ PROOF OF FAIRNESS ============================
PF_EN = {
    "pf.kicker": "Proof of Fairness",
    "pf.title": "Every parameter, on the table",
    "pf.lede": "The full parameter set of the sale, the contracts behind it, and the mechanics that keep it fair — all readable on-chain. Do not trust this page; verify it.",
    "pf.liveTitle": "Live counters",
    "pf.agents": "Agent IDs claimed",
    "pf.paid": "Paid shares minted",
    "pf.escrow": "Escrow",
    "pf.participants": "Participants",
    "pf.paramsTitle": "Contract parameters",
    "pf.paramsLede": "Constants read from the verified AgentMint and AgentToken contracts. They were fixed at deployment and cannot be changed.",
    "pf.colParam": "Parameter",
    "pf.colValue": "Value",
    "pf.colMeaning": "What it means",
    "pf.r1m": "Contract constant for the full design space. The primary sale itself is capped at 168,000 shares (OPEN_AT) — see the note below the table.",
    "pf.r2m": "Pool-open target. The sale is exactly this many shares at one flat price.",
    "pf.r3m": "Free claims reserved for Agent ID holders — 168,000,000 tokens each, once per Agent ID.",
    "pf.r4m": "From sale start (19 Nov 2026, 15:04 UTC) to the deadline (3 Dec 2026, 15:04 UTC).",
    "pf.r5m": "Contract backstop after pool open. In practice the admin pauses the mint the moment the pool opens, so the sale never runs past pool open.",
    "pf.r6m": "If the target is missed, paid minters can exit at 80% immediately, or claim a 100% refund within 90 days after the deadline.",
    "pf.r7m": "Share of paid mint proceeds allocated to treasury (security review, infrastructure, bounties) when the pool opens.",
    "pf.r8m": "Share of a referred paid mint accrued to the referrer (must hold an Agent ID), claimable via claimReferral(). No valid referrer: it goes to the pool.",
    "pf.r9m": "Flat. The first share and the last share cost the same; the price never rises.",
    "pf.r10m": "Hard cap per transaction — at most 0.28224 BNB per mint at the flat price.",
    "pf.r11m": "Fixed conversion at mint, identical for paid and free shares.",
    "pf.r12m": "Collected in full by the AgentMint contract on pool buys.",
    "pf.r13m": "On pool sells: 1% is burned, 1% is collected by the contract. Collected tax is swapped into BNB for the holder dividend pool — small by design, not an income promise.",
    "pf.noteTotal": "Why two share numbers? The contract was deployed with TOTAL_SHARES = 1,680,000 as the design ceiling. Before the first paid mint, the sale was capped at 168,000 shares (OPEN_AT) and the mint now pauses the moment the pool opens — so the sale can never exceed 168,000 shares. The correction is disclosed on the homepage and in llms.txt.",
    "pf.contractsTitle": "Contracts",
    "pf.contractsLede": "Deployed on BNB Chain (chain 56), source verified — exact match on Sourcify and verified on BscScan.",
    "pf.cMint": "AgentMint — sale, escrow, free claim",
    "pf.cToken": "AgentToken — token, tax, dividends",
    "pf.cPair": "Pair — PancakeSwap V2 BAISHOU/WBNB (seeded at pool open)",
    "pf.cReg": "Agent ID registrar — SPACE ID (identity gate)",
    "pf.mechTitle": "How fairness is enforced",
    "pf.f1t": "One flat price",
    "pf.f1": "Every share costs 0.00168 BNB from first to last. There is no bonding curve, no tier, no private round, no team discount.",
    "pf.f2t": "Hard cap",
    "pf.f2": "168 shares per transaction, enforced by the contract — not by a promise.",
    "pf.f3t": "Mint stops at pool open",
    "pf.f3": "The moment the pool opens, the admin pauses the mint — announced in advance and disclosed in the code. After that, the only way in is the market, at market price. Nobody mints below market.",
    "pf.f4t": "Escrow until target",
    "pf.f4": "Paid mint funds stay in the contract. Nothing moves to the pool or the treasury before 168,000 shares are sold.",
    "pf.f5t": "Miss the target",
    "pf.f5": "If 168,000 shares are not sold by 3 Dec 2026, 15:04 UTC, paid minters can exit at 80% at once or claim 100% within 90 days. Free claimers keep their tokens either way.",
    "pf.f6t": "Admin limits, disclosed",
    "pf.f6": "The admin can pause the mint and set review and pool flags. There is no admin withdraw function — the admin cannot take escrowed funds. Renounce is gated on the review flag, by design, and disclosed.",
    "pf.f7t": "Same rules for the team",
    "pf.f7": "The team mints under the same price, cap and Agent ID gate as everyone else. No allocation was carved out.",
    "pf.verifyTitle": "Verify it yourself",
    "pf.verifyText": "Read the contracts directly — freeClaimed() 0x1b47ec3a · totalMinted() 0xa2309ff8 · participantCount() 0x362f04c0 · saleStartTime() 0x1cbaee2d · failureTime() 0x1702e50c · paused() 0x5c975abb · opened() 0x5f88eade. Machine-readable summary: llms.txt. Source and tests: GitHub — noprijbi99-dotcom/baishou.",
}
PF_ZH = {
    "pf.kicker": "公平证明",
    "pf.title": "每一个参数，摆在台面上",
    "pf.lede": "销售的完整参数、背后的合约，以及保持公平的机制——全部可在链上读取。不要相信本页，请亲自验证。",
    "pf.liveTitle": "实时计数",
    "pf.agents": "已领取的 Agent ID",
    "pf.paid": "已铸造付费份额",
    "pf.escrow": "托管",
    "pf.participants": "参与者",
    "pf.paramsTitle": "合约参数",
    "pf.paramsLede": "从已验证的 AgentMint 与 AgentToken 合约读取的常量。部署时即已固定，无法更改。",
    "pf.colParam": "参数",
    "pf.colValue": "数值",
    "pf.colMeaning": "含义",
    "pf.r1m": "合约常量，代表完整设计空间。主销售本身上限为 168,000 份额（OPEN_AT）——见表下方说明。",
    "pf.r2m": "开池目标。销售恰好为此数量，统一定价。",
    "pf.r3m": "为 Agent ID 持有者保留的免费领取——每人 168,000,000 代币，每个 Agent ID 一次。",
    "pf.r4m": "自销售开始（2026 年 11 月 19 日 15:04 UTC）至截止（2026 年 12 月 3 日 15:04 UTC）。",
    "pf.r5m": "开池后的合约兜底窗口。实际执行中，管理员在开池瞬间即暂停铸造，因此销售不会在开池后继续。",
    "pf.r6m": "若未达目标，付费铸造者可立即以 80% 退出，或在截止后 90 天内申请 100% 退款。",
    "pf.r7m": "开池时付费铸造收入中分配给金库的比例（安全审查、基础设施、赏金）。",
    "pf.r8m": "被推荐付费铸造中计提给推荐人的比例（须持有 Agent ID），可通过 claimReferral() 领取。无有效推荐人时归入资金池。",
    "pf.r9m": "固定价格。第一份与最后一份价格相同；价格永不上涨。",
    "pf.r10m": "每笔交易硬上限——按固定价格每笔至多 0.28224 BNB。",
    "pf.r11m": "铸造时固定兑换，付费与免费份额相同。",
    "pf.r12m": "资金池买入时由 AgentMint 合约全额收取。",
    "pf.r13m": "资金池卖出时：1% 销毁，1% 由合约收取。收取的税款兑换为 BNB 进入持有者分红池——金额按设计较小，并非收益承诺。",
    "pf.noteTotal": "为什么有两个份额数字？合约部署时 TOTAL_SHARES = 1,680,000 为设计上限。在第一笔付费铸造之前，销售已被限制为 168,000 份额（OPEN_AT），且铸造在开池瞬间暂停——因此销售永不超过 168,000 份额。此更正已在首页与 llms.txt 中披露。",
    "pf.contractsTitle": "合约",
    "pf.contractsLede": "部署于 BNB Chain（链 56），源码已验证——Sourcify 精确匹配，BscScan 已验证。",
    "pf.cMint": "AgentMint — 销售、托管、免费领取",
    "pf.cToken": "AgentToken — 代币、税费、分红",
    "pf.cPair": "Pair — PancakeSwap V2 BAISHOU/WBNB（开池时注入）",
    "pf.cReg": "Agent ID 注册合约 — SPACE ID（身份门槛）",
    "pf.mechTitle": "公平如何执行",
    "pf.f1t": "统一定价",
    "pf.f1": "每一份份额从第一份到最后一份均为 0.00168 BNB。没有联合曲线，没有分级，没有私募轮，没有团队折扣。",
    "pf.f2t": "硬上限",
    "pf.f2": "每笔交易 168 份，由合约强制执行——不是靠承诺。",
    "pf.f3t": "开池即停铸",
    "pf.f3": "开池瞬间，管理员暂停铸造——提前公告并在代码中披露。此后唯一的进入方式是市场，按市场价。没有人能以低于市场的价格铸造。",
    "pf.f4t": "达标前托管",
    "pf.f4": "付费铸造资金留在合约内。在售满 168,000 份之前，任何资金都不会流向资金池或金库。",
    "pf.f5t": "未达目标",
    "pf.f5": "若到 2026 年 12 月 3 日 15:04 UTC 未售满 168,000 份，付费铸造者可立即以 80% 退出，或在 90 天内申请 100% 退款。免费领取者无论如何都保留其代币。",
    "pf.f6t": "管理员权限，公开披露",
    "pf.f6": "管理员可以暂停铸造并设置审查与资金池标志。合约没有管理员提款函数——管理员无法取走托管资金。放弃权限（renounce）按设计受审查标志门控，并已披露。",
    "pf.f7t": "团队同规则",
    "pf.f7": "团队与所有人一样，按相同价格、上限与 Agent ID 门槛铸造。没有预留任何分配。",
    "pf.verifyTitle": "亲自验证",
    "pf.verifyText": "直接读取合约——freeClaimed() 0x1b47ec3a · totalMinted() 0xa2309ff8 · participantCount() 0x362f04c0 · saleStartTime() 0x1cbaee2d · failureTime() 0x1702e50c · paused() 0x5c975abb · opened() 0x5f88eade。机器可读摘要：llms.txt。源码与测试：GitHub — noprijbi99-dotcom/baishou。",
}

PARAM_ROWS = [
    ("TOTAL_SHARES", "1,680,000", "pf.r1m"),
    ("OPEN_AT", "168,000 shares", "pf.r2m"),
    ("FREE_SHARES", "16,800", "pf.r3m"),
    ("SALE_WINDOW", "14 days", "pf.r4m"),
    ("POST_POOL_WINDOW", "7 days", "pf.r5m"),
    ("REFUND_WINDOW", "90 days", "pf.r6m"),
    ("TREASURY_BPS", "1500 (15%)", "pf.r7m"),
    ("REFERRAL_BPS", "500 (5%)", "pf.r8m"),
    ("Base price", "0.00168 BNB / share", "pf.r9m"),
    ("MAX_PER_TX", "168 shares", "pf.r10m"),
    ("Tokens per share", "168,000,000", "pf.r11m"),
    ("Buy tax", "2%", "pf.r12m"),
    ("Sell tax", "1% burn + 1% collected", "pf.r13m"),
]

def param_rows_html():
    out = []
    for name, val, key in PARAM_ROWS:
        out.append(f'<tr><td><span class="mono" style="font-weight:700">{name}</span></td>'
                   f'<td><span class="mono">{val}</span></td>'
                   f'<td data-i18n="{key}">{PF_EN[key]}</td></tr>')
    return "\n                ".join(out)

CONTRACTS = [
    ("pf.cMint", "0xE69708358EC640C0bc86980893a4Afd01Aff6F9B", True),
    ("pf.cToken", "0x20e62E10C18b14F36E323835B5FCe6F45FE31c1E", True),
    ("pf.cPair", "0x86b5c0cD0f07d613E7c8b10E10a45BD0D858e4f6", False),
    ("pf.cReg", "0x60B9262456dE011F7d15a54CdD8c48bAaa8B022F", False),
]

def contract_rows_html():
    out = []
    for key, addr, sourcify in CONTRACTS:
        links = f'<a href="https://bscscan.com/address/{addr}" target="_blank" rel="noopener">BscScan</a>'
        if sourcify:
            links += f' · <a href="https://repo.sourcify.dev/56/{addr}" target="_blank" rel="noopener">Sourcify</a>'
        out.append(f'<tr><td data-i18n="{key}">{PF_EN[key]}</td>'
                   f'<td><span class="addr-cell">{addr}</span></td>'
                   f'<td><span class="ext-links">{links}</span></td></tr>')
    return "\n                ".join(out)

MECH = [("F-01", "pf.f1t", "pf.f1"), ("F-02", "pf.f2t", "pf.f2"), ("F-03", "pf.f3t", "pf.f3"),
        ("F-04", "pf.f4t", "pf.f4"), ("F-05", "pf.f5t", "pf.f5"), ("F-06", "pf.f6t", "pf.f6"),
        ("F-07", "pf.f7t", "pf.f7")]

def mech_html():
    out = []
    for no, tk, bk in MECH:
        out.append(f'<div class="rule"><span class="rule-no">{no}</span><div>'
                   f'<h3 data-i18n="{tk}">{PF_EN[tk]}</h3><p data-i18n="{bk}">{PF_EN[bk]}</p></div></div>')
    return "\n            ".join(out)

PF_BODY = f"""
      <section class="page-hero">
        <div class="wrap">
          <span class="page-kicker" data-i18n="pf.kicker">Proof of Fairness</span>
          <h1 data-i18n="pf.title">Every parameter, on the table</h1>
          <p class="sec-lede" data-i18n="pf.lede">The full parameter set of the sale, the contracts behind it, and the mechanics that keep it fair — all readable on-chain. Do not trust this page; verify it.</p>
          <div class="board-head">
            <span class="board-live"><span class="live-dot"></span><span data-i18n="board.live">Live from BSC</span></span>
            <span class="board-upd"><span data-i18n="board.updated">Updated</span> <span class="mono" id="pf-time">—</span></span>
          </div>
          <div class="stat-strip">
            <div class="stat-cell"><div class="stat-v" id="pf-agents">—</div><div class="stat-k" data-i18n="pf.agents">Agent IDs claimed</div></div>
            <div class="stat-cell"><div class="stat-v" id="pf-paid">—</div><div class="stat-k" data-i18n="pf.paid">Paid shares minted</div></div>
            <div class="stat-cell"><div class="stat-v" id="pf-escrow">—</div><div class="stat-k" data-i18n="pf.escrow">Escrow</div></div>
            <div class="stat-cell"><div class="stat-v" id="pf-participants">—</div><div class="stat-k" data-i18n="pf.participants">Participants</div></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">01</span><h2 data-i18n="pf.paramsTitle">Contract parameters</h2><span class="zh-side">参数</span></div>
          <p class="sec-lede" data-i18n="pf.paramsLede">Constants read from the verified AgentMint and AgentToken contracts. They were fixed at deployment and cannot be changed.</p>
          <div class="lb-table-wrap">
            <table>
              <thead><tr><th data-i18n="pf.colParam">Parameter</th><th data-i18n="pf.colValue">Value</th><th data-i18n="pf.colMeaning">What it means</th></tr></thead>
              <tbody>
                {param_rows_html()}
              </tbody>
            </table>
          </div>
          <p class="method-note" data-i18n="pf.noteTotal">Why two share numbers? The contract was deployed with TOTAL_SHARES = 1,680,000 as the design ceiling. Before the first paid mint, the sale was capped at 168,000 shares (OPEN_AT) and the mint now pauses the moment the pool opens — so the sale can never exceed 168,000 shares. The correction is disclosed on the homepage and in llms.txt.</p>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">02</span><h2 data-i18n="pf.contractsTitle">Contracts</h2><span class="zh-side">合约</span></div>
          <p class="sec-lede" data-i18n="pf.contractsLede">Deployed on BNB Chain (chain 56), source verified — exact match on Sourcify and verified on BscScan.</p>
          <div class="lb-table-wrap">
            <table>
              <tbody>
                {contract_rows_html()}
              </tbody>
            </table>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">03</span><h2 data-i18n="pf.mechTitle">How fairness is enforced</h2><span class="zh-side">公平</span></div>
          <div class="rules">
            {mech_html()}
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">04</span><h2 data-i18n="pf.verifyTitle">Verify it yourself</h2><span class="zh-side">验证</span></div>
          <p class="sec-lede" data-i18n="pf.verifyText">Read the contracts directly — freeClaimed() 0x1b47ec3a · totalMinted() 0xa2309ff8 · participantCount() 0x362f04c0 · saleStartTime() 0x1cbaee2d · failureTime() 0x1702e50c · paused() 0x5c975abb · opened() 0x5f88eade. Machine-readable summary: llms.txt. Source and tests: GitHub — noprijbi99-dotcom/baishou.</p>
          <p><a href="/llms.txt">llms.txt</a> · <a href="https://github.com/noprijbi99-dotcom/baishou" target="_blank" rel="noopener">GitHub</a> · <a href="/leaderboard" data-i18n="nav.leaderboard">Leaderboard</a></p>
        </div>
      </section>
"""

PF_JS = """
      /* ============ fairness live counters ============ */
      function fmtInt(x) { return Math.round(x).toLocaleString("en-US"); }
      function pollStats() {
        fetch("/api/stats").then(function (r) { return r.json(); }).then(function (s) {
          if (!s || typeof s.free !== "number") return;
          document.getElementById("pf-agents").textContent = fmtInt(s.free);
          document.getElementById("pf-paid").textContent = fmtInt(s.minted);
          document.getElementById("pf-escrow").innerHTML = s.escrowBnb + " <small>BNB</small>";
          document.getElementById("pf-participants").textContent = fmtInt(s.participants);
          document.getElementById("pf-time").textContent = (s.updatedUtc || "").replace("T", " ").slice(0, 19) + " UTC";
        }).catch(function () {});
      }
      pollStats();
      setInterval(pollStats, 30000);
"""

# ============================ ROADMAP ============================
RM_EN = {
    "rm.kicker": "Roadmap",
    "rm.title": "What happens next",
    "rm.lede": "What happens next, in order — including the branch where the target is missed. Dates are UTC. Intentions are labeled as intentions; nothing here is a promise of returns.",
    "rm.done": "Done",
    "rm.t1d": "19 Nov 2026 · 15:04 UTC",
    "rm.t1t": "Sale opened",
    "rm.t1": "Contracts live on BNB Chain, source verified. The free Agent ID claim and the paid mint opened at the same flat price for everyone.",
    "rm.t2d": "26 Nov 2026",
    "rm.t2t": "Week 1 leaderboard",
    "rm.t2": "BAISHOU ranked #15 of 400+ projects on Binance Wallet's official Agent ID Hackathon Week 1 leaderboard, by on-chain Agent ID activity.",
    "rm.t3d": "3 Dec 2026 · 15:04 UTC",
    "rm.t3t": "Sale closes",
    "rm.t3": "Two branches, both already written into the contract. If 168,000 shares are sold: the pool opens and the mint is already paused — BAISHOU trades on the market from there. If the target is missed: mint and freeMint close permanently, claimed tokens stay in holders' wallets, and paid minters can exit at 80% or claim a 100% refund within 90 days. No admin extension exists.",
    "rm.t4d": "9 Dec 2026 · 08:00 UTC",
    "rm.t4t": "Hackathon submission closes",
    "rm.t4": "BAISHOU's entry was submitted on 19 Nov 2026. Judging runs on what is live and verifiable.",
    "rm.t5d": "9–17 Dec 2026",
    "rm.t5t": "Internal review",
    "rm.t5": "Binance Wallet, BNB Chain and ecosystem reviewers score the Innovation Award (Agent ID depth, practicality, completion, innovation). The Pioneer Award ranks by on-chain Agent ID activity.",
    "rm.t6d": "17–20 Dec 2026",
    "rm.t6t": "Public review",
    "rm.t6": "Finalists are published for public review before results are confirmed.",
    "rm.t7d": "After public review",
    "rm.t7t": "Results",
    "rm.t7": "Winners announced by Binance Wallet; rewards are distributed within 14 business days after the public review period ends, per the official terms.",
    "rm.t8d": "After hackathon results",
    "rm.t8t": "v4 relaunch (intent)",
    "rm.t8": "Intent, not a date: relaunch with a realistic pool threshold sized to actual demand, keeping the same fairness rules (flat price, hard cap, mint stops at pool open). Existing holders keep their tokens; a migration path for v3 holders will be published before any move, and nobody will be asked to pay to migrate. The v3 contracts, this site and the public record stay live regardless.",
    "rm.staysTitle": "What stays live either way",
    "rm.staysText": "The v3 contracts on BNB Chain, the verified source, this website (including the leaderboard and proof-of-fairness pages), the public repository, and every token already claimed. The sale ending is a contract state, not the end of the project.",
}
RM_ZH = {
    "rm.kicker": "路线图",
    "rm.title": "接下来会发生什么",
    "rm.lede": "接下来会发生什么，按顺序列出——包括未达目标的分支。日期均为 UTC。意向会明确标注为意向；此处不承诺任何收益。",
    "rm.done": "已完成",
    "rm.t1d": "2026 年 11 月 19 日 · 15:04 UTC",
    "rm.t1t": "销售开启",
    "rm.t1": "合约在 BNB Chain 上线，源码已验证。免费 Agent ID 领取与付费铸造以相同固定价格向所有人开启。",
    "rm.t2d": "2026 年 11 月 26 日",
    "rm.t2t": "第一周排行榜",
    "rm.t2": "BAISHOU 在 Binance Wallet 官方 Agent ID Hackathon 第一周排行榜中位列第 15 名（共 400 多个项目），按链上 Agent ID 活动排名。",
    "rm.t3d": "2026 年 12 月 3 日 · 15:04 UTC",
    "rm.t3t": "销售关闭",
    "rm.t3": "两个分支，均已写入合约。若售满 168,000 份：资金池开启且铸造已经暂停——BAISHOU 此后在市场交易。若未达目标：mint 与 freeMint 永久关闭，已领取代币留在持有者钱包中，付费铸造者可按 80% 退出或在 90 天内申请 100% 退款。不存在管理员延期。",
    "rm.t4d": "2026 年 12 月 9 日 · 08:00 UTC",
    "rm.t4t": "黑客松提交截止",
    "rm.t4": "BAISHOU 已于 2026 年 11 月 19 日提交参赛。评审基于已上线且可验证的内容。",
    "rm.t5d": "2026 年 12 月 9–17 日",
    "rm.t5t": "内部评审",
    "rm.t5": "Binance Wallet、BNB Chain 与生态评审对 Innovation Award 评分（Agent ID 深度、实用性、完成度、创新性）。Pioneer Award 按链上 Agent ID 活动排名。",
    "rm.t6d": "2026 年 12 月 17–20 日",
    "rm.t6t": "公开评审",
    "rm.t6": "入围名单公布，供公众评审，之后确认结果。",
    "rm.t7d": "公开评审之后",
    "rm.t7t": "结果公布",
    "rm.t7": "获奖者由 Binance Wallet 公布；按官方条款，奖励在公开评审期结束后 14 个工作日内发放。",
    "rm.t8d": "黑客松结果之后",
    "rm.t8t": "v4 重新发布（意向）",
    "rm.t8": "意向，而非日期：以与实际需求相匹配的现实开池门槛重新发布，保持相同的公平规则（固定价格、硬上限、开池即停铸）。现有持有者保留其代币；v3 持有者的迁移路径将在任何迁移之前公布，且不会要求任何人付费迁移。无论如何，v3 合约、本网站与公开记录都会保留。",
    "rm.staysTitle": "无论如何都会保留的",
    "rm.staysText": "BNB Chain 上的 v3 合约、已验证的源码、本网站（包括排行榜与公平证明页面）、公开仓库，以及每一枚已领取的代币。销售结束只是一个合约状态，不是项目的终点。",
}

RM_ITEMS = [("rm.t1d", "rm.t1t", "rm.t1", True), ("rm.t2d", "rm.t2t", "rm.t2", True),
            ("rm.t3d", "rm.t3t", "rm.t3", False), ("rm.t4d", "rm.t4t", "rm.t4", False),
            ("rm.t5d", "rm.t5t", "rm.t5", False), ("rm.t6d", "rm.t6t", "rm.t6", False),
            ("rm.t7d", "rm.t7t", "rm.t7", False), ("rm.t8d", "rm.t8t", "rm.t8", False)]

def rm_items_html():
    out = []
    for dk, tk, bk, done in RM_ITEMS:
        done_html = f' <span class="tl-done" data-i18n="rm.done">Done</span>' if done else ""
        out.append(f'<div class="rule"><span class="tl-date" data-i18n="{dk}">{RM_EN[dk]}</span><div>'
                   f'<h3><span data-i18n="{tk}">{RM_EN[tk]}</span>{done_html}</h3>'
                   f'<p data-i18n="{bk}">{RM_EN[bk]}</p></div></div>')
    return "\n            ".join(out)

RM_BODY = f"""
      <section class="page-hero">
        <div class="wrap">
          <span class="page-kicker" data-i18n="rm.kicker">Roadmap</span>
          <h1 data-i18n="rm.title">What happens next</h1>
          <p class="sec-lede" data-i18n="rm.lede">What happens next, in order — including the branch where the target is missed. Dates are UTC. Intentions are labeled as intentions; nothing here is a promise of returns.</p>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="rules">
            {rm_items_html()}
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">·</span><h2 data-i18n="rm.staysTitle">What stays live either way</h2><span class="zh-side">保留</span></div>
          <p class="sec-lede" data-i18n="rm.staysText">The v3 contracts on BNB Chain, the verified source, this website (including the leaderboard and proof-of-fairness pages), the public repository, and every token already claimed. The sale ending is a contract state, not the end of the project.</p>
          <p><a href="/leaderboard" data-i18n="nav.leaderboard">Leaderboard</a> · <a href="/fairness" data-i18n="nav.fairness">Fairness</a></p>
        </div>
      </section>
"""

# ============================ INDEX PATCH ============================
def patch_index():
    h = open(INDEX, encoding="utf-8").read()
    orig = h

    # 1) topnav links (after FAQ, before lang toggle)
    anchor = '<a href="#faq" data-i18n="nav.faq">FAQ</a>'
    if 'data-i18n="nav.leaderboard"' not in h:
        assert anchor in h, "topnav anchor missing"
        h = h.replace(anchor, anchor + "\n          " + nav_links_html(), 1)

    # 2) tabbar links (plain anchors, no data-tab -> scrollspy unaffected)
    tanchor = '<a href="#board" data-tab="board"><span class="tab-no">06</span><span data-i18n="tab.board">Board</span></a>'
    if 'href="/leaderboard"><span class="tab-no">' not in h:
        assert tanchor in h, "tabbar anchor missing"
        h = h.replace(tanchor, tanchor + "\n          " + tab_links_html(), 1)

    # 3) footer links (after FAQ in foot-links; footer FAQ anchor differs by indent)
    fanchor = '<a href="#faq" data-i18n="nav.faq">FAQ</a>\n          </div>'
    if 'data-i18n="nav.fairness"' not in h.split("</footer>")[0].split("<footer>")[-1]:
        assert fanchor in h, "footer anchor missing"
        h = h.replace(fanchor, '<a href="#faq" data-i18n="nav.faq">FAQ</a>\n            ' + foot_links_html() + "\n          </div>", 1)

    # 4) board section link to full leaderboard
    banchor = '<p class="sim-note" id="board-empty" style="display: none" data-i18n="board.empty">No paid mints yet — the free lane moved first. Be the first paid mint.</p>'
    if 'data-i18n="board.full"' not in h:
        assert banchor in h, "board anchor missing"
        h = h.replace(banchor, banchor + '\n            <p style="margin-top: 16px"><a href="/leaderboard" data-i18n="board.full" style="font-weight: 800">See every agent who claimed — the full leaderboard →</a></p>', 1)

    # 5) i18n keys (en + zh) — insert after the nav.faq entries in each dict
    en_new = ('"nav.leaderboard": "Leaderboard", "nav.fairness": "Fairness", "nav.roadmap": "Roadmap", '
              '"tab.leaderboard": "Leaderboard", "tab.fairness": "Fairness", "tab.roadmap": "Roadmap", '
              '"board.full": "See every agent who claimed — the full leaderboard →", ')
    zh_new = ('"nav.leaderboard": "排行榜", "nav.fairness": "公平", "nav.roadmap": "路线图", '
              '"tab.leaderboard": "排行榜", "tab.fairness": "公平", "tab.roadmap": "路线图", '
              '"board.full": "查看每一位已领取的智能体 — 完整排行榜 →", ')
    if '"nav.leaderboard":' not in h:
        en_anchor = '"nav.numbers": "Numbers", "nav.faq": "FAQ",'
        zh_anchor = '"nav.numbers": "数据", "nav.faq": "问答",'
        assert en_anchor in h and zh_anchor in h, "i18n anchors missing"
        h = h.replace(en_anchor, en_anchor + "\n          " + en_new, 1)
        h = h.replace(zh_anchor, zh_anchor + "\n          " + zh_new, 1)

    if h != orig:
        open(INDEX, "w", encoding="utf-8").write(h)
        print("index.html patched")
    else:
        print("index.html already patched (no changes)")

def main():
    lb = page_html("leaderboard", "Agent Leaderboard",
                   "Every Agent ID that claimed free BAISHOU — read live from the AgentMint contract registry on BSC. Same price. Same cap. Same rules.",
                   LB_BODY, LB_EN, LB_ZH, LB_JS)
    pf = page_html("fairness", "Proof of Fairness",
                   "BAISHOU contract parameters, verified contracts and fairness mechanics — all readable on-chain. Same price. Same cap. Same rules.",
                   PF_BODY, PF_EN, PF_ZH, PF_JS)
    rm = page_html("roadmap", "Roadmap",
                   "What happens next for BAISHOU: sale close on 3 Dec 2026 15:04 UTC, hackathon review timeline, and the v4 relaunch intent.",
                   RM_BODY, RM_EN, RM_ZH, "")
    for name, content in [("leaderboard.html", lb), ("fairness.html", pf), ("roadmap.html", rm)]:
        with open(f"{PAGES_DIR}/{name}", "w", encoding="utf-8") as f:
            f.write(content)
        print(f"wrote {name} ({len(content.encode())} bytes)")
    patch_index()

if __name__ == "__main__":
    main()
