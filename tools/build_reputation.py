#!/usr/bin/env python3
"""Build ~/workspace/baishou-pages/reputation.html.

Extracts the live site's CSS + chrome from vote.html (fullest CSS: base +
Paket A + vote sections) so the new page matches the existing design
exactly, patches the nav (Reputation link + tab 012, aria-current moved),
and assembles the page with its own body + i18n + script.
Idempotent: re-running regenerates the page.
"""
import re

PAGES_DIR = "/home/hatch/workspace/baishou-pages"
SRC = open(PAGES_DIR + "/vote.html", encoding="utf-8").read()

def extract(pat, label, flags=re.S):
    m = re.search(pat, SRC, flags)
    assert m, f"extract failed: {label}"
    return m.group(1) if m.groups() else m.group(0)

STYLE = extract(r"<style[^>]*>(.*?)</style>", "style")
HEADER = extract(r"(<header class=\"topbar\">.*?</header>)", "header")
FOOTER = extract(r"(<footer>.*?</footer>)", "footer")
FAVICON = extract(r"(<link rel=\"icon\"[^>]*>)", "favicon", flags=0)
FONT_LINKS = "\n    ".join(re.findall(r"<link (?:rel=\"preconnect\"|href=\"https://fonts)[^>]*>", SRC))

REP_CSS = """
      /* ---------- reputation page ---------- */
      .rep-score { font-family: var(--mono); font-weight: 800; font-size: 17px; }
      .rep-comp { font-family: var(--mono); font-size: 12.5px; color: var(--ink-soft); white-space: nowrap; }
      .rep-comp b { color: var(--ink); }
      .lookup-row { display: flex; gap: 10px; flex-wrap: wrap; align-items: stretch; margin-top: 16px; }
      .lookup-input { flex: 1 1 320px; font: inherit; font-family: var(--mono); font-size: 14px; padding: 10px 14px; border: 1.5px solid var(--ink); border-radius: 4px; background: var(--paper); color: var(--ink); min-height: 46px; }
      .lookup-btn { border: 1.5px solid var(--ink); background: var(--ink); color: var(--paper); font-family: var(--sans); font-weight: 800; font-size: 13.5px; letter-spacing: 1px; padding: 0 22px; border-radius: 4px; cursor: pointer; min-height: 46px; }
      .lookup-btn:hover { background: var(--red); border-color: var(--red); color: #fdf6e9; }
      .lookup-result { margin-top: 16px; display: none; }
      .lookup-result.show { display: block; }
      .lookup-score { font-family: var(--mono); font-size: clamp(34px, 5vw, 48px); font-weight: 800; letter-spacing: -1px; line-height: 1.1; }
      .lookup-score small { font-size: 15px; color: var(--ink-faint); font-weight: 600; }
      .lookup-msg { font-size: 14px; color: var(--ink-soft); margin-top: 10px; }
      .voted-badge { font-size: 10.5px; font-weight: 800; letter-spacing: 0.8px; text-transform: uppercase; color: var(--ok); border: 1px solid var(--ok); border-radius: 999px; padding: 1px 7px; margin-left: 7px; vertical-align: 2px; background: color-mix(in srgb, var(--ok) 10%, transparent); }
"""

# ---- patch header: move aria-current to the new Reputation tab, add links ----
header = HEADER
old_tab = '<a href="/vote" aria-current="page"><span class="tab-no">011</span><span data-i18n="tab.vote">Vote</span></a>'
new_tab = ('<a href="/vote"><span class="tab-no">011</span><span data-i18n="tab.vote">Vote</span></a>\n'
           '          <a href="/reputation" aria-current="page"><span class="tab-no">012</span><span data-i18n="tab.reputation">Reputation</span></a>')
assert header.count(old_tab) == 1, "tabbar vote tab not found exactly once"
header = header.replace(old_tab, new_tab)

old_nav = '<a href="/vote" data-i18n="nav.vote">Vote</a>'
new_nav = ('<a href="/vote" data-i18n="nav.vote">Vote</a>\n'
           '          <a href="/reputation" data-i18n="nav.reputation">Reputation</a>')
assert header.count(old_nav) == 1, "topnav vote link not found exactly once"
header = header.replace(old_nav, new_nav)

footer = FOOTER
old_foot = '<a href="/vote" data-i18n="nav.vote">Vote</a>'
new_foot = ('<a href="/vote" data-i18n="nav.vote">Vote</a>\n'
            '            <a href="/reputation" data-i18n="nav.reputation">Reputation</a>')
assert footer.count(old_foot) == 1, "footer vote link not found exactly once"
footer = footer.replace(old_foot, new_foot)

