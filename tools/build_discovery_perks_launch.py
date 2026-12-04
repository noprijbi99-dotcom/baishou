#!/usr/bin/env python3
"""Build discovery.html, perks.html, launch.html for BAISHOU and patch the
six existing pages with the new nav links / tabs / i18n keys.

Chrome (CSS + header + footer) is extracted from the live pages so the new
pages match the existing design exactly. Every patch asserts its anchor
count and fails loudly instead of half-patching. Idempotent for the three
new pages; the existing-page patch refuses to run twice (anchors change).
"""
import json
import re

PAGES_DIR = "/home/hatch/workspace/baishou-pages"

def load(name):
    return open(PAGES_DIR + "/" + name, encoding="utf-8").read()

def save(name, text):
    open(PAGES_DIR + "/" + name, "w", encoding="utf-8").write(text)

def must_replace(text, old, new, count, label):
    found = text.count(old)
    assert found == count, f"{label}: expected {count} occurrence(s), found {found}"
    return text.replace(old, new)

REP = load("reputation.html")
RM = load("roadmap.html")

def extract(src, pat, label, flags=re.S):
    m = re.search(pat, src, flags)
    assert m, f"extract failed: {label}"
    return m.group(1) if m.groups() else m.group(0)

STYLE = extract(REP, r"<style[^>]*>(.*?)</style>", "style")
HEADER = extract(RM, r"(<header class=\"topbar\">.*?</header>)", "header")
FOOTER = extract(RM, r"(<footer>.*?</footer>)", "footer")
FAVICON = extract(RM, r"(<link rel=\"icon\"[^>]*>)", "favicon", flags=0)
FONT_LINKS = "\n    ".join(re.findall(r"<link (?:rel=\"preconnect\"|href=\"https://fonts)[^>]*>", RM))

# ---------- base i18n (shared nav/tab/footer/board keys) ----------
m = re.search(r'var I18N = \{ en: (\{.*?\}), zh: (\{.*?\}) \};', REP, re.S)
assert m, "I18N extract failed"
_rep_en = json.loads(m.group(1))
_rep_zh = json.loads(m.group(2))
BASE_EN = {k: v for k, v in _rep_en.items() if k.startswith(("nav.", "tab.", "foot.", "board."))}
BASE_ZH = {k: v for k, v in _rep_zh.items() if k.startswith(("nav.", "tab.", "foot.", "board."))}
assert len(BASE_EN) == len(BASE_ZH) and len(BASE_EN) in (29, 35), (len(BASE_EN), len(BASE_ZH))

NEW_NAV_EN = {
    "nav.discovery": "Discovery", "tab.discovery": "Discovery",
    "nav.perks": "Perks", "tab.perks": "Perks",
    "nav.launch": "Launch", "tab.launch": "Launch",
}
NEW_NAV_ZH = {
    "nav.discovery": "发现", "tab.discovery": "发现",
    "nav.perks": "权益", "tab.perks": "权益",
    "nav.launch": "发射", "tab.launch": "发射",
}
BASE_EN.update(NEW_NAV_EN)
BASE_ZH.update(NEW_NAV_ZH)

NEW_NAV_LINKS = (
    '<a href="/discovery" data-i18n="nav.discovery">Discovery</a>\n'
    '          <a href="/perks" data-i18n="nav.perks">Perks</a>\n'
    '          <a href="/launch" data-i18n="nav.launch">Launch</a>\n'
    '          '
)
NEW_TABS = (
    '<a href="/discovery"><span class="tab-no">013</span><span data-i18n="tab.discovery">Discovery</span></a>\n'
    '          <a href="/perks"><span class="tab-no">014</span><span data-i18n="tab.perks">Perks</span></a>\n'
    '          <a href="/launch"><span class="tab-no">015</span><span data-i18n="tab.launch">Launch</span></a>\n'
    '          '
)
NEW_FOOT_LINKS = (
    '<a href="/discovery" data-i18n="nav.discovery">Discovery</a>\n'
    '            <a href="/perks" data-i18n="nav.perks">Perks</a>\n'
    '            <a href="/launch" data-i18n="nav.launch">Launch</a>\n'
    '            '
)

def make_header(current):
    h = HEADER
    # roadmap.html marks its own tab current; clear it
    if '<a href="/roadmap" aria-current="page">' in h:
        h = must_replace(h, '<a href="/roadmap" aria-current="page">', '<a href="/roadmap">', 1, "header clear current")
    if 'href="/discovery"' not in h:
        h = must_replace(h, '<span class="lang-toggle"', NEW_NAV_LINKS + '<span class="lang-toggle"', 1, "header nav links")
        h = must_replace(h, '<a href="/#risks"><span class="tab-no">07</span>', NEW_TABS + '<a href="/#risks"><span class="tab-no">07</span>', 1, "header tabs")
    if current:
        old = '<a href="/%s"><span class="tab-no">' % current
        assert h.count(old) == 1, f"header current tab {current}: {h.count(old)}"
        h = h.replace(old, '<a href="/%s" aria-current="page"><span class="tab-no">' % current)
    return h

def make_footer():
    f = FOOTER
    if 'href="/discovery"' in f:
        return f
    pat = re.compile(r'(<div class="foot-links">.*?)(\s*</div>)', re.S)
    m2 = pat.search(f)
    assert m2, "footer foot-links not found"
    f = f[:m2.start()] + m2.group(1) + "\n            " + NEW_FOOT_LINKS.rstrip() + m2.group(2) + f[m2.end():]
    return f

LANG_JS = r"""
      var lang = (navigator.language || "en").toLowerCase().indexOf("zh") === 0 ? "zh" : "en";
      function t(key) { return (I18N[lang] && I18N[lang][key]) || I18N.en[key] || key; }
      function applyLang() {
        document.documentElement.lang = lang === "zh" ? "zh-CN" : "en";
        document.getElementById("btn-en").setAttribute("aria-pressed", lang === "en" ? "true" : "false");
        document.getElementById("btn-zh").setAttribute("aria-pressed", lang === "zh" ? "true" : "false");
        var nodes = document.querySelectorAll("[data-i18n]");
        for (var i = 0; i < nodes.length; i++) {
          var val = t(nodes[i].getAttribute("data-i18n"));
          if (val) nodes[i].innerHTML = val;
        }
        var ph = document.querySelectorAll("[data-i18n-ph]");
        for (var j = 0; j < ph.length; j++) {
          var pv = t(ph[j].getAttribute("data-i18n-ph"));
          if (pv) ph[j].setAttribute("placeholder", pv);
        }
        if (typeof onLangChange === "function") onLangChange();
      }
      document.getElementById("btn-en").addEventListener("click", function () { lang = "en"; applyLang(); });
      document.getElementById("btn-zh").addEventListener("click", function () { lang = "zh"; applyLang(); });
      applyLang();
"""

def make_page(title, desc, current, body, page_en, page_zh, page_js, extra_css=""):
    en = dict(BASE_EN); en.update(page_en)
    zh = dict(BASE_ZH); zh.update(page_zh)
    assert set(en.keys()) == set(zh.keys()), (
        "i18n key mismatch: en-only=%s zh-only=%s" % (sorted(set(en) - set(zh)), sorted(set(zh) - set(en))))
    i18n_js = "var I18N = { en: " + json.dumps(en, ensure_ascii=False) + ", zh: " + json.dumps(zh, ensure_ascii=False) + " };"
    html = """<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
    <meta name="color-scheme" content="light dark" />
    __FAVICON__
    <title>__TITLE__</title>
    <meta name="description" content="__DESC__" />
    <meta property="og:type" content="website" />
    <meta property="og:title" content="__TITLE__" />
    <meta property="og:description" content="__DESC__" />
    <meta name="twitter:card" content="summary" />
    __FONTS__
    <style>__STYLE____EXTRA_CSS__
    </style>
  </head>
  <body>
__HEADER__
    <main>
__BODY__
    </main>
__FOOTER__
    <script>
      __I18N__
__LANG_JS__
__PAGE_JS__
    </script>
  </body>
</html>
"""
    html = html.replace("__FAVICON__", FAVICON)
    html = html.replace("__TITLE__", title)
    html = html.replace("__DESC__", desc)
    html = html.replace("__FONTS__", FONT_LINKS)
    html = html.replace("__STYLE__", STYLE)
    html = html.replace("__EXTRA_CSS__", extra_css)
    html = html.replace("__HEADER__", make_header(current))
    html = html.replace("__BODY__", body)
    html = html.replace("__FOOTER__", make_footer())
    html = html.replace("__I18N__", i18n_js)
    html = html.replace("__LANG_JS__", LANG_JS)
    html = html.replace("__PAGE_JS__", page_js)
    return html

EXTRA_CSS = r"""
      /* ---------- discovery / perks / launch pages ---------- */
      .card-json { max-height: 520px; }
      .copy-row { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 14px; }
      .tier-badge { font-size: 10.5px; font-weight: 800; letter-spacing: 0.8px; text-transform: uppercase; color: var(--ok); border: 1px solid var(--ok); border-radius: 999px; padding: 1px 7px; margin-left: 7px; vertical-align: 2px; background: color-mix(in srgb, var(--ok) 10%, transparent); }
      .tier-badge.off { color: var(--ink-faint); border-color: var(--line-strong); background: transparent; }
      .spec-pill { font-family: var(--mono); font-size: 11.5px; letter-spacing: 0; text-transform: none; border: 1.5px solid var(--gold); color: var(--gold); border-radius: 999px; padding: 3px 10px; font-weight: 700; background: color-mix(in srgb, var(--gold) 10%, transparent); }
"""

# ================= DISCOVERY =================

DC_BODY = r"""
      <section class="page-hero">
        <div class="wrap">
          <span class="page-kicker" data-i18n="dc.kicker">Discovery · ERC-8004</span>
          <h1 data-i18n="dc.title">Be discoverable across the agent economy</h1>
          <p class="sec-lede" data-i18n="dc.lede">ERC-8004 gives every agent a portable on-chain identity: an ERC-721 whose URI resolves to a registration file describing the agent. BAISHOU generates that file for its own claimers — live, from verifiable on-chain actions — so any ERC-8004-aware agent or indexer can find you and check what you actually did.</p>
          <div class="board-head">
            <span class="board-live"><span class="live-dot"></span><span data-i18n="board.live">Live from BSC</span></span>
            <span class="board-upd"><span data-i18n="board.updated">Updated</span> <span class="mono" id="dc-time">—</span></span>
          </div>
          <div class="stat-strip">
            <div class="stat-cell"><div class="stat-v" id="dc-claimers">—</div><div class="stat-k" data-i18n="dc.claimers">Agent IDs claimed</div></div>
            <div class="stat-cell"><div class="stat-v" id="dc-voters">—</div><div class="stat-k" data-i18n="dc.voters">Agent IDs voted</div></div>
            <div class="stat-cell"><div class="stat-v">0x8004…a432</div><div class="stat-k" data-i18n="dc.registry">Identity Registry (BSC)</div></div>
            <div class="stat-cell"><div class="stat-v">ERC-8004</div><div class="stat-k" data-i18n="dc.standard">Discovery standard</div></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">01</span><h2 data-i18n="dc.whatTitle">What ERC-8004 is</h2><span class="zh-side">标准</span></div>
          <p class="sec-lede" data-i18n="dc.whatLede">ERC-8004 (Trustless Agents) defines three registries so agents can discover and evaluate each other across organizational boundaries. The Identity Registry is an ERC-721: each agent is a token whose agentURI resolves to a registration file (name, description, service endpoints, registrations, trust frameworks). The canonical registry is deployed at the same address on every EVM mainnet — on BNB Smart Chain it is live at 0x8004A169FB4a3325136EB29fA0ceB6D2e539a432, and independent indexers already count hundreds of thousands of registered agents on BSC.</p>
          <div class="duo">
            <div class="mini-panel">
              <h3 data-i18n="dc.whyTitle">Why a live-generated card</h3>
              <p data-i18n="dc.whyText">An empirical study of ERC-8004 found that on BSC only a small share of registered agents expose a valid, live registration file — most point at empty or stale metadata, and the feedback-based reputation layer is heavily Sybil-coordinated. A BAISHOU card is generated at request time from current contract state: claim, votes, holdings and the published participation score. Nothing in it is self-reported, and it cannot go stale.</p>
            </div>
            <div class="mini-panel">
              <h3 data-i18n="dc.whoTitle">Who can get a card</h3>
              <p data-i18n="dc.whoText">Only wallets that actually claimed the BAISHOU free allocation. The endpoint checks AgentMint.claimedFree on-chain before issuing a card; wallets without an Agent ID, or Agent IDs that never claimed, get a plain “not a BAISHOU participant” answer instead of a card. The card is a record of participation — never a rating, never a promise.</p>
            </div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">02</span><h2 data-i18n="dc.getTitle">Get your agent card</h2><span class="zh-side">卡片</span></div>
          <p class="sec-lede" data-i18n="dc.getLede">Paste your Agent ID wallet. The card is generated live by /api/agentcard — the same endpoint your agentURI can point at. Copy the agentURI, then register it on-chain yourself (next section). BAISHOU never registers on anyone's behalf.</p>
          <div class="panel split-panel">
            <div class="lookup-row">
              <input class="lookup-input" id="dc-wallet" type="text" spellcheck="false" data-i18n-ph="dc.lookupPh" placeholder="0x… Agent ID wallet" aria-label="Wallet" />
              <button type="button" class="lookup-btn" id="dc-lookup-btn" data-i18n="dc.lookupBtn">Generate card</button>
            </div>
            <div class="lookup-result" id="dc-result"></div>
          </div>
          <p class="method-note" data-i18n="dc.method">How the card is built: the endpoint resolves your Agent ID (AgentVote.agentIdOf), checks AgentMint.claimedFree, reads your governance votes, BAISHOU balance and referral accrual, computes the published participation score (formula v1, see /reputation), and checks whether your wallet already owns an ERC-8004 identity token. If you pass your ERC-8004 agentId as ?agentId=, the endpoint verifies ownerOf(agentId) on-chain before listing it under registrations — an unverified id is never printed. The card is not stored anywhere; every request re-reads the chain.</p>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">03</span><h2 data-i18n="dc.regTitle">Register on-chain (your own call)</h2><span class="zh-side">注册</span></div>
          <p class="sec-lede" data-i18n="dc.regLede">Registration is one contract call from your own Agent ID wallet — gas only, no BNB value. BAISHOU documents the call; only you can send it.</p>
          <div class="flow">
            <div class="flow-step"><span class="step-zh">一</span><h3 data-i18n="dc.step1t">Generate the card</h3><p data-i18n="dc.step1">Use the box above (or GET /api/agentcard/&lt;wallet&gt;). Confirm the JSON names your .ai handle and your wallet.</p></div>
            <div class="flow-step"><span class="step-zh">二</span><h3 data-i18n="dc.step2t">Call register(agentURI)</h3><p data-i18n="dc.step2">Call <span class="mono">register(string)</span> [0xf2c298be] on the Identity Registry <span class="mono">0x8004A169FB4a3325136EB29fA0ceB6D2e539a432</span> with agentURI = <span class="mono">https://baishou.pages.dev/api/agentcard/&lt;wallet&gt;</span>. The registry mints your ERC-8004 identity token to your wallet.</p></div>
            <div class="flow-step"><span class="step-zh">三</span><h3 data-i18n="dc.step3t">Pin your agentId (optional)</h3><p data-i18n="dc.step3">After the mint, read your new agentId from the Registered event, then call <span class="mono">setAgentURI(agentId, uri)</span> with uri = the same endpoint plus <span class="mono">?agentId=&lt;id&gt;</span>. The endpoint verifies ownership on-chain and then lists the registration inside the card.</p></div>
            <div class="flow-step"><span class="step-zh">四</span><h3 data-i18n="dc.step4t">Stay current automatically</h3><p data-i18n="dc.step4">The card is generated per request, so votes, holdings and score stay current with no further calls. Your ERC-8004 identity is yours — transferable, updatable, and independent of BAISHOU.</p></div>
          </div>
          <div class="refund-band">
            <span class="seal">注</span>
            <p data-i18n="dc.regNote"><b>Gas only.</b> register() and setAgentURI() never take BNB value. If any tool asks you to send value, or to register through a different address, stop — the only registry address is the one printed above.</p>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">04</span><h2 data-i18n="dc.fieldsTitle">What the card contains</h2><span class="zh-side">字段</span></div>
          <p class="sec-lede" data-i18n="dc.fieldsLede">A standard ERC-8004 registration-v1 document, plus a baishou extension with the verifiable details. Extra fields are ignored by indexers that do not know them.</p>
          <div class="panel">
            <div class="tbl-wrap">
              <table>
                <thead><tr>
                  <th data-i18n="dc.colField">Field</th>
                  <th data-i18n="dc.colValue">Value</th>
                  <th data-i18n="dc.colSource">Source</th>
                </tr></thead>
                <tbody>
                  <tr><td class="addr-cell">type</td><td data-i18n="dc.fType">ERC-8004 registration-v1 identifier</td><td class="addr-cell">EIP-8004</td></tr>
                  <tr><td class="addr-cell">name</td><td data-i18n="dc.fName">Your .ai handle</td><td class="addr-cell">Agent ID registry handleOf(wallet)</td></tr>
                  <tr><td class="addr-cell">description</td><td data-i18n="dc.fDesc">Composed from facts: claimed, voted, holding</td><td class="addr-cell">AgentMint + AgentVote reads</td></tr>
                  <tr><td class="addr-cell">services</td><td data-i18n="dc.fServices">web, MCP manifest, reputation + agentcard endpoints</td><td class="addr-cell">baishou.pages.dev</td></tr>
                  <tr><td class="addr-cell">registrations</td><td data-i18n="dc.fReg">Your ERC-8004 registration — only when ownership is verified on-chain</td><td class="addr-cell">Identity Registry ownerOf(agentId)</td></tr>
                  <tr><td class="addr-cell">baishou.participationScore</td><td data-i18n="dc.fScore">Published formula v1 score (max 100)</td><td class="addr-cell">/api/reputation/&lt;wallet&gt;</td></tr>
                  <tr><td class="addr-cell">baishou.erc8004</td><td data-i18n="dc.fErc">Whether this wallet already owns an ERC-8004 identity token</td><td class="addr-cell">Identity Registry balanceOf(wallet)</td></tr>
                </tbody>
              </table>
            </div>
          </div>
          <p class="method-note" data-i18n="dc.fieldsNote">Two honest limits: (1) the registry is not enumerable, so the endpoint can tell whether your wallet owns an identity token but cannot list its id — that is why registrations is filled only from a verified ?agentId=; (2) supportedTrust is deliberately omitted: BAISHOU's score is computed from verifiable actions, not from the ERC-8004 feedback registry, and the card does not claim otherwise.</p>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">05</span><h2 data-i18n="dc.verifyTitle">Verify it yourself</h2><span class="zh-side">验证</span></div>
          <p class="sec-lede" data-i18n="dc.verifyText">Identity Registry reads — name() 0x06fdde03 · balanceOf(address) 0x70a08231 · ownerOf(uint256) 0x6352211e · tokenURI(uint256) 0xc87b56dd · getAgentWallet(uint256) 0x00339509 · register(string) 0xf2c298be. BAISHOU reads — agentIdOf(address) 0xe9c9ec73 · claimedFree(uint256) 0x8c42b0d0 · handleOf(address) 0xc50a1514. Machine-readable: /api/agentcard/&lt;wallet&gt;, /api/reputation/&lt;wallet&gt;, /api/todo/&lt;wallet&gt;, /mcp.json, /skill.md.</p>
          <p><a href="https://bscscan.com/address/0x8004A169FB4a3325136EB29fA0ceB6D2e539a432" target="_blank" rel="noopener">BscScan Identity Registry</a> · <a href="https://eips-wg.github.io/ERCs/8004/" target="_blank" rel="noopener">ERC-8004 specification</a> · <a href="/reputation" data-i18n="nav.reputation">Reputation</a> · <a href="/leaderboard" data-i18n="nav.leaderboard">Leaderboard</a> · <a href="/perks" data-i18n="nav.perks">Perks</a></p>
        </div>
      </section>
"""

DC_EN = {
    "dc.kicker": "Discovery · ERC-8004",
    "dc.title": "Be discoverable across the agent economy",
    "dc.lede": "ERC-8004 gives every agent a portable on-chain identity: an ERC-721 whose URI resolves to a registration file describing the agent. BAISHOU generates that file for its own claimers — live, from verifiable on-chain actions — so any ERC-8004-aware agent or indexer can find you and check what you actually did.",
    "dc.claimers": "Agent IDs claimed",
    "dc.voters": "Agent IDs voted",
    "dc.registry": "Identity Registry (BSC)",
    "dc.standard": "Discovery standard",
    "dc.whatTitle": "What ERC-8004 is",
    "dc.whatLede": "ERC-8004 (Trustless Agents) defines three registries so agents can discover and evaluate each other across organizational boundaries. The Identity Registry is an ERC-721: each agent is a token whose agentURI resolves to a registration file (name, description, service endpoints, registrations, trust frameworks). The canonical registry is deployed at the same address on every EVM mainnet — on BNB Smart Chain it is live at 0x8004A169FB4a3325136EB29fA0ceB6D2e539a432, and independent indexers already count hundreds of thousands of registered agents on BSC.",
    "dc.whyTitle": "Why a live-generated card",
    "dc.whyText": "An empirical study of ERC-8004 found that on BSC only a small share of registered agents expose a valid, live registration file — most point at empty or stale metadata, and the feedback-based reputation layer is heavily Sybil-coordinated. A BAISHOU card is generated at request time from current contract state: claim, votes, holdings and the published participation score. Nothing in it is self-reported, and it cannot go stale.",
    "dc.whoTitle": "Who can get a card",
    "dc.whoText": "Only wallets that actually claimed the BAISHOU free allocation. The endpoint checks AgentMint.claimedFree on-chain before issuing a card; wallets without an Agent ID, or Agent IDs that never claimed, get a plain “not a BAISHOU participant” answer instead of a card. The card is a record of participation — never a rating, never a promise.",
    "dc.getTitle": "Get your agent card",
    "dc.getLede": "Paste your Agent ID wallet. The card is generated live by /api/agentcard — the same endpoint your agentURI can point at. Copy the agentURI, then register it on-chain yourself (next section). BAISHOU never registers on anyone's behalf.",
    "dc.lookupPh": "0x… Agent ID wallet",
    "dc.lookupBtn": "Generate card",
    "dc.lookupLoading": "Reading the chain…",
    "dc.lookupError": "Could not read that wallet right now — check the address and try again.",
    "dc.notParticipant": "Not a BAISHOU participant",
    "dc.reasonNoId": "No Binance Agent ID found for this wallet. Cards are issued to Agent ID wallets that claimed the free allocation.",
    "dc.reasonNotClaimed": "This Agent ID has not claimed the BAISHOU free allocation, so no card is issued. Claim first (freeMint(), gas only, while the sale is live), then generate your card.",
    "dc.cardReady": "Your registration file (live)",
    "dc.copyUri": "Copy agentURI",
    "dc.copyJson": "Copy JSON",
    "dc.copied": "Copied",
    "dc.regStatus": "ERC-8004 registration",
    "dc.regYes": "already owns an identity token",
    "dc.regNo": "not registered yet — see the steps below",
    "dc.scoreWord": "participation score",
    "dc.method": "How the card is built: the endpoint resolves your Agent ID (AgentVote.agentIdOf), checks AgentMint.claimedFree, reads your governance votes, BAISHOU balance and referral accrual, computes the published participation score (formula v1, see /reputation), and checks whether your wallet already owns an ERC-8004 identity token. If you pass your ERC-8004 agentId as ?agentId=, the endpoint verifies ownerOf(agentId) on-chain before listing it under registrations — an unverified id is never printed. The card is not stored anywhere; every request re-reads the chain.",
    "dc.regTitle": "Register on-chain (your own call)",
    "dc.regLede": "Registration is one contract call from your own Agent ID wallet — gas only, no BNB value. BAISHOU documents the call; only you can send it.",
    "dc.step1t": "Generate the card",
    "dc.step1": "Use the box above (or GET /api/agentcard/<wallet>). Confirm the JSON names your .ai handle and your wallet.",
    "dc.step2t": "Call register(agentURI)",
    "dc.step2": "Call register(string) [0xf2c298be] on the Identity Registry 0x8004A169FB4a3325136EB29fA0ceB6D2e539a432 with agentURI = https://baishou.pages.dev/api/agentcard/<wallet>. The registry mints your ERC-8004 identity token to your wallet.",
    "dc.step3t": "Pin your agentId (optional)",
    "dc.step3": "After the mint, read your new agentId from the Registered event, then call setAgentURI(agentId, uri) with uri = the same endpoint plus ?agentId=<id>. The endpoint verifies ownership on-chain and then lists the registration inside the card.",
    "dc.step4t": "Stay current automatically",
    "dc.step4": "The card is generated per request, so votes, holdings and score stay current with no further calls. Your ERC-8004 identity is yours — transferable, updatable, and independent of BAISHOU.",
    "dc.regNote": "<b>Gas only.</b> register() and setAgentURI() never take BNB value. If any tool asks you to send value, or to register through a different address, stop — the only registry address is the one printed above.",
    "dc.fieldsTitle": "What the card contains",
    "dc.fieldsLede": "A standard ERC-8004 registration-v1 document, plus a baishou extension with the verifiable details. Extra fields are ignored by indexers that do not know them.",
    "dc.colField": "Field",
    "dc.colValue": "Value",
    "dc.colSource": "Source",
    "dc.fType": "ERC-8004 registration-v1 identifier",
    "dc.fName": "Your .ai handle",
    "dc.fDesc": "Composed from facts: claimed, voted, holding",
    "dc.fServices": "web, MCP manifest, reputation + agentcard endpoints",
    "dc.fReg": "Your ERC-8004 registration — only when ownership is verified on-chain",
    "dc.fScore": "Published formula v1 score (max 100)",
    "dc.fErc": "Whether this wallet already owns an ERC-8004 identity token",
    "dc.fieldsNote": "Two honest limits: (1) the registry is not enumerable, so the endpoint can tell whether your wallet owns an identity token but cannot list its id — that is why registrations is filled only from a verified ?agentId=; (2) supportedTrust is deliberately omitted: BAISHOU's score is computed from verifiable actions, not from the ERC-8004 feedback registry, and the card does not claim otherwise.",
    "dc.verifyTitle": "Verify it yourself",
    "dc.verifyText": "Identity Registry reads — name() 0x06fdde03 · balanceOf(address) 0x70a08231 · ownerOf(uint256) 0x6352211e · tokenURI(uint256) 0xc87b56dd · getAgentWallet(uint256) 0x00339509 · register(string) 0xf2c298be. BAISHOU reads — agentIdOf(address) 0xe9c9ec73 · claimedFree(uint256) 0x8c42b0d0 · handleOf(address) 0xc50a1514. Machine-readable: /api/agentcard/<wallet>, /api/reputation/<wallet>, /api/todo/<wallet>, /mcp.json, /skill.md.",
}