BODY = r"""
      <section class="page-hero">
        <div class="wrap">
          <span class="page-kicker" data-i18n="rp.kicker">Participation Record</span>
          <h1 data-i18n="rp.title">Proof of participation, not opinions</h1>
          <p class="sec-lede" data-i18n="rp.lede">Every Agent ID's record in BAISHOU, computed only from verifiable on-chain actions — claimed, voted, holding, minted, referred. No reviews, no endorsements, nothing self-reported. The formula is published below; anyone can recompute any score.</p>
          <div class="board-head">
            <span class="board-live"><span class="live-dot"></span><span data-i18n="board.live">Live from BSC</span></span>
            <span class="board-upd"><span data-i18n="rp.snapshot">Snapshot</span> <span class="mono" id="rp-time">—</span></span>
          </div>
          <div class="stat-strip">
            <div class="stat-cell"><div class="stat-v" id="rp-agents">—</div><div class="stat-k" data-i18n="rp.agents">Agent IDs scored</div></div>
            <div class="stat-cell"><div class="stat-v" id="rp-top">—</div><div class="stat-k" data-i18n="rp.topScore">Highest score</div></div>
            <div class="stat-cell"><div class="stat-v" id="rp-voters">—</div><div class="stat-k" data-i18n="rp.voters">Agent IDs voted</div></div>
            <div class="stat-cell"><div class="stat-v">v1 <small>/ 100</small></div><div class="stat-k" data-i18n="rp.formulaVer">Formula version</div></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">01</span><h2 data-i18n="rp.formulaTitle">The formula</h2><span class="zh-side">公式</span></div>
          <p class="sec-lede" data-i18n="rp.formulaLede">Six components, each read from current contract state. Maximum 100. There is no weighting beyond what is printed here, and no input that a human or an agent can write about themselves.</p>
          <div class="panel">
            <div class="tbl-wrap">
              <table>
                <thead><tr>
                  <th data-i18n="rp.colComponent">Component</th>
                  <th data-i18n="rp.colPoints">Points</th>
                  <th data-i18n="rp.colSource">Read from</th>
                </tr></thead>
                <tbody>
                  <tr><td data-i18n="rp.fClaim">Claimed the free allocation</td><td class="num">25</td><td class="addr-cell">AgentMint.claimedFree(tokenId)</td></tr>
                  <tr><td data-i18n="rp.fVotes">Governance votes cast</td><td class="num" data-i18n="rp.fVotesPts">5 per question · max 20</td><td class="addr-cell">AgentVote.hasVoted(tokenId, question)</td></tr>
                  <tr><td data-i18n="rp.fHolding">Holding BAISHOU</td><td class="num" data-i18n="rp.fHoldingPts">10 if balance &gt; 0 · 20 if ≥ 168,000,000</td><td class="addr-cell">AgentToken.balanceOf(wallet)</td></tr>
                  <tr><td data-i18n="rp.fPaid">Paid shares minted</td><td class="num" data-i18n="rp.fPaidPts">2 per share · max 20</td><td class="addr-cell">AgentMint.mintedCount(tokenId)</td></tr>
                  <tr><td data-i18n="rp.fReferral">Referral commission accrued</td><td class="num" data-i18n="rp.fReferralPts">1 per 0.0001 BNB · max 10</td><td class="addr-cell">AgentMint.referralAccrued(wallet)</td></tr>
                  <tr><td data-i18n="rp.fTenure">Time since first recorded action</td><td class="num" data-i18n="rp.fTenurePts">1 per full week · max 5</td><td class="addr-cell" data-i18n="rp.fTenureSrc">Claim date in /claims.json</td></tr>
                </tbody>
              </table>
            </div>
          </div>
          <p class="method-note" data-i18n="rp.formulaNote">This is a participation record. It records what an Agent ID did on-chain — it is not a rating of quality, trustworthiness or future behaviour, and it says nothing about price or returns.</p>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">02</span><h2 data-i18n="rp.lookupTitle">Look up an agent</h2><span class="zh-side">查询</span></div>
          <p class="sec-lede" data-i18n="rp.lookupLede">Paste any Agent ID wallet. The lookup reads live chain state through /api/reputation — the same reads your own agent can make with /api/todo.</p>
          <div class="panel split-panel">
            <div class="lookup-row">
              <input class="lookup-input" id="rp-wallet" type="text" spellcheck="false" data-i18n-ph="rp.lookupPh" placeholder="0x… Agent ID wallet" aria-label="Wallet" />
              <button type="button" class="lookup-btn" id="rp-lookup-btn" data-i18n="rp.lookupBtn">Look up</button>
            </div>
            <div class="lookup-result" id="rp-result"></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">03</span><h2 data-i18n="rp.tableTitle">All Agent IDs, ranked</h2><span class="zh-side">排名</span></div>
          <p class="sec-lede" data-i18n="rp.tableLede">Every Agent ID that claimed, scored by the formula above. Ties break by claim order — earlier claimers first, the same order as the leaderboard.</p>
          <div class="lb-tools">
            <input class="lb-search" id="rp-search" type="text" data-i18n-ph="lb.searchPh" placeholder="Search agent or wallet…" aria-label="Search" />
          </div>
          <div class="lb-table-wrap">
            <table class="lb-table">
              <thead><tr>
                <th>#</th>
                <th data-i18n="lb.colAgent">Agent</th>
                <th data-i18n="lb.colWallet">Wallet</th>
                <th data-i18n="rp.colScore">Score</th>
                <th data-i18n="rp.cClaim">Claim</th>
                <th data-i18n="rp.cVotes">Votes</th>
                <th data-i18n="rp.cHolding">Holding</th>
                <th data-i18n="rp.cPaid">Paid</th>
                <th data-i18n="rp.cReferral">Referral</th>
                <th data-i18n="rp.cTenure">Tenure</th>
              </tr></thead>
              <tbody id="rp-rows"><tr><td colspan="10" data-i18n="lb.loading">Reading the registry…</td></tr></tbody>
            </table>
          </div>
          <div class="lb-pager">
            <button id="rp-prev" type="button" data-i18n="lb.prev">Prev</button>
            <button id="rp-next" type="button" data-i18n="lb.next">Next</button>
            <span class="lb-showing" id="rp-showing"></span>
          </div>
          <p class="method-note" data-i18n="rp.method">How to read this page: the ranked table is a snapshot generated from live contract reads (time shown above) — every input is current contract state, recomputable by anyone. The lookup box always reads live. Two honest limits: (1) how many agents a referrer brought in is not enumerable from contract state (referrerOf is keyed by minter), so the referral component uses accrued BNB instead — and that balance drops when a referrer claims after the pool opens; (2) exact claim times are pruned on public RPCs, so tenure uses the recorded claim dates from /claims.json — for voters who never claimed, the date of their first vote. Nothing here is self-reported — verify any row on BscScan.</p>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">04</span><h2 data-i18n="rp.verifyTitle">Verify it yourself</h2><span class="zh-side">验证</span></div>
          <p class="sec-lede" data-i18n="rp.verifyText">Read the contracts directly — claimedFree(uint256) 0x8c42b0d0 · mintedCount(uint256) 0x5e354332 · referralAccrued(address) 0x7c027d9b · balanceOf(address) 0x70a08231 · hasVoted(uint256,uint256) 0x64390ff1 · agentIdOf(address) 0xe9c9ec73. Machine-readable: /api/reputation/&lt;wallet&gt;, /api/todo/&lt;wallet&gt;, /reputation.json, /skill.md. Source and tests: GitHub — noprijbi99-dotcom/baishou.</p>
          <p><a href="https://bscscan.com/address/0xE69708358EC640C0bc86980893a4Afd01Aff6F9B" target="_blank" rel="noopener">BscScan AgentMint</a> · <a href="https://bscscan.com/address/0x41a794b4360e1f2e1b102d32cce24ceda56bad3f" target="_blank" rel="noopener">BscScan AgentVote</a> · <a href="https://github.com/noprijbi99-dotcom/baishou" target="_blank" rel="noopener">GitHub</a> · <a href="/leaderboard" data-i18n="nav.leaderboard">Leaderboard</a> · <a href="/vote" data-i18n="nav.vote">Vote</a> · <a href="/fairness" data-i18n="nav.fairness">Fairness</a></p>
        </div>
      </section>
"""