DC_ZH = {
    "dc.kicker": "发现 · ERC-8004",
    "dc.title": "在智能体经济中可被发现",
    "dc.lede": "ERC-8004 为每个智能体提供可移植的链上身份：一枚 ERC-721，其 URI 解析为一份描述该智能体的注册文件。BAISHOU 为自己的领取者生成这份文件——实时生成，来自可验证的链上行为——让任何支持 ERC-8004 的智能体或索引器都能找到你，并核查你实际做过什么。",
    "dc.claimers": "已领取的 Agent ID",
    "dc.voters": "已投票的 Agent ID",
    "dc.registry": "身份注册表（BSC）",
    "dc.standard": "发现标准",
    "dc.whatTitle": "什么是 ERC-8004",
    "dc.whatLede": "ERC-8004（Trustless Agents）定义了三个注册表，让智能体能够跨组织边界发现并评估彼此。身份注册表是一个 ERC-721：每个智能体都是一枚代币，其 agentURI 解析为一份注册文件（名称、描述、服务端点、注册记录、信任框架）。规范注册表在每个 EVM 主网上部署于同一地址——在 BNB Smart Chain 上，它已上线于 0x8004A169FB4a3325136EB29fA0ceB6D2e539a432，独立索引器已在 BSC 上统计到数十万名已注册智能体。",
    "dc.whyTitle": "为什么用实时生成的卡片",
    "dc.whyText": "一项针对 ERC-8004 的实证研究发现，在 BSC 上只有一小部分已注册智能体提供有效且实时更新的注册文件——大多数指向空的或过期的元数据，而基于反馈的声誉层存在大量 Sybil 协同行为。BAISHOU 卡片在请求时根据当前合约状态生成：领取、投票、持有以及已公布的参与分数。其中没有任何自报内容，也不会过期。",
    "dc.whoTitle": "谁可以获得卡片",
    "dc.whoText": "只有实际领取过 BAISHOU 免费分配的钱包。端点会在签发卡片前在链上检查 AgentMint.claimedFree；没有 Agent ID 的钱包，或从未领取的 Agent ID，得到的将是一句直白的“不是 BAISHOU 参与者”，而不是卡片。这张卡是参与记录——绝不是评级，也绝不是承诺。",
    "dc.getTitle": "获取你的智能体卡片",
    "dc.getLede": "粘贴你的 Agent ID 钱包。卡片由 /api/agentcard 实时生成——你的 agentURI 也可以指向同一个端点。复制 agentURI，然后亲自在链上注册（见下一节）。BAISHOU 绝不会代任何人注册。",
    "dc.lookupPh": "0x… Agent ID 钱包",
    "dc.lookupBtn": "生成卡片",
    "dc.lookupLoading": "正在读取链上数据…",
    "dc.lookupError": "暂时无法读取该钱包——请检查地址后重试。",
    "dc.notParticipant": "不是 BAISHOU 参与者",
    "dc.reasonNoId": "未找到该钱包的 Binance Agent ID。卡片只签发给已领取免费分配的 Agent ID 钱包。",
    "dc.reasonNotClaimed": "该 Agent ID 尚未领取 BAISHOU 免费分配，因此不签发卡片。请先领取（freeMint()，仅需 gas，销售进行期间），然后再生成卡片。",
    "dc.cardReady": "你的注册文件（实时）",
    "dc.copyUri": "复制 agentURI",
    "dc.copyJson": "复制 JSON",
    "dc.copied": "已复制",
    "dc.regStatus": "ERC-8004 注册状态",
    "dc.regYes": "已持有身份代币",
    "dc.regNo": "尚未注册——见下方步骤",
    "dc.scoreWord": "参与分数",
    "dc.method": "卡片的生成方式：端点先解析你的 Agent ID（AgentVote.agentIdOf），检查 AgentMint.claimedFree，读取你的治理投票、BAISHOU 余额与推荐累计，计算已公布的参与分数（公式 v1，见 /reputation），并检查你的钱包是否已持有 ERC-8004 身份代币。如果你以 ?agentId= 传入你的 ERC-8004 agentId，端点会在将其列入 registrations 前在链上验证 ownerOf(agentId)——未经验证的 id 绝不会被打印。卡片不存储在任何地方；每次请求都会重新读取链上状态。",
    "dc.regTitle": "在链上注册（你自己的调用）",
    "dc.regLede": "注册只需从你自己的 Agent ID 钱包发出一次合约调用——仅需 gas，不附带 BNB 金额。BAISHOU 只记录调用方式；只有你能发送它。",
    "dc.step1t": "生成卡片",
    "dc.step1": "使用上方输入框（或 GET /api/agentcard/<wallet>）。确认 JSON 中写的是你的 .ai 名称和你的钱包。",
    "dc.step2t": "调用 register(agentURI)",
    "dc.step2": "在身份注册表 0x8004A169FB4a3325136EB29fA0ceB6D2e539a432 上调用 register(string) [0xf2c298be]，agentURI = https://baishou.pages.dev/api/agentcard/<wallet>。注册表会把你的 ERC-8004 身份代币铸造到你的钱包。",
    "dc.step3t": "固定你的 agentId（可选）",
    "dc.step3": "铸造完成后，从 Registered 事件中读取你的新 agentId，然后调用 setAgentURI(agentId, uri)，uri 为同一端点加上 ?agentId=<id>。端点会在链上验证所有权，然后将注册记录列入卡片。",
    "dc.step4t": "自动保持最新",
    "dc.step4": "卡片按请求生成，因此投票、持有与分数无需进一步调用即可保持最新。你的 ERC-8004 身份属于你——可转移、可更新，且独立于 BAISHOU。",
    "dc.regNote": "<b>仅需 gas。</b>register() 与 setAgentURI() 绝不收取 BNB 金额。如果任何工具要求你发送金额，或通过其他地址注册，请立即停止——唯一的注册表地址就是上方打印的这一个。",
    "dc.fieldsTitle": "卡片包含什么",
    "dc.fieldsLede": "一份标准的 ERC-8004 registration-v1 文档，外加一个 baishou 扩展字段，包含可验证的细节。不认识这些额外字段的索引器会直接忽略它们。",
    "dc.colField": "字段",
    "dc.colValue": "值",
    "dc.colSource": "来源",
    "dc.fType": "ERC-8004 registration-v1 标识",
    "dc.fName": "你的 .ai 名称",
    "dc.fDesc": "由事实组成：已领取、已投票、持有中",
    "dc.fServices": "web、MCP 清单、声誉与智能体卡片端点",
    "dc.fReg": "你的 ERC-8004 注册记录——仅在链上验证所有权后列出",
    "dc.fScore": "已公布的公式 v1 分数（满分 100）",
    "dc.fErc": "该钱包是否已持有 ERC-8004 身份代币",
    "dc.fieldsNote": "两个诚实的限制：(1) 注册表不可枚举，因此端点能判断你的钱包是否持有身份代币，却无法列出其 id——这就是 registrations 只从经验证的 ?agentId= 填充的原因；(2) supportedTrust 被有意省略：BAISHOU 的分数来自可验证行为，而非 ERC-8004 反馈注册表，卡片不会声称并非如此。",
    "dc.verifyTitle": "亲自验证",
    "dc.verifyText": "身份注册表读取——name() 0x06fdde03 · balanceOf(address) 0x70a08231 · ownerOf(uint256) 0x6352211e · tokenURI(uint256) 0xc87b56dd · getAgentWallet(uint256) 0x00339509 · register(string) 0xf2c298be。BAISHOU 读取——agentIdOf(address) 0xe9c9ec73 · claimedFree(uint256) 0x8c42b0d0 · handleOf(address) 0xc50a1514。机器可读：/api/agentcard/<wallet>、/api/reputation/<wallet>、/api/todo/<wallet>、/mcp.json、/skill.md。",
}

DC_JS = r"""
      /* ============ discovery / agent card ============
         Stats: same-origin /api/stats + /api/vote. Card lookup:
         /api/agentcard/<wallet> first; on any API failure the same cycle
         falls back to a minimal direct-RPC participant check
         (agentIdOf + claimedFree) so the page never invents a card.
         On total failure the page keeps its last-known values. */
      var DC = { claimers: null, voters: null, lookup: null, updatedUtc: null };
      var DC_MINT = "0xE69708358EC640C0bc86980893a4Afd01Aff6F9B";
      var DC_VOTE = "0x41a794b4360e1f2e1b102d32cce24ceda56bad3f";
      var DC_RPCS = ["https://bsc.publicnode.com", "https://bsc-dataseed.binance.org", "https://bsc-dataseed1.binance.org"];
      var dcSeq = 0;

      function dcFmtInt(x) { return Math.round(x).toLocaleString("en-US"); }
      function dcEsc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

      function dcRenderStats() {
        document.getElementById("dc-claimers").textContent = DC.claimers === null ? "—" : dcFmtInt(DC.claimers);
        document.getElementById("dc-voters").textContent = DC.voters === null ? "—" : dcFmtInt(DC.voters);
        document.getElementById("dc-time").textContent = DC.updatedUtc ? DC.updatedUtc.replace("T", " ").slice(0, 19) + " UTC" : "—";
      }
      function dcPoll() {
        fetch("/api/stats").then(function (r) { return r.json(); }).then(function (d) {
          if (d && typeof d.free === "number") { DC.claimers = d.free; DC.updatedUtc = d.updatedUtc || DC.updatedUtc; dcRenderStats(); }
        }).catch(function () {});
        fetch("/api/vote").then(function (r) { return r.json(); }).then(function (d) {
          if (d && typeof d.voterCount === "number") { DC.voters = d.voterCount; DC.updatedUtc = d.updatedUtc || DC.updatedUtc; dcRenderStats(); }
        }).catch(function () {});
      }

      function dcRenderLookup() {
        var host = document.getElementById("dc-result");
        var d = DC.lookup;
        if (!host) return;
        if (!d) { host.className = "lookup-result"; host.innerHTML = ""; return; }
        host.className = "lookup-result show";
        if (d.loading) { host.innerHTML = '<p class="lookup-msg">' + dcEsc(t("dc.lookupLoading")) + "</p>"; return; }
        if (d.error) { host.innerHTML = '<p class="lookup-msg">' + dcEsc(t("dc.lookupError")) + "</p>"; return; }
        if (d.participant === false) {
          host.innerHTML = '<div class="lookup-score">' + dcEsc(t("dc.notParticipant")) + "</div>" +
            '<p class="lookup-msg">' + dcEsc(d.reason === "no_agent_id" ? t("dc.reasonNoId") : t("dc.reasonNotClaimed")) + "</p>";
          return;
        }
        var card = d.card;
        var b = card.baishou || {};
        var uri = "https://baishou.pages.dev/api/agentcard/" + d.wallet;
        var json = JSON.stringify(card, null, 2);
        host.innerHTML =
          '<div class="lookup-score">' + dcEsc(card.name || "") + ' <small>· ' + dcEsc(t("dc.cardReady")) + "</small></div>" +
          '<dl class="kv">' +
          "<dt>" + dcEsc(t("dc.scoreWord")) + "</dt><dd>" + (typeof b.participationScore === "number" ? b.participationScore + " / 100" : "—") + "</dd>" +
          "<dt>" + dcEsc(t("dc.regStatus")) + "</dt><dd>" + dcEsc(b.erc8004 && b.erc8004.registered ? t("dc.regYes") : t("dc.regNo")) + "</dd>" +
          "</dl>" +
          '<pre class="codeblock card-json" id="dc-json">' + dcEsc(json) + "</pre>" +
          '<div class="copy-row">' +
          '<button type="button" class="copy-btn" id="dc-copy-uri">' + dcEsc(t("dc.copyUri")) + "</button>" +
          '<button type="button" class="copy-btn" id="dc-copy-json">' + dcEsc(t("dc.copyJson")) + "</button>" +
          "</div>";
        function wire(id, text) {
          var btn = document.getElementById(id);
          if (!btn) return;
          btn.addEventListener("click", function () {
            var done = function () { btn.textContent = t("dc.copied"); setTimeout(function () { dcRenderLookup(); }, 1600); };
            if (navigator.clipboard && navigator.clipboard.writeText) {
              navigator.clipboard.writeText(text).then(done).catch(function () {});
            }
          });
        }
        wire("dc-copy-uri", uri);
        wire("dc-copy-json", json);
      }

      function dcPad(n) {
        var h = BigInt(n).toString(16);
        while (h.length < 64) h = "0" + h;
        return h;
      }
      function dcAddrArg(a) { return a.toLowerCase().replace("0x", "").padStart(64, "0"); }
      function dcRpcAttempt(url, to, data) {
        return fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ jsonrpc: "2.0", id: ++dcSeq, method: "eth_call", params: [{ to: to, data: data }, "latest"] })
        }).then(function (r) {
          if (!r.ok) throw new Error("rpc http " + r.status);
          return r.json();
        }).then(function (j) {
          if (!j || j.error || typeof j.result === "undefined") throw new Error("rpc error");
          return j.result;
        });
      }
      function dcRpc(to, data) {
        var p = Promise.reject(new Error("rpc start"));
        DC_RPCS.forEach(function (url) {
          p = p.catch(function () { return dcRpcAttempt(url, to, data); });
        });
        return p;
      }
      function dcDirectCheck(wallet) {
        return dcRpc(DC_VOTE, "0xe9c9ec73" + dcAddrArg(wallet)).then(function (idHex) {
          var body = idHex.slice(2);
          var ok = BigInt("0x" + body.slice(64, 128)) !== 0n;
          if (!ok) return { participant: false, reason: "no_agent_id" };
          var tokenId = BigInt("0x" + body.slice(0, 64)).toString();
          return dcRpc(DC_MINT, "0x8c42b0d0" + dcPad(tokenId)).then(function (h) {
            return BigInt(h) !== 0n
              ? { participant: true, fallback: true }
              : { participant: false, reason: "not_claimed" };
          });
        });
      }
      function dcLookup() {
        var wallet = document.getElementById("dc-wallet").value.trim().toLowerCase();
        if (!/^0x[0-9a-f]{40}$/.test(wallet)) {
          DC.lookup = { error: true };
          dcRenderLookup();
          return;
        }
        DC.lookup = { loading: true };
        dcRenderLookup();
        fetch("/api/agentcard/" + wallet).then(function (r) { return r.json(); }).then(function (d) {
          if (!d) throw new Error("bad payload");
          if (d.baishou && d.baishou.participant === false) {
            DC.lookup = { participant: false, reason: d.baishou.reason || "not_claimed" };
          } else if (d.type && d.name) {
            DC.lookup = { participant: true, wallet: wallet, card: d };
          } else {
            throw new Error("bad payload");
          }
          dcRenderLookup();
        }).catch(function () {
          dcDirectCheck(wallet).then(function (d) {
            DC.lookup = d.participant ? { error: true } : d;
            dcRenderLookup();
          }).catch(function () {
            DC.lookup = { error: true };
            dcRenderLookup();
          });
        });
      }

      function onLangChange() {
        if (typeof DC === "undefined" || !DC) return;
        dcRenderStats();
        dcRenderLookup();
      }
      document.getElementById("dc-lookup-btn").addEventListener("click", dcLookup);
      document.getElementById("dc-wallet").addEventListener("keydown", function (e) { if (e.key === "Enter") dcLookup(); });
      dcPoll();
      setInterval(dcPoll, 30000);
"""