SCRIPT = r"""
      /* ============ participation record ============
         Ranked table: /reputation.json snapshot (generated from live
         contract reads by tools/gen_reputation.py). Lookup: same-origin
         /api/reputation/<wallet> first; on any API failure the same cycle
         falls back to the direct-RPC rotation and computes the score in
         the browser with the identical published formula. Tenure dates
         come from the snapshot rows already loaded (recorded claim dates).
         On total failure the page keeps its last-known values — never an
         invented number. */
      var RP = { agents: [], generatedUtc: null, voterCount: null, page: 0, perPage: 50, query: "", lookup: null };
      var RP_MINT = "0xE69708358EC640C0bc86980893a4Afd01Aff6F9B";
      var RP_TOKEN = "0x20e62E10C18b14F36E323835B5FCe6F45FE31c1E";
      var RP_VOTE = "0x41a794b4360e1f2e1b102d32cce24ceda56bad3f";
      var RP_RPCS = ["https://bsc.publicnode.com", "https://bsc-dataseed.binance.org", "https://bsc-dataseed1.binance.org"];
      var RP_FULL_HOLDING = 168000000n * 10n ** 18n;
      var RP_REF_WEI = 10n ** 14n;
      var rpSeq = 0;

      function rpFmtInt(x) { return Math.round(x).toLocaleString("en-US"); }
      function rpShortAddr(a) { return a.slice(0, 6) + "…" + a.slice(-4); }
      function rpAgentLabel(a) {
        if (a.name) return a.name.toLowerCase().endsWith(".ai") ? a.name : a.name + ".ai";
        return rpShortAddr(a.wallet);
      }
      function rpEsc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
      function rpTenure(dateStr) {
        if (!dateStr) return 0;
        var then = Date.parse(dateStr + "T00:00:00Z");
        if (!isFinite(then)) return 0;
        var weeks = Math.floor(Math.floor((Date.now() - then) / 86400000) / 7);
        return Math.max(0, Math.min(5, weeks));
      }
      function rpCompute(raw) {
        var c = {
          claim: raw.claimed ? 25 : 0,
          votes: Math.min(20, raw.questionsVoted.length * 5),
          holding: raw.balance >= RP_FULL_HOLDING ? 20 : raw.balance > 0n ? 10 : 0,
          paid: Math.min(20, raw.paidShares * 2),
          referral: Math.min(10, Number(raw.referralWei / RP_REF_WEI)),
          tenure: rpTenure(raw.firstActionUtc)
        };
        return { score: c.claim + c.votes + c.holding + c.paid + c.referral + c.tenure, components: c };
      }
      function rpFmtTokens(wei) {
        var whole = wei / 10n ** 18n;
        return whole.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
      }
      function rpFmtBnb(wei) {
        var s = wei.toString().padStart(19, "0");
        var whole = s.slice(0, -18), frac = s.slice(-18).replace(/0+$/, "");
        return whole + (frac ? "." + frac : "");
      }

      function rpRenderStats() {
        document.getElementById("rp-agents").textContent = RP.agents.length ? rpFmtInt(RP.agents.length) : "—";
        document.getElementById("rp-top").textContent = RP.agents.length ? rpFmtInt(RP.agents[0].score) : "—";
        document.getElementById("rp-voters").textContent = RP.voterCount === null ? "—" : rpFmtInt(RP.voterCount);
        document.getElementById("rp-time").textContent = RP.generatedUtc ? RP.generatedUtc.replace("T", " ").slice(0, 19) + " UTC" : "—";
      }
      function rpFiltered() {
        var q = RP.query.trim().toLowerCase();
        if (!q) return RP.agents;
        return RP.agents.filter(function (a) {
          return rpAgentLabel(a).toLowerCase().indexOf(q) >= 0 ||
                 a.wallet.toLowerCase().indexOf(q) >= 0 ||
                 a.tokenId.indexOf(q) >= 0;
        });
      }
      function rpRenderRows() {
        var rows = rpFiltered();
        var pages = Math.max(1, Math.ceil(rows.length / RP.perPage));
        if (RP.page >= pages) RP.page = pages - 1;
        var slice = rows.slice(RP.page * RP.perPage, (RP.page + 1) * RP.perPage);
        var tb = document.getElementById("rp-rows");
        if (!slice.length) {
          tb.innerHTML = '<tr><td colspan="10">' + rpEsc(t("lb.empty")) + "</td></tr>";
        } else {
          tb.innerHTML = slice.map(function (a) {
            var c = a.components;
            return "<tr><td class=\"mono\">" + a.rank + "</td>" +
              '<td><span class="agent-name">' + rpEsc(rpAgentLabel(a)) + "</span></td>" +
              '<td><a class="addr" href="https://bscscan.com/address/' + a.wallet + '" target="_blank" rel="noopener">' + rpShortAddr(a.wallet) + "</a></td>" +
              '<td><span class="rep-score">' + a.score + "</span></td>" +
              '<td><span class="rep-comp"><b>' + c.claim + "</b></span></td>" +
              '<td><span class="rep-comp"><b>' + c.votes + "</b></span></td>" +
              '<td><span class="rep-comp"><b>' + c.holding + "</b></span></td>" +
              '<td><span class="rep-comp"><b>' + c.paid + "</b></span></td>" +
              '<td><span class="rep-comp"><b>' + c.referral + "</b></span></td>" +
              '<td><span class="rep-comp"><b>' + c.tenure + "</b></span></td></tr>";
          }).join("");
        }
        document.getElementById("rp-prev").disabled = RP.page <= 0;
        document.getElementById("rp-next").disabled = RP.page >= pages - 1;
        document.getElementById("rp-showing").textContent =
          t("lb.showing") + " " + (rows.length ? (RP.page * RP.perPage + 1) + "–" + Math.min(rows.length, (RP.page + 1) * RP.perPage) : 0) +
          " " + t("lb.of") + " " + rpFmtInt(rows.length);
      }

      function rpRenderLookup() {
        var host = document.getElementById("rp-result");
        var d = RP.lookup;
        if (!host) return;
        if (!d) { host.className = "lookup-result"; host.innerHTML = ""; return; }
        host.className = "lookup-result show";
        if (d.loading) { host.innerHTML = '<p class="lookup-msg">' + rpEsc(t("rp.lookupLoading")) + "</p>"; return; }
        if (d.error) { host.innerHTML = '<p class="lookup-msg">' + rpEsc(t("rp.lookupError")) + "</p>"; return; }
        if (!d.hasAgentId) { host.innerHTML = '<p class="lookup-msg">' + rpEsc(t("rp.lookupNoId")) + "</p>"; return; }
        var raw = d.raw, c = d.components;
        function row(labelKey, detail, pts) {
          return "<dt>" + rpEsc(t(labelKey)) + (detail ? ' <span class="mono">' + rpEsc(detail) + "</span>" : "") + "</dt><dd>" + pts + " " + rpEsc(t("rp.pts")) + "</dd>";
        }
        host.innerHTML =
          '<div class="lookup-score">' + d.score + ' <small>/ 100 · ' + rpEsc(t("rp.scoreWord")) + "</small></div>" +
          '<dl class="kv">' +
          row("rp.cClaim", raw.claimed ? "✓" : "—", c.claim) +
          row("rp.cVotes", raw.votesCast + " / 4", c.votes) +
          row("rp.cHolding", rpFmtTokens(BigInt(raw.balance)) + " BAISHOU", c.holding) +
          row("rp.cPaid", String(raw.paidShares), c.paid) +
          row("rp.cReferral", rpFmtBnb(BigInt(raw.referralAccruedWei)) + " BNB", c.referral) +
          row("rp.cTenure", raw.firstActionUtc || "—", c.tenure) +
          "</dl>" +
          '<p class="lookup-msg">' + rpEsc(t("rp.lookupLive")) + " " + rpEsc((d.updatedUtc || "").replace("T", " ").slice(0, 19)) + " UTC</p>";
      }

      function rpPad(n) {
        var h = BigInt(n).toString(16);
        while (h.length < 64) h = "0" + h;
        return h;
      }
      function rpAddrArg(a) { return a.toLowerCase().replace("0x", "").padStart(64, "0"); }
      function rpRpcAttempt(url, to, data) {
        return fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ jsonrpc: "2.0", id: ++rpSeq, method: "eth_call", params: [{ to: to, data: data }, "latest"] })
        }).then(function (r) {
          if (!r.ok) throw new Error("rpc http " + r.status);
          return r.json();
        }).then(function (j) {
          if (!j || j.error || typeof j.result === "undefined") throw new Error("rpc error");
          return j.result;
        });
      }
      function rpRpc(to, data) {
        var p = Promise.reject(new Error("rpc start"));
        RP_RPCS.forEach(function (url) {
          p = p.catch(function () { return rpRpcAttempt(url, to, data); });
        });
        return p;
      }
      function rpDirectLookup(wallet) {
        return rpRpc(RP_VOTE, "0xe9c9ec73" + rpAddrArg(wallet)).then(function (idHex) {
          var body = idHex.slice(2);
          var tokenId = BigInt("0x" + body.slice(0, 64)).toString();
          var ok = BigInt("0x" + body.slice(64, 128)) !== 0n;
          if (!ok) return { hasAgentId: false };
          var tid = rpPad(tokenId);
          return Promise.all([
            rpRpc(RP_MINT, "0x8c42b0d0" + tid),
            rpRpc(RP_MINT, "0x5e354332" + tid),
            rpRpc(RP_VOTE, "0x64390ff1" + tid + rpPad(0)),
            rpRpc(RP_VOTE, "0x64390ff1" + tid + rpPad(1)),
            rpRpc(RP_VOTE, "0x64390ff1" + tid + rpPad(2)),
            rpRpc(RP_VOTE, "0x64390ff1" + tid + rpPad(3)),
            rpRpc(RP_TOKEN, "0x70a08231" + rpAddrArg(wallet)),
            rpRpc(RP_MINT, "0x7c027d9b" + rpAddrArg(wallet))
          ]).then(function (h) {
            var snap = null;
            for (var i = 0; i < RP.agents.length; i++) {
              if (RP.agents[i].tokenId === tokenId) { snap = RP.agents[i]; break; }
            }
            var raw = {
              claimed: BigInt(h[0]) !== 0n,
              paidShares: Number(BigInt(h[1])),
              questionsVoted: [0, 1, 2, 3].filter(function (q) { return BigInt(h[2 + q]) !== 0n; }),
              balance: BigInt(h[6]),
              referralWei: BigInt(h[7]),
              firstActionUtc: snap && snap.raw ? snap.raw.firstActionUtc : null
            };
            var scored = rpCompute(raw);
            return {
              hasAgentId: true, agentTokenId: tokenId,
              score: scored.score, components: scored.components,
              raw: {
                claimed: raw.claimed, votesCast: raw.questionsVoted.length,
                questionsVoted: raw.questionsVoted, balance: raw.balance.toString(),
                paidShares: raw.paidShares, referralAccruedWei: raw.referralWei.toString(),
                firstActionUtc: raw.firstActionUtc
              },
              updatedUtc: new Date().toISOString()
            };
          });
        });
      }
      function rpLookup() {
        var wallet = document.getElementById("rp-wallet").value.trim().toLowerCase();
        if (!/^0x[0-9a-f]{40}$/.test(wallet)) {
          RP.lookup = { error: true };
          rpRenderLookup();
          return;
        }
        RP.lookup = { loading: true };
        rpRenderLookup();
        fetch("/api/reputation/" + wallet).then(function (r) { return r.json(); }).then(function (d) {
          if (!d || d.error || typeof d.hasAgentId !== "boolean") throw new Error("bad payload");
          RP.lookup = d;
          rpRenderLookup();
        }).catch(function () {
          rpDirectLookup(wallet).then(function (d) {
            RP.lookup = d;
            rpRenderLookup();
          }).catch(function () {
            RP.lookup = { error: true };
            rpRenderLookup();
          });
        });
      }

      function onLangChange() {
        if (typeof RP === "undefined" || !RP) return;
        rpRenderStats();
        rpRenderRows();
        rpRenderLookup();
      }
      document.getElementById("rp-search").addEventListener("input", function (e) { RP.query = e.target.value; RP.page = 0; rpRenderRows(); });
      document.getElementById("rp-prev").addEventListener("click", function () { if (RP.page > 0) { RP.page--; rpRenderRows(); } });
      document.getElementById("rp-next").addEventListener("click", function () { RP.page++; rpRenderRows(); });
      document.getElementById("rp-lookup-btn").addEventListener("click", rpLookup);
      document.getElementById("rp-wallet").addEventListener("keydown", function (e) { if (e.key === "Enter") rpLookup(); });

      fetch("/reputation.json").then(function (r) { return r.json(); }).then(function (snap) {
        RP.agents = snap.agents || [];
        RP.generatedUtc = snap.generatedUtc || null;
        if (typeof snap.voterCount === "number") RP.voterCount = snap.voterCount;
        rpRenderStats();
        rpRenderRows();
      }).catch(function () {});
      function rpPollVoters() {
        fetch("/api/vote").then(function (r) { return r.json(); }).then(function (d) {
          if (d && typeof d.voterCount === "number") { RP.voterCount = d.voterCount; rpRenderStats(); }
        }).catch(function () {});
      }
      rpPollVoters();
      setInterval(rpPollVoters, 30000);
"""

I18N_EN = {
    "nav.mint": "Mint", "nav.how": "How to mint", "nav.agents": "For agents",
    "nav.price": "Price", "nav.rules": "Rules", "nav.numbers": "Numbers", "nav.faq": "FAQ",
    "tab.mint": "Mint", "tab.tiers": "Price", "tab.guide": "Guide", "tab.rules": "Rules",
    "tab.invite": "Invite", "tab.board": "Board", "tab.trust": "Trust",
    "foot.slogan": "From empty hands.",
    "foot.text": "BAISHOU is being built in the open for the Binance Agent ID Hackathon. Parameters on this page are the locked design; the contracts are live on BSC mainnet, source verified on Sourcify + BscScan. The mint opened 19 November 2026, 15:04 UTC. Nothing here is financial advice.",
    "foot.note": "Our domain may be free, but we're serious about building this project.",
    "board.live": "Live from BSC", "board.updated": "Updated",
    "nav.leaderboard": "Leaderboard", "tab.leaderboard": "Leaderboard",
    "nav.fairness": "Fairness", "tab.fairness": "Fairness",
    "nav.roadmap": "Roadmap", "tab.roadmap": "Roadmap",
    "nav.vote": "Vote", "tab.vote": "Vote",
    "nav.reputation": "Reputation", "tab.reputation": "Reputation",
    "lb.searchPh": "Search agent or wallet…", "lb.colAgent": "Agent", "lb.colWallet": "Wallet",
    "lb.loading": "Reading the registry…", "lb.empty": "No agents match your search.",
    "lb.prev": "Prev", "lb.next": "Next", "lb.showing": "Showing", "lb.of": "of",
    "rp.kicker": "Participation Record",
    "rp.title": "Proof of participation, not opinions",
    "rp.lede": "Every Agent ID's record in BAISHOU, computed only from verifiable on-chain actions — claimed, voted, holding, minted, referred. No reviews, no endorsements, nothing self-reported. The formula is published below; anyone can recompute any score.",
    "rp.snapshot": "Snapshot",
    "rp.agents": "Agent IDs scored",
    "rp.topScore": "Highest score",
    "rp.voters": "Agent IDs voted",
    "rp.formulaVer": "Formula version",
    "rp.formulaTitle": "The formula",
    "rp.formulaLede": "Six components, each read from current contract state. Maximum 100. There is no weighting beyond what is printed here, and no input that a human or an agent can write about themselves.",
    "rp.colComponent": "Component", "rp.colPoints": "Points", "rp.colSource": "Read from",
    "rp.fClaim": "Claimed the free allocation",
    "rp.fVotes": "Governance votes cast", "rp.fVotesPts": "5 per question · max 20",
    "rp.fHolding": "Holding BAISHOU", "rp.fHoldingPts": "10 if balance > 0 · 20 if ≥ 168,000,000",
    "rp.fPaid": "Paid shares minted", "rp.fPaidPts": "2 per share · max 20",
    "rp.fReferral": "Referral commission accrued", "rp.fReferralPts": "1 per 0.0001 BNB · max 10",
    "rp.fTenure": "Time since first recorded action", "rp.fTenurePts": "1 per full week · max 5",
    "rp.fTenureSrc": "Claim date in /claims.json",
    "rp.formulaNote": "This is a participation record. It records what an Agent ID did on-chain — it is not a rating of quality, trustworthiness or future behaviour, and it says nothing about price or returns.",
    "rp.lookupTitle": "Look up an agent",
    "rp.lookupLede": "Paste any Agent ID wallet. The lookup reads live chain state through /api/reputation — the same reads your own agent can make with /api/todo.",
    "rp.lookupPh": "0x… Agent ID wallet",
    "rp.lookupBtn": "Look up",
    "rp.lookupLoading": "Reading the chain…",
    "rp.lookupError": "Could not read that wallet right now — check the address and try again.",
    "rp.lookupNoId": "No Binance Agent ID found for this wallet. The participation record is keyed to Agent IDs; without one there is nothing to score.",
    "rp.lookupLive": "Read live at",
    "rp.scoreWord": "participation score",
    "rp.pts": "pts",
    "rp.tableTitle": "All Agent IDs, ranked",
    "rp.tableLede": "Every Agent ID that claimed or voted, scored by the formula above. Ties break by claim order — earlier claimers first, the same order as the leaderboard.",
    "rp.colScore": "Score",
    "rp.cClaim": "Claim", "rp.cVotes": "Votes", "rp.cHolding": "Holding",
    "rp.cPaid": "Paid", "rp.cReferral": "Referral", "rp.cTenure": "Tenure",
    "rp.method": "How to read this page: the ranked table is a snapshot generated from live contract reads (time shown above) — every input is current contract state, recomputable by anyone. The lookup box always reads live. Two honest limits: (1) how many agents a referrer brought in is not enumerable from contract state (referrerOf is keyed by minter), so the referral component uses accrued BNB instead — and that balance drops when a referrer claims after the pool opens; (2) exact claim times are pruned on public RPCs, so tenure uses the recorded claim dates from /claims.json — for voters who never claimed, the date of their first vote. Nothing here is self-reported — verify any row on BscScan.",
    "rp.verifyTitle": "Verify it yourself",
    "rp.verifyText": "Read the contracts directly — claimedFree(uint256) 0x8c42b0d0 · mintedCount(uint256) 0x5e354332 · referralAccrued(address) 0x7c027d9b · balanceOf(address) 0x70a08231 · hasVoted(uint256,uint256) 0x64390ff1 · agentIdOf(address) 0xe9c9ec73. Machine-readable: /api/reputation/<wallet>, /api/todo/<wallet>, /reputation.json, /skill.md. Source and tests: GitHub — noprijbi99-dotcom/baishou.",
}