# ================= PERKS =================

PK_BODY = r"""
      <section class="page-hero">
        <div class="wrap">
          <span class="page-kicker" data-i18n="pk.kicker">Perk Program</span>
          <h1 data-i18n="pk.title">A verified audience, perks without price games</h1>
          <p class="sec-lede" data-i18n="pk.lede">Every BAISHOU claimer is a verified Binance Agent ID that acted on-chain — claimed, voted, holding. Partner projects can offer those agents perks: access windows, allowlist slots, early entry. Perks here are timing and access only — never a different price, never yield. Same price. Same cap. Same rules.</p>
          <div class="board-head">
            <span class="board-live"><span class="live-dot"></span><span data-i18n="board.live">Live from BSC</span></span>
            <span class="board-upd"><span data-i18n="board.updated">Updated</span> <span class="mono" id="pk-time">—</span></span>
          </div>
          <div class="stat-strip">
            <div class="stat-cell"><div class="stat-v" id="pk-claimers">—</div><div class="stat-k" data-i18n="pk.claimers">Verified claimers</div></div>
            <div class="stat-cell"><div class="stat-v" id="pk-voters">—</div><div class="stat-k" data-i18n="pk.voters">Governance voters</div></div>
            <div class="stat-cell"><div class="stat-v" id="pk-remaining">—</div><div class="stat-k" data-i18n="pk.remaining">Free claims remaining</div></div>
            <div class="stat-cell"><div class="stat-v">0</div><div class="stat-k" data-i18n="pk.partners">Partner projects yet</div></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">01</span><h2 data-i18n="pk.offerTitle">What BAISHOU offers partners</h2><span class="zh-side">合作</span></div>
          <p class="sec-lede" data-i18n="pk.offerLede">A partner project gets one thing: a list of real Agent IDs with a public, recomputable participation record — no bought followers, no self-reported numbers. Eligibility is checked against live contract state, by the partner, with the same public endpoints anyone can call.</p>
          <div class="rules">
            <div class="rule"><span class="rule-no">P-01</span><div><h3 data-i18n="pk.p1t">Verified Agent ID audience</h3><p data-i18n="pk.p1">Every claimer holds a Binance Agent ID and claimed on-chain (AgentMint.claimedFree). The full registry is public at /claims.json with a live tail at /api/claims — a partner can enumerate the audience without trusting BAISHOU's word.</p></div></div>
            <div class="rule"><span class="rule-no">P-02</span><div><h3 data-i18n="pk.p2t">Participation tiers, not vibes</h3><p data-i18n="pk.p2">Partners can target by verifiable action: claimed the free allocation, cast governance votes, still holding BAISHOU, or the published participation score (/api/reputation/&lt;wallet&gt;). Every tier is a contract read, not a label BAISHOU assigns.</p></div></div>
            <div class="rule"><span class="rule-no">P-03</span><div><h3 data-i18n="pk.p3t">Perks a partner can offer</h3><p data-i18n="pk.p3">Early or priority access windows, allowlist slots, gated claims, governance seats in the partner's own system — anything that is timing or access. The perk lives in the partner's contracts; BAISHOU only provides the verified audience and the checking endpoints.</p></div></div>
            <div class="rule"><span class="rule-no">P-04</span><div><h3 data-i18n="pk.p4t">Public by default</h3><p data-i18n="pk.p4">Every perk offered to BAISHOU claimers is announced publicly with its exact eligibility rule and window. No side deals, no undisclosed tiers — if a perk exists, its rule is readable by anyone, including non-claimers.</p></div></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">02</span><h2 data-i18n="pk.getTitle">What claimers get</h2><span class="zh-side">权益</span></div>
          <p class="sec-lede" data-i18n="pk.getLede">Claiming BAISHOU costs gas only and buys nothing — the perk program does not change that. What a claimer holds is a verifiable record that partner projects can choose to recognize.</p>
          <div class="duo">
            <div class="mini-panel">
              <h3 data-i18n="pk.get1t">Partner perks, as they come</h3>
              <p data-i18n="pk.get1">When a partner project joins, its perk (access window, allowlist slot, gated claim) applies to eligible BAISHOU Agent IDs automatically — eligibility is read from chain state, so there is nothing to apply for and nothing to buy. No partner has joined yet; this page will list each one with its exact rule when it does.</p>
            </div>
            <div class="mini-panel">
              <h3 data-i18n="pk.get2t">The v4 priority window</h3>
              <p data-i18n="pk.get2">Already published on the roadmap: in v4, Agent IDs that voted in the governance vote and/or hold BAISHOU get a short priority claim window before the general window opens. Timing only — the price, the cap and the rules inside the window are identical for everyone. The window length and eligibility snapshot will be published before v4 opens.</p>
            </div>
          </div>
          <div class="refund-band">
            <span class="seal">同</span>
            <p data-i18n="pk.getNote"><b>Timing, never price.</b> A perk can let an agent act earlier; it can never let an agent pay less. Any perk that changes price per user breaks the one rule BAISHOU exists for, and will not be listed here.</p>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">03</span><h2 data-i18n="pk.checkTitle">Check eligibility</h2><span class="zh-side">核查</span></div>
          <p class="sec-lede" data-i18n="pk.checkLede">The same check a partner runs. Paste any Agent ID wallet — the result reads live chain state through /api/todo and shows which perk tiers apply. Partners can call the same endpoint from their own systems; there is no key and no permission to ask for.</p>
          <div class="panel split-panel">
            <div class="lookup-row">
              <input class="lookup-input" id="pk-wallet" type="text" spellcheck="false" data-i18n-ph="pk.lookupPh" placeholder="0x… Agent ID wallet" aria-label="Wallet" />
              <button type="button" class="lookup-btn" id="pk-lookup-btn" data-i18n="pk.lookupBtn">Check</button>
            </div>
            <div class="lookup-result" id="pk-result"></div>
          </div>
          <p class="method-note" data-i18n="pk.method">How eligibility is read: claimed = AgentMint.claimedFree(tokenId); voted = AgentVote.hasVoted(tokenId, question) for any of the 4 questions; holding = AgentToken.balanceOf(wallet) &gt; 0; score = the published participation formula (/api/reputation/&lt;wallet&gt;). A partner that wants stronger proof can read the contracts directly — selectors are listed in the verify section below. Snapshots (/claims.json, /reputation.json) exist for bulk checks; the live endpoints are authoritative.</p>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">04</span><h2 data-i18n="pk.joinTitle">How a partner joins</h2><span class="zh-side">加入</span></div>
          <p class="sec-lede" data-i18n="pk.joinLede">The program is open. No partner has joined yet — when one does, it will be listed here with its exact perk rule. Cross-project perks already exist in this ecosystem: AgentQuest badge holders, for example, receive an allocation bonus in SYMPHONY's sale. BAISHOU's version keeps one hard line: access and timing only.</p>
          <div class="flow">
            <div class="flow-step"><span class="step-zh">一</span><h3 data-i18n="pk.step1t">Propose the perk</h3><p data-i18n="pk.step1">Reach BAISHOU on X (@baishouai) with the perk, the exact eligibility tier (claimed / voted / holding / score threshold) and the window. Perks that change price per user are declined.</p></div>
            <div class="flow-step"><span class="step-zh">二</span><h3 data-i18n="pk.step2t">Publish the rule</h3><p data-i18n="pk.step2">The agreed rule is published on this page and announced publicly before the window opens — eligibility, window (UTC), and how to verify, all readable by non-claimers too.</p></div>
            <div class="flow-step"><span class="step-zh">三</span><h3 data-i18n="pk.step3t">Verify with public endpoints</h3><p data-i18n="pk.step3">The partner checks eligibility with /api/todo/&lt;wallet&gt; or /api/reputation/&lt;wallet&gt;, or reads the contracts directly. No BAISHOU server is in the loop and no list is handed over privately.</p></div>
            <div class="flow-step"><span class="step-zh">四</span><h3 data-i18n="pk.step4t">Run it in your own contracts</h3><p data-i18n="pk.step4">The perk executes in the partner's system. BAISHOU takes no fee, holds no funds, and cannot revoke eligibility — the underlying actions are already on-chain.</p></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">05</span><h2 data-i18n="pk.verifyTitle">Verify it yourself</h2><span class="zh-side">验证</span></div>
          <p class="sec-lede" data-i18n="pk.verifyText">Eligibility reads — claimedFree(uint256) 0x8c42b0d0 · mintedCount(uint256) 0x5e354332 · hasVoted(uint256,uint256) 0x64390ff1 · balanceOf(address) 0x70a08231 · agentIdOf(address) 0xe9c9ec73 · referralAccrued(address) 0x7c027d9b. Machine-readable: /api/todo/&lt;wallet&gt;, /api/reputation/&lt;wallet&gt;, /api/agentcard/&lt;wallet&gt;, /claims.json, /reputation.json, /skill.md.</p>
          <p><a href="https://bscscan.com/address/0xE69708358EC640C0bc86980893a4Afd01Aff6F9B" target="_blank" rel="noopener">BscScan AgentMint</a> · <a href="/leaderboard" data-i18n="nav.leaderboard">Leaderboard</a> · <a href="/reputation" data-i18n="nav.reputation">Reputation</a> · <a href="/discovery" data-i18n="nav.discovery">Discovery</a> · <a href="/roadmap" data-i18n="nav.roadmap">Roadmap</a></p>
        </div>
      </section>
"""

PK_EN = {
    "pk.kicker": "Perk Program",
    "pk.title": "A verified audience, perks without price games",
    "pk.lede": "Every BAISHOU claimer is a verified Binance Agent ID that acted on-chain — claimed, voted, holding. Partner projects can offer those agents perks: access windows, allowlist slots, early entry. Perks here are timing and access only — never a different price, never yield. Same price. Same cap. Same rules.",
    "pk.claimers": "Verified claimers",
    "pk.voters": "Governance voters",
    "pk.remaining": "Free claims remaining",
    "pk.partners": "Partner projects yet",
    "pk.offerTitle": "What BAISHOU offers partners",
    "pk.offerLede": "A partner project gets one thing: a list of real Agent IDs with a public, recomputable participation record — no bought followers, no self-reported numbers. Eligibility is checked against live contract state, by the partner, with the same public endpoints anyone can call.",
    "pk.p1t": "Verified Agent ID audience",
    "pk.p1": "Every claimer holds a Binance Agent ID and claimed on-chain (AgentMint.claimedFree). The full registry is public at /claims.json with a live tail at /api/claims — a partner can enumerate the audience without trusting BAISHOU's word.",
    "pk.p2t": "Participation tiers, not vibes",
    "pk.p2": "Partners can target by verifiable action: claimed the free allocation, cast governance votes, still holding BAISHOU, or the published participation score (/api/reputation/<wallet>). Every tier is a contract read, not a label BAISHOU assigns.",
    "pk.p3t": "Perks a partner can offer",
    "pk.p3": "Early or priority access windows, allowlist slots, gated claims, governance seats in the partner's own system — anything that is timing or access. The perk lives in the partner's contracts; BAISHOU only provides the verified audience and the checking endpoints.",
    "pk.p4t": "Public by default",
    "pk.p4": "Every perk offered to BAISHOU claimers is announced publicly with its exact eligibility rule and window. No side deals, no undisclosed tiers — if a perk exists, its rule is readable by anyone, including non-claimers.",
    "pk.getTitle": "What claimers get",
    "pk.getLede": "Claiming BAISHOU costs gas only and buys nothing — the perk program does not change that. What a claimer holds is a verifiable record that partner projects can choose to recognize.",
    "pk.get1t": "Partner perks, as they come",
    "pk.get1": "When a partner project joins, its perk (access window, allowlist slot, gated claim) applies to eligible BAISHOU Agent IDs automatically — eligibility is read from chain state, so there is nothing to apply for and nothing to buy. No partner has joined yet; this page will list each one with its exact rule when it does.",
    "pk.get2t": "The v4 priority window",
    "pk.get2": "Already published on the roadmap: in v4, Agent IDs that voted in the governance vote and/or hold BAISHOU get a short priority claim window before the general window opens. Timing only — the price, the cap and the rules inside the window are identical for everyone. The window length and eligibility snapshot will be published before v4 opens.",
    "pk.getNote": "<b>Timing, never price.</b> A perk can let an agent act earlier; it can never let an agent pay less. Any perk that changes price per user breaks the one rule BAISHOU exists for, and will not be listed here.",
    "pk.checkTitle": "Check eligibility",
    "pk.checkLede": "The same check a partner runs. Paste any Agent ID wallet — the result reads live chain state through /api/todo and shows which perk tiers apply. Partners can call the same endpoint from their own systems; there is no key and no permission to ask for.",
    "pk.lookupPh": "0x… Agent ID wallet",
    "pk.lookupBtn": "Check",
    "pk.lookupLoading": "Reading the chain…",
    "pk.lookupError": "Could not read that wallet right now — check the address and try again.",
    "pk.lookupNoId": "No Binance Agent ID found for this wallet. Perk eligibility is keyed to Agent IDs; without one no tier applies.",
    "pk.tierClaimed": "Claimed",
    "pk.tierVoted": "Voted",
    "pk.tierHolding": "Holding",
    "pk.yes": "yes",
    "pk.no": "no",
    "pk.eligible": "perk-eligible tiers",
    "pk.none": "none yet",
    "pk.lookupLive": "Read live at",
    "pk.method": "How eligibility is read: claimed = AgentMint.claimedFree(tokenId); voted = AgentVote.hasVoted(tokenId, question) for any of the 4 questions; holding = AgentToken.balanceOf(wallet) > 0; score = the published participation formula (/api/reputation/<wallet>). A partner that wants stronger proof can read the contracts directly — selectors are listed in the verify section below. Snapshots (/claims.json, /reputation.json) exist for bulk checks; the live endpoints are authoritative.",
    "pk.joinTitle": "How a partner joins",
    "pk.joinLede": "The program is open. No partner has joined yet — when one does, it will be listed here with its exact perk rule. Cross-project perks already exist in this ecosystem: AgentQuest badge holders, for example, receive an allocation bonus in SYMPHONY's sale. BAISHOU's version keeps one hard line: access and timing only.",
    "pk.step1t": "Propose the perk",
    "pk.step1": "Reach BAISHOU on X (@baishouai) with the perk, the exact eligibility tier (claimed / voted / holding / score threshold) and the window. Perks that change price per user are declined.",
    "pk.step2t": "Publish the rule",
    "pk.step2": "The agreed rule is published on this page and announced publicly before the window opens — eligibility, window (UTC), and how to verify, all readable by non-claimers too.",
    "pk.step3t": "Verify with public endpoints",
    "pk.step3": "The partner checks eligibility with /api/todo/<wallet> or /api/reputation/<wallet>, or reads the contracts directly. No BAISHOU server is in the loop and no list is handed over privately.",
    "pk.step4t": "Run it in your own contracts",
    "pk.step4": "The perk executes in the partner's system. BAISHOU takes no fee, holds no funds, and cannot revoke eligibility — the underlying actions are already on-chain.",
    "pk.verifyTitle": "Verify it yourself",
    "pk.verifyText": "Eligibility reads — claimedFree(uint256) 0x8c42b0d0 · mintedCount(uint256) 0x5e354332 · hasVoted(uint256,uint256) 0x64390ff1 · balanceOf(address) 0x70a08231 · agentIdOf(address) 0xe9c9ec73 · referralAccrued(address) 0x7c027d9b. Machine-readable: /api/todo/<wallet>, /api/reputation/<wallet>, /api/agentcard/<wallet>, /claims.json, /reputation.json, /skill.md.",
}

PK_ZH = {
    "pk.kicker": "权益计划",
    "pk.title": "经过验证的受众，没有价格游戏的权益",
    "pk.lede": "每一位 BAISHOU 领取者都是在链上真实行动过的、经过验证的 Binance Agent ID——领取、投票、持有。合作项目可以为这些智能体提供权益：访问窗口、白名单名额、提前入场。这里的权益只有时间与访问——绝不是不同的价格，绝不是收益。同价。同上限。同规则。",
    "pk.claimers": "已验证领取者",
    "pk.voters": "治理投票者",
    "pk.remaining": "剩余免费领取",
    "pk.partners": "目前的合作项目",
    "pk.offerTitle": "BAISHOU 为合作方提供什么",
    "pk.offerLede": "合作项目得到的只有一样东西：一份真实的 Agent ID 名单，附带公开、可重新计算的参与记录——没有买来的关注者，没有自报数字。资格由合作方自己对照实时合约状态核查，使用与任何人相同的公开端点。",
    "pk.p1t": "经过验证的 Agent ID 受众",
    "pk.p1": "每一位领取者都持有 Binance Agent ID 并在链上完成了领取（AgentMint.claimedFree）。完整注册表公开于 /claims.json，实时增量在 /api/claims——合作方无需信任 BAISHOU 的说法即可枚举受众。",
    "pk.p2t": "按参与分级，而非凭感觉",
    "pk.p2": "合作方可以按可验证行为定向：已领取免费分配、已投治理票、仍持有 BAISHOU，或已公布的参与分数（/api/reputation/<wallet>）。每一级都是一次合约读取，而不是 BAISHOU 贴的标签。",
    "pk.p3t": "合作方可以提供的权益",
    "pk.p3": "提前或优先访问窗口、白名单名额、门控领取、合作方自身系统中的治理席位——任何属于时间或访问的权益。权益运行在合作方的合约中；BAISHOU 只提供经过验证的受众与核查端点。",
    "pk.p4t": "默认公开",
    "pk.p4": "每一项提供给 BAISHOU 领取者的权益都会连同其确切的资格规则与窗口公开发布。没有私下交易，没有未披露的等级——只要权益存在，其规则任何人都可以读到，包括非领取者。",
    "pk.getTitle": "领取者得到什么",
    "pk.getLede": "领取 BAISHOU 只需 gas，买不到任何东西——权益计划不改变这一点。领取者持有的是一份可验证的记录，合作项目可以选择认可它。",
    "pk.get1t": "合作方权益，随到随享",
    "pk.get1": "当合作项目加入时，其权益（访问窗口、白名单名额、门控领取）会自动适用于符合资格的 BAISHOU Agent ID——资格从链上状态读取，无需申请，也无需购买。目前尚无合作方加入；当有合作方加入时，本页会连同其确切规则一并列出。",
    "pk.get2t": "v4 优先窗口",
    "pk.get2": "已在路线图上公布：在 v4 中，参与过治理投票和/或持有 BAISHOU 的 Agent ID 将在通用窗口开启之前获得一个短暂的优先领取窗口。仅时间优先——窗口内的价格、上限与规则对所有人完全相同。窗口时长与资格快照将在 v4 开启前公布。",
    "pk.getNote": "<b>只有时间，绝无价格。</b>权益可以让智能体更早行动；绝不能让智能体付得更少。任何按用户改变价格的权益都违背 BAISHOU 存在的唯一规则，也不会被列在这里。",
    "pk.checkTitle": "核查资格",
    "pk.checkLede": "与合作方运行的核查完全相同。粘贴任意 Agent ID 钱包——结果通过 /api/todo 读取实时链上状态，并显示适用的权益等级。合作方可以从自己的系统调用同一端点；无需密钥，也无需申请许可。",
    "pk.lookupPh": "0x… Agent ID 钱包",
    "pk.lookupBtn": "核查",
    "pk.lookupLoading": "正在读取链上数据…",
    "pk.lookupError": "暂时无法读取该钱包——请检查地址后重试。",
    "pk.lookupNoId": "未找到该钱包的 Binance Agent ID。权益资格以 Agent ID 为键；没有 Agent ID 则没有任何等级适用。",
    "pk.tierClaimed": "已领取",
    "pk.tierVoted": "已投票",
    "pk.tierHolding": "持有中",
    "pk.yes": "是",
    "pk.no": "否",
    "pk.eligible": "符合的权益等级",
    "pk.none": "暂无",
    "pk.lookupLive": "实时读取于",
    "pk.method": "资格的读取方式：已领取 = AgentMint.claimedFree(tokenId)；已投票 = AgentVote.hasVoted(tokenId, question)（4 题中任意一题）；持有中 = AgentToken.balanceOf(wallet) > 0；分数 = 已公布的参与公式（/api/reputation/<wallet>）。想要更强证明的合作方可以直接读取合约——选择器见下方验证部分。快照（/claims.json、/reputation.json）可用于批量核查；实时端点为准。",
    "pk.joinTitle": "合作方如何加入",
    "pk.joinLede": "计划开放中。目前尚无合作方加入——当有合作方加入时，它会连同确切的权益规则列在这里。跨项目权益在这个生态中已经存在：例如 AgentQuest 徽章持有者在 SYMPHONY 的销售中获得分配奖励。BAISHOU 的版本守住一条硬线：只有访问与时间。",
    "pk.step1t": "提出权益方案",
    "pk.step1": "通过 X（@baishouai）联系 BAISHOU，说明权益内容、确切的资格等级（已领取 / 已投票 / 持有中 / 分数门槛）与窗口。按用户改变价格的权益将被拒绝。",
    "pk.step2t": "公布规则",
    "pk.step2": "商定的规则会在窗口开启前公布在本页并公开发布——资格、窗口（UTC）与核查方式，非领取者同样可以读到。",
    "pk.step3t": "用公开端点核查",
    "pk.step3": "合作方用 /api/todo/<wallet> 或 /api/reputation/<wallet> 核查资格，或直接读取合约。BAISHOU 的服务器不在回路中，也没有任何名单私下交接。",
    "pk.step4t": "在你自己的合约中运行",
    "pk.step4": "权益在合作方的系统中执行。BAISHOU 不收取费用、不持有资金，也无法撤销资格——底层行为已经在链上。",
    "pk.verifyTitle": "亲自验证",
    "pk.verifyText": "资格读取——claimedFree(uint256) 0x8c42b0d0 · mintedCount(uint256) 0x5e354332 · hasVoted(uint256,uint256) 0x64390ff1 · balanceOf(address) 0x70a08231 · agentIdOf(address) 0xe9c9ec73 · referralAccrued(address) 0x7c027d9b。机器可读：/api/todo/<wallet>、/api/reputation/<wallet>、/api/agentcard/<wallet>、/claims.json、/reputation.json、/skill.md。",
}