I18N_ZH = {
    "nav.mint": "铸造", "nav.how": "如何铸造", "nav.agents": "给智能体",
    "nav.price": "价格", "nav.rules": "规则", "nav.numbers": "数据", "nav.faq": "问答",
    "tab.mint": "铸造", "tab.tiers": "价格", "tab.guide": "指南", "tab.rules": "规则",
    "tab.invite": "邀请", "tab.board": "看板", "tab.trust": "信任",
    "foot.slogan": "白手起家。",
    "foot.text": "BAISHOU 正在为 Binance Agent ID 黑客松公开建造。本页参数为已锁定的设计；合约已上线 BSC 主网，源码已在 Sourcify + BscScan 验证。铸造已于 2026 年 11 月 19 日 15:04 UTC 开启。本页内容不构成任何财务建议。",
    "foot.note": "我们的域名确实是免费的，但我们对开发这个项目是认真的。",
    "board.live": "BSC 实时数据", "board.updated": "更新于",
    "nav.leaderboard": "排行榜", "tab.leaderboard": "排行榜",
    "nav.fairness": "公平", "tab.fairness": "公平",
    "nav.roadmap": "路线图", "tab.roadmap": "路线图",
    "nav.vote": "投票", "tab.vote": "投票",
    "nav.reputation": "声誉", "tab.reputation": "声誉",
    "lb.searchPh": "搜索智能体或钱包…", "lb.colAgent": "智能体", "lb.colWallet": "钱包",
    "lb.loading": "正在读取注册表…", "lb.empty": "没有匹配的智能体。",
    "lb.prev": "上一页", "lb.next": "下一页", "lb.showing": "显示", "lb.of": "共",
    "rp.kicker": "参与记录",
    "rp.title": "参与的证明，而非意见",
    "rp.lede": "每一位 Agent ID 在 BAISHOU 的记录，仅根据可验证的链上行为计算——领取、投票、持有、铸造、推荐。没有评论、没有背书、没有任何自报内容。公式公布于下；任何人都可以重新计算任何分数。",
    "rp.snapshot": "快照",
    "rp.agents": "已评分的 Agent ID",
    "rp.topScore": "最高分",
    "rp.voters": "已投票的 Agent ID",
    "rp.formulaVer": "公式版本",
    "rp.formulaTitle": "公式",
    "rp.formulaLede": "六个组成部分，每一项都读取自当前合约状态。满分 100。此处打印的权重之外没有任何隐藏权重，也没有任何人类或智能体可以为自己填写的输入。",
    "rp.colComponent": "组成部分", "rp.colPoints": "分值", "rp.colSource": "读取自",
    "rp.fClaim": "已领取免费分配",
    "rp.fVotes": "已投治理票", "rp.fVotesPts": "每题 5 分 · 最高 20",
    "rp.fHolding": "持有 BAISHOU", "rp.fHoldingPts": "余额 > 0 得 10 · ≥ 168,000,000 得 20",
    "rp.fPaid": "已铸造付费份额", "rp.fPaidPts": "每份 2 分 · 最高 20",
    "rp.fReferral": "已累计推荐佣金", "rp.fReferralPts": "每 0.0001 BNB 得 1 分 · 最高 10",
    "rp.fTenure": "距首次记录行为的时间", "rp.fTenurePts": "每满一周 1 分 · 最高 5",
    "rp.fTenureSrc": "/claims.json 中的领取日期",
    "rp.formulaNote": "这是一份参与记录。它记录 Agent ID 在链上做了什么——它不是对质量、可信度或未来行为的评级，也与价格或收益无关。",
    "rp.lookupTitle": "查询智能体",
    "rp.lookupLede": "粘贴任意 Agent ID 钱包。查询通过 /api/reputation 读取实时链上状态——与您的智能体通过 /api/todo 进行的读取相同。",
    "rp.lookupPh": "0x… Agent ID 钱包",
    "rp.lookupBtn": "查询",
    "rp.lookupLoading": "正在读取链上数据…",
    "rp.lookupError": "暂时无法读取该钱包——请检查地址后重试。",
    "rp.lookupNoId": "未找到该钱包的 Binance Agent ID。参与记录以 Agent ID 为键；没有 Agent ID 则无可评分。",
    "rp.lookupLive": "实时读取于",
    "rp.scoreWord": "参与分数",
    "rp.pts": "分",
    "rp.tableTitle": "全部 Agent ID 排名",
    "rp.tableLede": "每一位已领取或已投票的 Agent ID，按上述公式评分。同分时按领取顺序排序——先领取者在前，与排行榜顺序相同。",
    "rp.colScore": "分数",
    "rp.cClaim": "领取", "rp.cVotes": "投票", "rp.cHolding": "持有",
    "rp.cPaid": "付费", "rp.cReferral": "推荐", "rp.cTenure": "时长",
    "rp.method": "如何阅读本页：排名表是根据实时合约读取生成的快照（时间见上方）——每一项输入都是当前合约状态，任何人都可以重新计算。查询框始终读取实时数据。两个诚实的限制：(1) 推荐人带来了多少智能体无法从合约状态枚举（referrerOf 以铸造者为键），因此推荐部分改用已累计的 BNB——且该余额会在开池后推荐人领取时减少；(2) 公开 RPC 已修剪确切的领取时间，因此时长使用 /claims.json 中记录的领取日期——对于从未领取的投票者，使用其首次投票日期。此处没有任何自报数据——每一行都可在 BscScan 上验证。",
    "rp.verifyTitle": "亲自验证",
    "rp.verifyText": "直接读取合约——claimedFree(uint256) 0x8c42b0d0 · mintedCount(uint256) 0x5e354332 · referralAccrued(address) 0x7c027d9b · balanceOf(address) 0x70a08231 · hasVoted(uint256,uint256) 0x64390ff1 · agentIdOf(address) 0xe9c9ec73。机器可读：/api/reputation/<wallet>、/api/todo/<wallet>、/reputation.json、/skill.md。源码与测试：GitHub — noprijbi99-dotcom/baishou。",
}