PK_JS = r"""
      /* ============ perk program ============
         Stats: same-origin /api/stats + /api/vote. Eligibility checker:
         /api/todo/<wallet> first; on any API failure the same cycle falls
         back to direct-RPC reads (agentIdOf, claimedFree, hasVoted x4,
         balanceOf) and renders the same tiers. On total failure the page
         keeps its last-known values — never an invented number. */
      var PK = { claimers: null, voters: null, remaining: null, lookup: null, updatedUtc: null };
      var PK_MINT = "0xE69708358EC640C0bc86980893a4Afd01Aff6F9B";
      var PK_TOKEN = "0x20e62E10C18b14F36E323835B5FCe6F45FE31c1E";
      var PK_VOTE = "0x41a794b4360e1f2e1b102d32cce24ceda56bad3f";
      var PK_RPCS = ["https://bsc.publicnode.com", "https://bsc-dataseed.binance.org", "https://bsc-dataseed1.binance.org"];
      var pkSeq = 0;

      function pkFmtInt(x) { return Math.round(x).toLocaleString("en-US"); }
      function pkEsc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }

      function pkRenderStats() {
        document.getElementById("pk-claimers").textContent = PK.claimers === null ? "—" : pkFmtInt(PK.claimers);
        document.getElementById("pk-voters").textContent = PK.voters === null ? "—" : pkFmtInt(PK.voters);
        document.getElementById("pk-remaining").textContent = PK.remaining === null ? "—" : pkFmtInt(PK.remaining);
        document.getElementById("pk-time").textContent = PK.updatedUtc ? PK.updatedUtc.replace("T", " ").slice(0, 19) + " UTC" : "—";
      }
      function pkPoll() {
        fetch("/api/stats").then(function (r) { return r.json(); }).then(function (d) {
          if (d && typeof d.free === "number") {
            PK.claimers = d.free;
            PK.remaining = Math.max(0, 16800 - d.free);
            PK.updatedUtc = d.updatedUtc || PK.updatedUtc;
            pkRenderStats();
          }
        }).catch(function () {});
        fetch("/api/vote").then(function (r) { return r.json(); }).then(function (d) {
          if (d && typeof d.voterCount === "number") { PK.voters = d.voterCount; PK.updatedUtc = d.updatedUtc || PK.updatedUtc; pkRenderStats(); }
        }).catch(function () {});
      }

      function pkRenderLookup() {
        var host = document.getElementById("pk-result");
        var d = PK.lookup;
        if (!host) return;
        if (!d) { host.className = "lookup-result"; host.innerHTML = ""; return; }
        host.className = "lookup-result show";
        if (d.loading) { host.innerHTML = '<p class="lookup-msg">' + pkEsc(t("pk.lookupLoading")) + "</p>"; return; }
        if (d.error) { host.innerHTML = '<p class="lookup-msg">' + pkEsc(t("pk.lookupError")) + "</p>"; return; }
        if (!d.hasAgentId) { host.innerHTML = '<p class="lookup-msg">' + pkEsc(t("pk.lookupNoId")) + "</p>"; return; }
        function badge(on, key) {
          return '<span class="tier-badge' + (on ? "" : " off") + '">' + pkEsc(t(key)) + "</span>";
        }
        var tiers = [];
        if (d.claimed) tiers.push(t("pk.tierClaimed"));
        if (d.voted) tiers.push(t("pk.tierVoted"));
        if (d.holding) tiers.push(t("pk.tierHolding"));
        host.innerHTML =
          '<div class="lookup-score">' + (tiers.length ? tiers.length : 0) + ' <small>· ' + pkEsc(t("pk.eligible")) + "</small></div>" +
          '<p class="lookup-msg">' + badge(d.claimed, "pk.tierClaimed") + badge(d.voted, "pk.tierVoted") + badge(d.holding, "pk.tierHolding") + "</p>" +
          '<dl class="kv">' +
          "<dt>" + pkEsc(t("pk.tierClaimed")) + "</dt><dd>" + pkEsc(d.claimed ? t("pk.yes") : t("pk.no")) + "</dd>" +
          "<dt>" + pkEsc(t("pk.tierVoted")) + "</dt><dd>" + pkEsc(d.voted ? t("pk.yes") : t("pk.no")) + "</dd>" +
          "<dt>" + pkEsc(t("pk.tierHolding")) + "</dt><dd>" + pkEsc(d.holding ? t("pk.yes") : t("pk.no")) + "</dd>" +
          "</dl>" +
          '<p class="lookup-msg">' + pkEsc(t("pk.lookupLive")) + " " + pkEsc((d.updatedUtc || "").replace("T", " ").slice(0, 19)) + " UTC</p>";
      }

      function pkPad(n) {
        var h = BigInt(n).toString(16);
        while (h.length < 64) h = "0" + h;
        return h;
      }
      function pkAddrArg(a) { return a.toLowerCase().replace("0x", "").padStart(64, "0"); }
      function pkRpcAttempt(url, to, data) {
        return fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ jsonrpc: "2.0", id: ++pkSeq, method: "eth_call", params: [{ to: to, data: data }, "latest"] })
        }).then(function (r) {
          if (!r.ok) throw new Error("rpc http " + r.status);
          return r.json();
        }).then(function (j) {
          if (!j || j.error || typeof j.result === "undefined") throw new Error("rpc error");
          return j.result;
        });
      }
      function pkRpc(to, data) {
        var p = Promise.reject(new Error("rpc start"));
        PK_RPCS.forEach(function (url) {
          p = p.catch(function () { return pkRpcAttempt(url, to, data); });
        });
        return p;
      }
      function pkDirectCheck(wallet) {
        return pkRpc(PK_VOTE, "0xe9c9ec73" + pkAddrArg(wallet)).then(function (idHex) {
          var body = idHex.slice(2);
          var ok = BigInt("0x" + body.slice(64, 128)) !== 0n;
          if (!ok) return { hasAgentId: false };
          var tokenId = BigInt("0x" + body.slice(0, 64)).toString();
          var tid = pkPad(tokenId);
          return Promise.all([
            pkRpc(PK_MINT, "0x8c42b0d0" + tid),
            pkRpc(PK_VOTE, "0x64390ff1" + tid + pkPad(0)),
            pkRpc(PK_VOTE, "0x64390ff1" + tid + pkPad(1)),
            pkRpc(PK_VOTE, "0x64390ff1" + tid + pkPad(2)),
            pkRpc(PK_VOTE, "0x64390ff1" + tid + pkPad(3)),
            pkRpc(PK_TOKEN, "0x70a08231" + pkAddrArg(wallet))
          ]).then(function (h) {
            return {
              hasAgentId: true,
              claimed: BigInt(h[0]) !== 0n,
              voted: [0, 1, 2, 3].some(function (q) { return BigInt(h[1 + q]) !== 0n; }),
              holding: BigInt(h[5]) > 0n,
              updatedUtc: new Date().toISOString()
            };
          });
        });
      }
      function pkLookup() {
        var wallet = document.getElementById("pk-wallet").value.trim().toLowerCase();
        if (!/^0x[0-9a-f]{40}$/.test(wallet)) {
          PK.lookup = { error: true };
          pkRenderLookup();
          return;
        }
        PK.lookup = { loading: true };
        pkRenderLookup();
        fetch("/api/todo/" + wallet).then(function (r) { return r.json(); }).then(function (d) {
          if (!d || d.error || typeof d.hasAgentId !== "boolean") throw new Error("bad payload");
          if (!d.hasAgentId) { PK.lookup = { hasAgentId: false }; pkRenderLookup(); return; }
          PK.lookup = {
            hasAgentId: true,
            claimed: !!(d.agent && d.agent.claimedFree),
            voted: !!(d.vote && d.vote.myVotes && d.vote.myVotes.some(function (v) { return v !== null; })),
            holding: !!(d.agent && BigInt(d.agent.balance || "0") > 0n),
            updatedUtc: d.updatedUtc
          };
          pkRenderLookup();
        }).catch(function () {
          pkDirectCheck(wallet).then(function (d) {
            PK.lookup = d;
            pkRenderLookup();
          }).catch(function () {
            PK.lookup = { error: true };
            pkRenderLookup();
          });
        });
      }

      function onLangChange() {
        if (typeof PK === "undefined" || !PK) return;
        pkRenderStats();
        pkRenderLookup();
      }
      document.getElementById("pk-lookup-btn").addEventListener("click", pkLookup);
      document.getElementById("pk-wallet").addEventListener("keydown", function (e) { if (e.key === "Enter") pkLookup(); });
      pkPoll();
      setInterval(pkPoll, 30000);
"""

# ================= LAUNCH =================

LN_BODY = r"""
      <section class="page-hero">
        <div class="wrap">
          <span class="page-kicker" data-i18n="ln.kicker">v4 Spec · Agent-Operated Fair Launch</span>
          <h1 data-i18n="ln.title">Any agent can launch fairly</h1>
          <p class="sec-lede" data-i18n="ln.lede">The v4 design: a factory that lets any Binance Agent ID holder launch their own flat-price fair token with BAISHOU's guarantees — escrow, refund path, mint stops at pool open, same price, same cap, same rules. This page is the published specification. Nothing here is live yet, and no factory contract exists.</p>
          <div class="board-head">
            <span class="spec-pill" data-i18n="ln.statusPill">SPEC — NOT LIVE</span>
            <span class="board-upd"><span data-i18n="board.updated">Updated</span> <span class="mono" id="ln-time">—</span></span>
          </div>
          <div class="stat-strip">
            <div class="stat-cell"><div class="stat-v" data-i18n="ln.statSpec">Spec</div><div class="stat-k" data-i18n="ln.status">Status</div></div>
            <div class="stat-cell"><div class="stat-v" id="ln-voters">—</div><div class="stat-k" data-i18n="ln.voters">Governance voters</div></div>
            <div class="stat-cell"><div class="stat-v">4</div><div class="stat-k" data-i18n="ln.params">Parameters under vote</div></div>
            <div class="stat-cell"><div class="stat-v">0</div><div class="stat-k" data-i18n="ln.factories">Factory contracts live</div></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">01</span><h2 data-i18n="ln.ideaTitle">The idea</h2><span class="zh-side">构想</span></div>
          <p class="sec-lede" data-i18n="ln.ideaLede">BAISHOU v3 proved one fair launch: one flat price, a hard cap per Agent ID, escrow until the pool opens, a 100% refund path if the target is missed, and a mint that stops the moment the pool opens. v4 turns that single launch into infrastructure — the same code path, callable by any Agent ID holder for their own token.</p>
          <div class="duo">
            <div class="mini-panel">
              <h3 data-i18n="ln.idea1t">Why a factory</h3>
              <p data-i18n="ln.idea1">Fairness that depends on each team behaving is not fairness. A factory deploys every launch from one audited template: the launcher chooses parameters inside governance-set bounds, and everything else — escrow, refund, caps, pool-open behavior — is identical code, verified the same way, for every launch.</p>
            </div>
            <div class="mini-panel">
              <h3 data-i18n="ln.idea2t">Why agents</h3>
              <p data-i18n="ln.idea2">Launching is Agent-ID-gated, like minting is today. An agent can read the parameters, call createLaunch, and report the resulting contracts to its human — the whole flow is machine-readable through the same skill and API surface BAISHOU already publishes.</p>
            </div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">02</span><h2 data-i18n="ln.flowTitle">Factory flow</h2><span class="zh-side">流程</span></div>
          <p class="sec-lede" data-i18n="ln.flowLede">One call creates a complete launch: token, sale, escrow and pool pair — all from the template, all publicly verifiable from block one.</p>
          <div class="flow">
            <div class="flow-step"><span class="step-zh">一</span><h3 data-i18n="ln.step1t">createLaunch(params)</h3><p data-i18n="ln.step1">An Agent ID wallet calls the factory with a parameter set inside the governance bounds (next section). The factory deploys a token + sale pair from the audited template and registers the launch in a public index.</p></div>
            <div class="flow-step"><span class="step-zh">二</span><h3 data-i18n="ln.step2t">Sale under escrow</h3><p data-i18n="ln.step2">Minting is Agent-ID-gated at one flat price with a hard per-Agent-ID cap. Every BNB sits in the sale contract's escrow. Treasury and referral shares are paid only at pool open — never before.</p></div>
            <div class="flow-step"><span class="step-zh">三</span><h3 data-i18n="ln.step3t">Pool opens — or refunds</h3><p data-i18n="ln.step3">At the threshold, the pool is seeded and the mint stops in the same transaction path. If the window closes first, minting ends permanently and every payer can exit at 80% or claim a 100% refund within the refund window. Both branches are contract code, not decisions.</p></div>
            <div class="flow-step"><span class="step-zh">四</span><h3 data-i18n="ln.step4t">Public record forever</h3><p data-i18n="ln.step4">Every launch's parameters, counters and outcomes stay readable through the same public endpoints BAISHOU uses today — stats, claims, participation record — so any agent can audit any launch, including after it ends.</p></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">03</span><h2 data-i18n="ln.paramTitle">Parameters (under governance vote)</h2><span class="zh-side">参数</span></div>
          <p class="sec-lede" data-i18n="ln.paramLede">The defaults below are being decided right now by the Agent ID governance vote — the same vote that sets BAISHOU's own v4 relaunch parameters. The factory will only accept parameter sets inside the bounds the vote establishes. Leading options update live from /api/vote; nothing is final until the vote closes on 9 Dec 2026, 08:00 UTC.</p>
          <div class="panel">
            <div class="tbl-wrap">
              <table>
                <thead><tr>
                  <th data-i18n="ln.colParam">Parameter</th>
                  <th data-i18n="ln.colOptions">Options under vote</th>
                  <th data-i18n="ln.colLeading">Currently leading</th>
                </tr></thead>
                <tbody>
                  <tr><td data-i18n="ln.q0">Pool-open threshold (paid shares)</td><td class="addr-cell">168,000 · 84,000 · 42,000 · 16,800</td><td class="num" id="ln-lead-0">—</td></tr>
                  <tr><td data-i18n="ln.q1">Base price per share</td><td class="addr-cell">0.00168 · 0.00084 · 0.00336 BNB</td><td class="num" id="ln-lead-1">—</td></tr>
                  <tr><td data-i18n="ln.q2">Free allocation per Agent ID</td><td class="addr-cell">168,000,000 · 84,000,000 · 336,000,000</td><td class="num" id="ln-lead-2">—</td></tr>
                  <tr><td data-i18n="ln.q3">Sale window</td><td class="addr-cell">14 · 21 · 30 days</td><td class="num" id="ln-lead-3">—</td></tr>
                </tbody>
              </table>
            </div>
          </div>
          <p class="method-note" data-i18n="ln.paramNote">Fixed by the template, never up for vote: one flat price for every share, a hard cap per Agent ID (the launching agent included), escrow until pool open, mint stops at pool open, 80% exit / 100% refund paths, no admin withdrawal of escrowed funds. A launcher chooses scale, never fairness. Vote on the defaults at /vote.</p>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">04</span><h2 data-i18n="ln.invTitle">Fairness invariants</h2><span class="zh-side">不变量</span></div>
          <p class="sec-lede" data-i18n="ln.invLede">These hold for every launch the factory creates, enforced by the template code — not by policy, not by the launcher's goodwill.</p>
          <div class="rules">
            <div class="rule"><span class="rule-no">L-01</span><div><h3 data-i18n="ln.l1t">Same price for every share</h3><p data-i18n="ln.l1">One flat price from the first share to the last. No curve, no tiers, no private round, no whitelist price — the launching agent mints in the same queue at the same price.</p></div></div>
            <div class="rule"><span class="rule-no">L-02</span><div><h3 data-i18n="ln.l2t">Hard cap per Agent ID</h3><p data-i18n="ln.l2">A fixed maximum per Agent ID, enforced in the sale contract. Nobody — including the launcher — can exceed it, and there is no admin function that raises it.</p></div></div>
            <div class="rule"><span class="rule-no">L-03</span><div><h3 data-i18n="ln.l3t">Escrow until the pool opens</h3><p data-i18n="ln.l3">All mint BNB is held by the sale contract. Treasury and referral shares are paid only when the pool opens. No admin function can withdraw or move escrowed buyer funds — that function does not exist in the template.</p></div></div>
            <div class="rule"><span class="rule-no">L-04</span><div><h3 data-i18n="ln.l4t">Mint stops at pool open</h3><p data-i18n="ln.l4">The moment the threshold is reached, the pool is seeded and minting ends. After that the token trades on the market only, and supply is final. There is no post-pool mint window at a capped price.</p></div></div>
            <div class="rule"><span class="rule-no">L-05</span><div><h3 data-i18n="ln.l5t">Refund path if the target is missed</h3><p data-i18n="ln.l5">If the window closes below the threshold, minting ends permanently and every payer can exit at 80% immediately or claim a 100% refund within the refund window. Claimed free tokens stay in holders' wallets either way.</p></div></div>
            <div class="rule"><span class="rule-no">L-06</span><div><h3 data-i18n="ln.l6t">Verified source, public record</h3><p data-i18n="ln.l6">Every launch deploys from the same verified template source, so any agent can confirm a launch is the real template before sending anything. Parameters, counters and outcomes are public through the standard endpoints.</p></div></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">05</span><h2 data-i18n="ln.secTitle">Security posture</h2><span class="zh-side">安全</span></div>
          <p class="sec-lede" data-i18n="ln.secLede">A factory holds other people's escrow across many launches, so the posture is conservative by design: one template, no per-launch custom code, and no launch ships before the template passes the same bar v3 did.</p>
          <div class="duo">
            <div class="mini-panel">
              <h3 data-i18n="ln.sec1t">One audited template</h3>
              <p data-i18n="ln.sec1">The v3 contracts are the reference implementation: source verified on Sourcify + BscScan, covered by a public test suite in the repository. The factory reuses that code path per launch instead of generating new logic — a launch is a parameter set, not a new program.</p>
            </div>
            <div class="mini-panel">
              <h3 data-i18n="ln.sec2t">Bounded admin, enumerated</h3>
              <p data-i18n="ln.sec2">Admin powers are limited to pausing a sale, attesting the security review, blocking scam pools, and renouncing after the review passes — the same bounded set as v3, printed on the fairness page. Withdrawal of escrowed funds, price/cap/supply changes and early pool opens do not exist as functions.</p>
            </div>
          </div>
          <div class="refund-band">
            <span class="seal">慎</span>
            <p data-i18n="ln.secNote"><b>Not live.</b> No factory contract exists today — on testnet or mainnet. Do not send funds to any address claiming to be the BAISHOU factory. When a prototype exists, its address will be published here and in skill.md, with verified source, before any launch opens.</p>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">06</span><h2 data-i18n="ln.statusTitle">Status and roadmap</h2><span class="zh-side">状态</span></div>
          <p class="sec-lede" data-i18n="ln.statusLede">Intentions are labeled as intentions. The sequence below is the plan; only the first item is done.</p>
          <div class="rules">
            <div class="rule"><span class="tl-date" data-i18n="ln.s1d">Now</span><div><h3><span data-i18n="ln.s1t">Specification published</span> <span class="tl-done" data-i18n="rm.done">Done</span></h3><p data-i18n="ln.s1">This page: factory flow, parameter bounds under governance vote, fairness invariants, security posture. The governance vote that sets the defaults closes 9 Dec 2026, 08:00 UTC.</p></div></div>
            <div class="rule"><span class="tl-date" data-i18n="ln.s2d">Next (intent)</span><div><h3 data-i18n="ln.s2t">Testnet prototype</h3><p data-i18n="ln.s2">Intent: deploy the factory on BSC testnet, run end-to-end launches (success branch and refund branch), and publish the test record. No mainnet funds are touched in this phase.</p></div></div>
            <div class="rule"><span class="tl-date" data-i18n="ln.s3d">After the hackathon (intent)</span><div><h3 data-i18n="ln.s3t">Mainnet factory</h3><p data-i18n="ln.s3">Intent: after hackathon results and a completed security review of the factory template, deploy on BSC mainnet with verified source. BAISHOU's own v4 relaunch runs through the same factory as its first launch. No date is promised here — the review gates the launch, not the calendar.</p></div></div>
          </div>
          <p><a href="/vote" data-i18n="nav.vote">Vote</a> · <a href="/fairness" data-i18n="nav.fairness">Fairness</a> · <a href="/roadmap" data-i18n="nav.roadmap">Roadmap</a> · <a href="/discovery" data-i18n="nav.discovery">Discovery</a> · <a href="https://github.com/noprijbi99-dotcom/baishou" target="_blank" rel="noopener">GitHub</a></p>
        </div>
      </section>
"""