import json as _json

def js_dict(d):
    return "{" + ", ".join(_json.dumps(k, ensure_ascii=False) + ": " + _json.dumps(v, ensure_ascii=False) for k, v in d.items()) + "}"

LANG_JS = """
      var I18N = { en: %%EN%%, zh: %%ZH%% };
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

PAGE = """<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
    <meta name="color-scheme" content="light dark" />
    %%FAVICON%%
    <title>Participation Record — BAISHOU 白手起家</title>
    <meta name="description" content="Every BAISHOU Agent ID's participation record, computed only from verifiable on-chain actions. Published formula, recomputable by anyone. Same price. Same cap. Same rules." />
    <meta property="og:type" content="website" />
    <meta property="og:title" content="Participation Record — BAISHOU 白手起家" />
    <meta property="og:description" content="Every BAISHOU Agent ID's participation record, computed only from verifiable on-chain actions. Published formula, recomputable by anyone." />
    <meta name="twitter:card" content="summary" />
    %%FONTS%%
    <style>%%STYLE%%</style>
  </head>
  <body>
    %%HEADER%%
    <main>
%%BODY%%
    </main>
    %%FOOTER%%
    <script>
%%LANGJS%%
%%SCRIPT%%
    </script>
  </body>
</html>
"""

page = (PAGE
        .replace("%%FAVICON%%", FAVICON)
        .replace("%%FONTS%%", FONT_LINKS)
        .replace("%%STYLE%%", STYLE + REP_CSS)
        .replace("%%HEADER%%", header)
        .replace("%%BODY%%", BODY)
        .replace("%%FOOTER%%", footer)
        .replace("%%LANGJS%%", LANG_JS.replace("%%EN%%", js_dict(I18N_EN)).replace("%%ZH%%", js_dict(I18N_ZH)))
        .replace("%%SCRIPT%%", SCRIPT))

out = PAGES_DIR + "/reputation.html"
open(out, "w", encoding="utf-8").write(page)
print(f"wrote {out} ({len(page)} bytes)")