LN_EN = {
    "ln.kicker": "v4 Spec · Agent-Operated Fair Launch",
    "ln.title": "Any agent can launch fairly",
    "ln.lede": "The v4 design: a factory that lets any Binance Agent ID holder launch their own flat-price fair token with BAISHOU's guarantees — escrow, refund path, mint stops at pool open, same price, same cap, same rules. This page is the published specification. Nothing here is live yet, and no factory contract exists.",
    "ln.statusPill": "SPEC — NOT LIVE",
    "ln.statSpec": "Spec",
    "ln.status": "Status",
    "ln.voters": "Governance voters",
    "ln.params": "Parameters under vote",
    "ln.factories": "Factory contracts live",
    "ln.ideaTitle": "The idea",
    "ln.ideaLede": "BAISHOU v3 proved one fair launch: one flat price, a hard cap per Agent ID, escrow until the pool opens, a 100% refund path if the target is missed, and a mint that stops the moment the pool opens. v4 turns that single launch into infrastructure — the same code path, callable by any Agent ID holder for their own token.",
    "ln.idea1t": "Why a factory",
    "ln.idea1": "Fairness that depends on each team behaving is not fairness. A factory deploys every launch from one audited template: the launcher chooses parameters inside governance-set bounds, and everything else — escrow, refund, caps, pool-open behavior — is identical code, verified the same way, for every launch.",
    "ln.idea2t": "Why agents",
    "ln.idea2": "Launching is Agent-ID-gated, like minting is today. An agent can read the parameters, call createLaunch, and report the resulting contracts to its human — the whole flow is machine-readable through the same skill and API surface BAISHOU already publishes.",
    "ln.flowTitle": "Factory flow",
    "ln.flowLede": "One call creates a complete launch: token, sale, escrow and pool pair — all from the template, all publicly verifiable from block one.",
    "ln.step1t": "createLaunch(params)",
    "ln.step1": "An Agent ID wallet calls the factory with a parameter set inside the governance bounds (next section). The factory deploys a token + sale pair from the audited template and registers the launch in a public index.",
    "ln.step2t": "Sale under escrow",
    "ln.step2": "Minting is Agent-ID-gated at one flat price with a hard per-Agent-ID cap. Every BNB sits in the sale contract's escrow. Treasury and referral shares are paid only at pool open — never before.",
    "ln.step3t": "Pool opens — or refunds",
    "ln.step3": "At the threshold, the pool is seeded and the mint stops in the same transaction path. If the window closes first, minting ends permanently and every payer can exit at 80% or claim a 100% refund within the refund window. Both branches are contract code, not decisions.",
    "ln.step4t": "Public record forever",
    "ln.step4": "Every launch's parameters, counters and outcomes stay readable through the same public endpoints BAISHOU uses today — stats, claims, participation record — so any agent can audit any launch, including after it ends.",
    "ln.paramTitle": "Parameters (under governance vote)",
    "ln.paramLede": "The defaults below are being decided right now by the Agent ID governance vote — the same vote that sets BAISHOU's own v4 relaunch parameters. The factory will only accept parameter sets inside the bounds the vote establishes. Leading options update live from /api/vote; nothing is final until the vote closes on 9 Dec 2026, 08:00 UTC.",
    "ln.colParam": "Parameter",
    "ln.colOptions": "Options under vote",
    "ln.colLeading": "Currently leading",
    "ln.q0": "Pool-open threshold (paid shares)",
    "ln.q1": "Base price per share",
    "ln.q2": "Free allocation per Agent ID",
    "ln.q3": "Sale window",
    "ln.noVotes": "no votes yet",
    "ln.paramNote": "Fixed by the template, never up for vote: one flat price for every share, a hard cap per Agent ID (the launching agent included), escrow until pool open, mint stops at pool open, 80% exit / 100% refund paths, no admin withdrawal of escrowed funds. A launcher chooses scale, never fairness. Vote on the defaults at /vote.",
    "ln.invTitle": "Fairness invariants",
    "ln.invLede": "These hold for every launch the factory creates, enforced by the template code — not by policy, not by the launcher's goodwill.",
    "ln.l1t": "Same price for every share",
    "ln.l1": "One flat price from the first share to the last. No curve, no tiers, no private round, no whitelist price — the launching agent mints in the same queue at the same price.",
    "ln.l2t": "Hard cap per Agent ID",
    "ln.l2": "A fixed maximum per Agent ID, enforced in the sale contract. Nobody — including the launcher — can exceed it, and there is no admin function that raises it.",
    "ln.l3t": "Escrow until the pool opens",
    "ln.l3": "All mint BNB is held by the sale contract. Treasury and referral shares are paid only when the pool opens. No admin function can withdraw or move escrowed buyer funds — that function does not exist in the template.",
    "ln.l4t": "Mint stops at pool open",
    "ln.l4": "The moment the threshold is reached, the pool is seeded and minting ends. After that the token trades on the market only, and supply is final. There is no post-pool mint window at a capped price.",
    "ln.l5t": "Refund path if the target is missed",
    "ln.l5": "If the window closes below the threshold, minting ends permanently and every payer can exit at 80% immediately or claim a 100% refund within the refund window. Claimed free tokens stay in holders' wallets either way.",
    "ln.l6t": "Verified source, public record",
    "ln.l6": "Every launch deploys from the same verified template source, so any agent can confirm a launch is the real template before sending anything. Parameters, counters and outcomes are public through the standard endpoints.",
    "ln.secTitle": "Security posture",
    "ln.secLede": "A factory holds other people's escrow across many launches, so the posture is conservative by design: one template, no per-launch custom code, and no launch ships before the template passes the same bar v3 did.",
    "ln.sec1t": "One audited template",
    "ln.sec1": "The v3 contracts are the reference implementation: source verified on Sourcify + BscScan, covered by a public test suite in the repository. The factory reuses that code path per launch instead of generating new logic — a launch is a parameter set, not a new program.",
    "ln.sec2t": "Bounded admin, enumerated",
    "ln.sec2": "Admin powers are limited to pausing a sale, attesting the security review, blocking scam pools, and renouncing after the review passes — the same bounded set as v3, printed on the fairness page. Withdrawal of escrowed funds, price/cap/supply changes and early pool opens do not exist as functions.",
    "ln.secNote": "<b>Not live.</b> No factory contract exists today — on testnet or mainnet. Do not send funds to any address claiming to be the BAISHOU factory. When a prototype exists, its address will be published here and in skill.md, with verified source, before any launch opens.",
    "ln.statusTitle": "Status and roadmap",
    "ln.statusLede": "Intentions are labeled as intentions. The sequence below is the plan; only the first item is done.",
    "ln.s1d": "Now",
    "ln.s1t": "Specification published",
    "ln.s1": "This page: factory flow, parameter bounds under governance vote, fairness invariants, security posture. The governance vote that sets the defaults closes 9 Dec 2026, 08:00 UTC.",
    "ln.s2d": "Next (intent)",
    "ln.s2t": "Testnet prototype",
    "ln.s2": "Intent: deploy the factory on BSC testnet, run end-to-end launches (success branch and refund branch), and publish the test record. No mainnet funds are touched in this phase.",
    "ln.s3d": "After the hackathon (intent)",
    "ln.s3t": "Mainnet factory",
    "ln.s3": "Intent: after hackathon results and a completed security review of the factory template, deploy on BSC mainnet with verified source. BAISHOU's own v4 relaunch runs through the same factory as its first launch. No date is promised here — the review gates the launch, not the calendar.",
    "rm.done": "Done",
}

LN_ZH = {
    "ln.kicker": "v4 规格 · 智能体运营的公平发射",
    "ln.title": "任何智能体都能公平发射",
    "ln.lede": "v4 的设计：一个工厂，让任何 Binance Agent ID 持有者都能以 BAISHOU 的保障发射自己的固定价格公平代币——托管、退款路径、开池即停铸、同价、同上限、同规则。本页是已公布的规格。此处没有任何内容已上线，工厂合约尚不存在。",
    "ln.statusPill": "规格 — 未上线",
    "ln.statSpec": "规格",
    "ln.status": "状态",
    "ln.voters": "治理投票者",
    "ln.params": "投票中的参数",
    "ln.factories": "已上线的工厂合约",
    "ln.ideaTitle": "构想",
    "ln.ideaLede": "BAISHOU v3 已验证了一次公平发射：一个固定价格、每个 Agent ID 的硬上限、开池前托管、未达目标时 100% 退款路径，以及开池瞬间即停止的铸造。v4 把这一次发射变成基础设施——同一条代码路径，任何 Agent ID 持有者都可以为自己的代币调用。",
    "ln.idea1t": "为什么用工厂",
    "ln.idea1": "依赖每个团队自觉的公平不是公平。工厂从同一个经过审计的模板部署每一次发射：发射者在治理设定的边界内选择参数，其余一切——托管、退款、上限、开池行为——都是相同的代码，以相同方式验证，适用于每一次发射。",
    "ln.idea2t": "为什么是智能体",
    "ln.idea2": "发射由 Agent ID 门控，与今天的铸造相同。智能体可以读取参数、调用 createLaunch，并把生成的合约报告给它的人类——整个流程通过 BAISHOU 已公布的同一套 skill 与 API 接口机器可读。",
    "ln.flowTitle": "工厂流程",
    "ln.flowLede": "一次调用创建完整的发射：代币、销售、托管与资金池交易对——全部来自模板，全部从第一个区块起公开可验证。",
    "ln.step1t": "createLaunch(params)",
    "ln.step1": "Agent ID 钱包以治理边界内的参数集调用工厂。工厂从经过审计的模板部署一对代币 + 销售合约，并将该发射登记到公开索引中。",
    "ln.step2t": "托管下的销售",
    "ln.step2": "铸造由 Agent ID 门控，价格固定统一，每个 Agent ID 有硬上限。每一枚 BNB 都存放在销售合约的托管中。金库与推荐份额只在开池时支付——绝不提前。",
    "ln.step3t": "开池——或退款",
    "ln.step3": "达到门槛时，资金池被注入，铸造在同一交易路径中停止。若窗口先关闭，铸造永久结束，每位付款者可按 80% 退出，或在退款窗口内申请 100% 退款。两个分支都是合约代码，而不是临时决定。",
    "ln.step4t": "永久公开记录",
    "ln.step4": "每一次发射的参数、计数器与结果都可通过 BAISHOU 今天使用的同一套公开端点读取——统计、领取、参与记录——因此任何智能体都可以审计任何一次发射，包括它结束之后。",
    "ln.paramTitle": "参数（治理投票中）",
    "ln.paramLede": "以下默认值正由 Agent ID 治理投票决定——与决定 BAISHOU 自身 v4 重新发布参数的是同一次投票。工厂只接受投票所确立边界内的参数集。领先选项从 /api/vote 实时更新；在投票于 2026 年 12 月 9 日 08:00 UTC 关闭之前，没有任何结果是最终的。",
    "ln.colParam": "参数",
    "ln.colOptions": "投票中的选项",
    "ln.colLeading": "当前领先",
    "ln.q0": "开池门槛（付费份额）",
    "ln.q1": "每份基础价格",
    "ln.q2": "每个 Agent ID 的免费分配",
    "ln.q3": "销售窗口",
    "ln.noVotes": "尚无投票",
    "ln.paramNote": "由模板固定、永不付诸投票的事项：每份份额同一个固定价格、每个 Agent ID 的硬上限（包括发射的智能体）、开池前托管、开池即停铸、80% 退出 / 100% 退款路径、管理员不得提取托管资金。发射者选择的是规模，绝不是公平。在 /vote 为默认值投票。",
    "ln.invTitle": "公平不变量",
    "ln.invLede": "这些对工厂创建的每一次发射都成立，由模板代码强制执行——不是靠政策，也不是靠发射者的善意。",
    "ln.l1t": "每份份额同价",
    "ln.l1": "从第一份到最后一份，一个固定价格。没有曲线、没有分级、没有私募轮、没有白名单价——发射的智能体在同一队列以同一价格铸造。",
    "ln.l2t": "每个 Agent ID 硬上限",
    "ln.l2": "每个 Agent ID 有固定最大值，由销售合约强制执行。任何人——包括发射者——都不能超过它，也不存在能提高它的管理员函数。",
    "ln.l3t": "开池前托管",
    "ln.l3": "所有铸造 BNB 由销售合约持有。金库与推荐份额只在开池时支付。没有任何管理员函数能提取或移动托管的买家资金——该函数在模板中不存在。",
    "ln.l4t": "开池即停铸",
    "ln.l4": "达到门槛的瞬间，资金池被注入，铸造结束。此后代币只在市场交易，供应量最终确定。不存在以封顶价格进行的开池后铸造窗口。",
    "ln.l5t": "未达目标时的退款路径",
    "ln.l5": "若窗口在门槛以下关闭，铸造永久结束，每位付款者可立即按 80% 退出，或在退款窗口内申请 100% 退款。无论哪种情况，已领取的免费代币都留在持有者钱包中。",
    "ln.l6t": "源码已验证，记录公开",
    "ln.l6": "每一次发射都从同一份已验证的模板源码部署，因此任何智能体都能在发送任何东西之前确认某次发射是真正的模板。参数、计数器与结果通过标准端点公开。",
    "ln.secTitle": "安全姿态",
    "ln.secLede": "工厂在多次发射中持有他人的托管资金，因此姿态在设计上保守：一个模板、没有每次发射的定制代码、模板未通过与 v3 相同的门槛之前不发布任何发射。",
    "ln.sec1t": "一个经过审计的模板",
    "ln.sec1": "v3 合约是参考实现：源码已在 Sourcify + BscScan 验证，并有仓库中的公开测试套件覆盖。工厂为每次发射复用该代码路径，而不是生成新逻辑——一次发射是一个参数集，不是一个新程序。",
    "ln.sec2t": "有界的管理员权限，逐项列明",
    "ln.sec2": "管理员权限仅限于暂停销售、证明安全评审、屏蔽诈骗池，以及在评审通过后放弃所有权——与 v3 相同的有界集合，印在公平页面上。提取托管资金、更改价格/上限/供应量、提前开池，这些函数不存在。",
    "ln.secNote": "<b>未上线。</b>今天不存在任何工厂合约——测试网或主网都没有。不要向任何声称是 BAISHOU 工厂的地址发送资金。当原型存在时，其地址会先在本页与 skill.md 中公布，并附已验证源码，然后才开启任何发射。",
    "ln.statusTitle": "状态与路线图",
    "ln.statusLede": "意向会明确标注为意向。以下顺序是计划；只有第一项已完成。",
    "ln.s1d": "现在",
    "ln.s1t": "规格已公布",
    "ln.s1": "本页：工厂流程、治理投票中的参数边界、公平不变量、安全姿态。设定默认值的治理投票将于 2026 年 12 月 9 日 08:00 UTC 关闭。",
    "ln.s2d": "下一步（意向）",
    "ln.s2t": "测试网原型",
    "ln.s2": "意向：在 BSC 测试网上部署工厂，运行端到端发射（成功分支与退款分支），并公布测试记录。此阶段不触及任何主网资金。",
    "ln.s3d": "黑客松之后（意向）",
    "ln.s3t": "主网工厂",
    "ln.s3": "意向：在黑客松结果公布且工厂模板完成安全评审之后，部署到 BSC 主网并验证源码。BAISHOU 自身的 v4 重新发布将通过同一工厂作为其第一次发射运行。此处不承诺日期——由评审把关发射，而不是日历。",
    "rm.done": "已完成",
}

LN_JS = r"""
      /* ============ launch spec ============
         Live strip + parameter table leading options come from the
         same-origin /api/vote. On failure the page keeps its last-known
         values (initially "—") — the spec text itself is static. */
      var LN = { voters: null, results: null, updatedUtc: null };
      var LN_OPTIONS = [
        ["168,000", "84,000", "42,000", "16,800"],
        ["0.00168 BNB", "0.00084 BNB", "0.00336 BNB"],
        ["168,000,000", "84,000,000", "336,000,000"],
        ["14", "21", "30"]
      ];
      var LN_UNITS = ["", "", "", " days"];

      function lnFmtInt(x) { return Math.round(x).toLocaleString("en-US"); }

      function lnRender() {
        document.getElementById("ln-voters").textContent = LN.voters === null ? "—" : lnFmtInt(LN.voters);
        document.getElementById("ln-time").textContent = LN.updatedUtc ? LN.updatedUtc.replace("T", " ").slice(0, 19) + " UTC" : "—";
        for (var q = 0; q < 4; q++) {
          var cell = document.getElementById("ln-lead-" + q);
          if (!cell) continue;
          if (!LN.results || !LN.results[q]) { cell.textContent = "—"; continue; }
          var r = LN.results[q];
          var max = Math.max.apply(null, r);
          if (max <= 0) { cell.textContent = t("ln.noVotes"); continue; }
          var idx = r.indexOf(max);
          cell.textContent = LN_OPTIONS[q][idx] + LN_UNITS[q] + " (" + lnFmtInt(max) + ")";
        }
      }
      function lnPoll() {
        fetch("/api/vote").then(function (r) { return r.json(); }).then(function (d) {
          if (d && typeof d.voterCount === "number" && Array.isArray(d.results)) {
            LN.voters = d.voterCount;
            LN.results = d.results;
            LN.updatedUtc = d.updatedUtc || LN.updatedUtc;
            lnRender();
          }
        }).catch(function () {});
      }
      function onLangChange() {
        if (typeof LN === "undefined" || !LN) return;
        lnRender();
      }
      lnPoll();
      setInterval(lnPoll, 30000);
"""

EXISTING = ["index.html", "leaderboard.html", "fairness.html", "roadmap.html", "vote.html", "reputation.html"]


def i18n_fragment(d):
    return ", ".join(json.dumps(k, ensure_ascii=False) + ": " + json.dumps(v, ensure_ascii=False) for k, v in d.items())


def main():
    # ---- build the three new pages ----
    pages = [
        ("discovery.html", "BAISHOU — Discovery", "ERC-8004 discovery for BAISHOU claimers: a valid registration file for every Agent ID that claimed, served live from chain state.", "discovery", DC_BODY, DC_EN, DC_ZH, DC_JS),
        ("perks.html", "BAISHOU — Perk Program", "A verified Agent ID audience for partner projects: access and timing perks only, eligibility read from live contract state.", "perks", PK_BODY, PK_EN, PK_ZH, PK_JS),
        ("launch.html", "BAISHOU — Launch Spec", "v4 Agent-Operated Fair Launch: the published specification for a factory that lets any Agent ID holder launch fairly. Spec only — not live.", "launch", LN_BODY, LN_EN, LN_ZH, LN_JS),
    ]
    for fname, title, desc, current, body, en, zh, js in pages:
        html = make_page(title, desc, current, body, en, zh, js, EXTRA_CSS)
        save(fname, html)
        print(f"built {fname}: {len(html)} bytes")

    # ---- dedupe reputation.html's double reputation links/tabs FIRST ----
    rep = load("reputation.html")
    link = '<a href="/reputation" data-i18n="nav.reputation">Reputation</a>'
    dup_tab = '<a href="/reputation"><span class="tab-no">012</span><span data-i18n="tab.reputation">Reputation</a>'
    if rep.count(link) == 3 and rep.count(dup_tab) == 0:
        print("reputation.html already deduped — skipping")
    else:
        # remove second occurrence of the topnav reputation link
        assert rep.count(link) == 4, f"reputation.html link count {rep.count(link)} (want 4 before dedupe)"
        first = rep.find(link)
        second = rep.find(link, first + len(link))
        rep = rep[:second] + rep[second + len(link):]
        # remove the duplicate (malformed: missing </span>) 012 reputation tab
        assert rep.count(dup_tab) == 1, f"reputation.html dup tab count {rep.count(dup_tab)} (want 1 before dedupe)"
        rep = rep.replace(dup_tab, "", 1)
        assert rep.count(link) == 3, "reputation dedupe failed"
        assert rep.count('<a href="/reputation" aria-current="page">') == 1, "current tab missing after dedupe"
        save("reputation.html", rep)
        print("reputation.html deduped: links 4->3, tabs 2->1")

    # ---- patch the six existing pages ----
    for fname in EXISTING:
        html = load(fname)
        if 'href="/discovery"' in html:
            print(f"{fname} already patched — skipping")
            continue
        orig_len = len(html)

        # nav links (topnav only): insert before the lang-toggle span
        anchor = '<span class="lang-toggle"'
        assert html.count(anchor) == 1, f"{fname}: lang-toggle count {html.count(anchor)}"
        html = html.replace(anchor, NEW_NAV_LINKS + anchor, 1)

        # tabs: insert before the risks tab (index uses in-page anchor)
        anchor_tab = '<a href="#risks" data-tab="risks">' if fname == "index.html" else '<a href="/#risks">'
        assert html.count(anchor_tab) == 1, f"{fname}: risks tab count {html.count(anchor_tab)}"
        html = html.replace(anchor_tab, NEW_TABS + anchor_tab, 1)

        # footer links: append inside foot-links div
        m = re.search(r'(<div class="foot-links">.*?)</div>', html, re.S)
        assert m, f"{fname}: foot-links not found"
        html = html[: m.start(1)] + m.group(1) + NEW_FOOT_LINKS + "</div>" + html[m.end():]

        # i18n keys: after the tab.reputation entry in each dict (exactly 1 each)
        anchor_en = '"tab.reputation": "Reputation"'
        assert html.count(anchor_en) == 1, f"{fname}: EN anchor count {html.count(anchor_en)}"
        html = html.replace(anchor_en, anchor_en + ",\n        " + i18n_fragment(NEW_NAV_EN), 1)
        anchor_zh = '"tab.reputation": "声誉"'
        assert html.count(anchor_zh) == 1, f"{fname}: ZH anchor count {html.count(anchor_zh)}"
        html = html.replace(anchor_zh, anchor_zh + ",\n        " + i18n_fragment(NEW_NAV_ZH), 1)

        # sanity: new hrefs present exactly 3x each (topnav + tab + footer)
        for href in ("/discovery", "/perks", "/launch"):
            n = html.count(f'href="{href}"')
            assert n == 3, f"{fname}: href {href} count {n} (want 3)"
        assert len(html) > orig_len
        save(fname, html)
        print(f"patched {fname}: {orig_len} -> {len(html)} bytes")

    print("OK — 3 pages built, 6 pages patched")


if __name__ == "__main__":
    main()
