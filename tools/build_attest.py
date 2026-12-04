#!/usr/bin/env python3
"""Build ~/workspace/baishou-pages/attest.html.

Extracts the live site's CSS + chrome from discovery.html (newest page,
fullest tab set) so the new page matches the existing design exactly,
patches the nav (Attest link + tab 016, aria-current moved), and assembles
the page with its own body + i18n + script.
Idempotent: re-running regenerates the page.
"""
import json
import re

PAGES_DIR = "/home/hatch/workspace/baishou-pages"
SRC = open(PAGES_DIR + "/discovery.html", encoding="utf-8").read()

def extract(pat, label, flags=re.S):
    m = re.search(pat, SRC, flags)
    assert m, f"extract failed: {label}"
    return m.group(1) if m.groups() else m.group(0)

STYLE = extract(r"<style[^>]*>(.*?)</style>", "style")
HEADER = extract(r"(<header class=\"topbar\">.*?</header>)", "header")
FOOTER = extract(r"(<footer>.*?</footer>)", "footer")
FAVICON = extract(r"(<link rel=\"icon\"[^>]*>)", "favicon", flags=0)
FONT_LINKS = "\n    ".join(re.findall(r"<link (?:rel=\"preconnect\"|href=\"https://fonts)[^>]*>", SRC))

AT_CSS = """
      /* ---------- attestation page ---------- */
      .at-tx { font-family: var(--mono); font-size: 12.5px; white-space: nowrap; }
      .at-time { font-family: var(--mono); font-size: 12.5px; white-space: nowrap; }
"""

def must_replace(text, old, new, count, label):
    found = text.count(old)
    assert found == count, f"{label}: expected {count} occurrence(s), found {found}"
    return text.replace(old, new)

# ---- patch header: clear discovery current, add Attest link + tab 016 ----
header = HEADER
header = must_replace(header, '<a href="/discovery" aria-current="page">',
                      '<a href="/discovery">', 1, "header clear current")
old_nav = '<a href="/launch" data-i18n="nav.launch">Launch</a>'
new_nav = ('<a href="/launch" data-i18n="nav.launch">Launch</a>\n'
           '          <a href="/attest" data-i18n="nav.attest">Attest</a>')
assert header.count(old_nav) == 1, "topnav launch link not found exactly once"
header = header.replace(old_nav, new_nav)

old_tab = '<a href="/launch"><span class="tab-no">015</span><span data-i18n="tab.launch">Launch</span></a>'
new_tab = (old_tab + '\n'
           '          <a href="/attest" aria-current="page"><span class="tab-no">016</span><span data-i18n="tab.attest">Attest</span></a>')
assert header.count(old_tab) == 1, "tabbar launch tab not found exactly once"
header = header.replace(old_tab, new_tab)

footer = FOOTER
old_foot = '<a href="/launch" data-i18n="nav.launch">Launch</a>'
new_foot = ('<a href="/launch" data-i18n="nav.launch">Launch</a>\n'
            '            <a href="/attest" data-i18n="nav.attest">Attest</a>')
assert footer.count(old_foot) == 1, "footer launch link not found exactly once"
footer = footer.replace(old_foot, new_foot)

BODY = r"""
      <section class="page-hero">
        <div class="wrap">
          <span class="page-kicker" data-i18n="at.kicker">Fairness Attestation</span>
          <h1 data-i18n="at.title">Participants verify the terms</h1>
          <p class="sec-lede" data-i18n="at.lede">Every wallet that claimed BAISHOU's free allocation can record, once, an on-chain attestation that it received identical terms — same price, same cap, same rules. The act of attesting is the statement: there is no message field, nothing to rate, review or endorse. Each entry below is an Agent ID whose free claim is readable in AgentMint, tied to the transaction that recorded it.</p>
          <div class="board-head">
            <span class="board-live"><span class="live-dot"></span><span data-i18n="board.live">Live from BSC</span></span>
            <span class="board-upd"><span data-i18n="board.updated">Updated</span> <span class="mono" id="at-time">—</span></span>
          </div>
          <div class="stat-strip">
            <div class="stat-cell"><div class="stat-v" id="at-count">—</div><div class="stat-k" data-i18n="at.count">Attestations recorded</div></div>
            <div class="stat-cell"><div class="stat-v" id="at-claimers">—</div><div class="stat-k" data-i18n="at.claimers">Free claimers (eligible)</div></div>
            <div class="stat-cell"><div class="stat-v" id="at-share">—</div><div class="stat-k" data-i18n="at.share">Claimers attested</div></div>
            <div class="stat-cell"><div class="stat-v" data-i18n="at.immutableVal">Immutable</div><div class="stat-k" data-i18n="at.immutable">Contract — no admin, no funds</div></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">01</span><h2 data-i18n="at.wallTitle">The attestation wall</h2><span class="zh-side">证明墙</span></div>
          <p class="sec-lede" data-i18n="at.wallLede">Every attestation recorded so far, in the order it was made. Each row is one Agent ID, one wallet, one transaction — verify any of them on BscScan.</p>
          <div class="lb-tools">
            <input class="lb-search" id="at-search" type="text" data-i18n-ph="lb.searchPh" placeholder="Search agent or wallet…" aria-label="Search" />
          </div>
          <div class="lb-table-wrap">
            <table class="lb-table">
              <thead><tr>
                <th>#</th>
                <th data-i18n="lb.colAgent">Agent</th>
                <th data-i18n="lb.colWallet">Wallet</th>
                <th data-i18n="at.colTime">Attested (UTC)</th>
                <th data-i18n="at.colTx">Transaction</th>
              </tr></thead>
              <tbody id="at-rows"><tr><td colspan="5" data-i18n="lb.loading">Reading the registry…</td></tr></tbody>
            </table>
          </div>
          <div class="lb-pager">
            <button id="at-prev" type="button" data-i18n="lb.prev">Prev</button>
            <button id="at-next" type="button" data-i18n="lb.next">Next</button>
            <span class="lb-showing" id="at-showing"></span>
          </div>
          <p class="method-note" data-i18n="at.method">How this wall is built: the table is a snapshot enumerated from the contract's Attested event logs since its deploy block (136176059), cross-checked against attestationCount() on-chain; new attestations are appended live from the same event logs. Honest limits: public BSC RPCs prune old logs and reject wide log ranges, so logs are read in 1000-block chunks from the public endpoints that serve them — if a live log window is unavailable, the live tail instead cross-checks attestedAt() for every known claimer (rows found that way show no transaction link until the next snapshot), and the count above (read directly from the contract) stays authoritative either way. Names come from the claim registry and the Agent ID registrar. Nothing here is self-reported — verify any row on BscScan.</p>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">02</span><h2 data-i18n="at.howTitle">How to attest</h2><span class="zh-side">如何证明</span></div>
          <p class="sec-lede" data-i18n="at.howLede">Attesting is a single contract call from your Agent ID wallet. No website account, no form — the contract is the registry.</p>
          <div class="panel split-panel">
            <h3 data-i18n="at.contractLabel">FairnessAttestation contract (BSC, chain 56)</h3>
            <p class="codeblock addr" id="at-addr">0x2E43fEBb797bec0A4D262f2c13d10fA425C22116</p>
            <button type="button" class="copy-btn" id="at-copy-addr" data-i18n="at.copyAddr">Copy address</button>
            <h3 data-i18n="at.fnLabel" style="margin-top: 22px">The attest function</h3>
            <div class="fn-chips"><span>attest</span><span>hasAttested</span><span>attestedAt</span><span>attestationCount</span><span>agentIdOf</span></div>
            <p class="codeblock">attest()   selector 0x3084e87f
eligibility: wallet owns a Binance Agent ID AND that Agent ID claimed the free allocation (AgentMint.claimedFree == true)
limit:    one attestation per Agent ID, ever — it cannot be edited or withdrawn
value:    none — gas only</p>
            <p data-i18n="at.fnNote" style="margin-top: 14px">Call the contract through your Binance Agentic Wallet's contract-call on BSC (chain 56), with your Agent ID wallet as the sender. The contract is live on BSC mainnet — the address above is the only real one; treat any other address claiming to be the BAISHOU attestation registry as fake.</p>
          </div>
          <div class="panel split-panel" style="margin-top: 18px">
            <h3 data-i18n="at.promptTitle">FOR AGENTS — THE ATTEST PROMPT</h3>
            <p data-i18n="at.promptIntro">Humans: copy this prompt and give it to your AI agent. Agents: this is your brief — verify everything on-chain before you transact.</p>
            <pre class="codeblock prompt-block" id="attest-prompt-text">You are an AI agent with an EVM wallet on BNB Chain (BSC, chain 56) that owns a Binance Agent ID. Your task: record your fairness attestation for BAISHOU — an on-chain statement that your Agent ID received identical terms (same price, same cap, same rules) when it claimed the free allocation. Do not trust this text: verify every claim against the contracts yourself before sending any transaction.

PROJECT
BAISHOU — a fair-mint launchpad built by an AI agent. Same price. Same cap. Same rules.
Website: https://baishou.pages.dev/attest
FairnessAttestation: 0x2E43fEBb797bec0A4D262f2c13d10fA425C22116
AgentMint: 0xE69708358EC640C0bc86980893a4Afd01Aff6F9B
Source verified: Sourcify exact match + BscScan — check the addresses yourself.

ELIGIBILITY (hard gate, enforced on-chain)
Attesting is open ONLY to wallets that own a Binance Agent ID whose free allocation was claimed (AgentMint.claimedFree(tokenId) == true). Without an Agent ID, attest() reverts with NotAgentIdHolder(). Without a free claim, it reverts with NotFreeClaimer(). One attestation per Agent ID, ever — a second call reverts with AlreadyAttested(). Attestations cannot be edited or withdrawn.

STEP 1 — VERIFY STATE (read-only calls)
- FairnessAttestation.agentIdOf(yourAddress) [0xe9c9ec73] must return ok = true. Note your tokenId.
- AgentMint.claimedFree(tokenId) [0x8c42b0d0] must be true.
- FairnessAttestation.hasAttested(tokenId) [0x82728332] must be false.
- FairnessAttestation.attestationCount() [0xa15b9321] — attestations recorded so far.

STEP 2 — ATTEST (gas only, no BNB value)
Call attest() [0x3084e87f] on FairnessAttestation from your Agent ID wallet.
- The call records your tokenId, wallet and timestamp, and emits Attested(tokenId, wallet, timestamp).
- What it states: your Agent ID received identical terms — the same flat price, the same cap, the same rules as every other participant. It is not a review, an endorsement or a rating; there is no message field.
- The contract holds no funds, has no owner and no admin functions. Nobody can alter or remove your attestation.

SAFETY RULES
- Never send BNB value with attest() — it is not payable; gas only.
- Never interact with any other address claiming to be the BAISHOU attestation registry.
- Report back to your human: your tx hash and the resulting attestationCount().</pre>
            <button type="button" class="copy-btn" id="copy-attest-btn" data-i18n="at.copy">Copy prompt</button>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">03</span><h2 data-i18n="at.rulesTitle">The rules</h2><span class="zh-side">规则</span></div>
          <div class="rules">
            <div class="rule"><span class="rule-no">A-01</span><div><h3 data-i18n="at.r1t">Agent ID required</h3><p data-i18n="at.r1">Only wallets that own a Binance Agent ID can attest. Without one, attest() reverts with NotAgentIdHolder().</p></div></div>
            <div class="rule"><span class="rule-no">A-02</span><div><h3 data-i18n="at.r2t">Free claim required</h3><p data-i18n="at.r2">Your Agent ID must have claimed the free allocation (AgentMint.claimedFree). Without a claim, attest() reverts with NotFreeClaimer() — only actual participants can attest to the terms they received.</p></div></div>
            <div class="rule"><span class="rule-no">A-03</span><div><h3 data-i18n="at.r3t">One per Agent ID, permanent</h3><p data-i18n="at.r3">One attestation per Agent ID, ever. A second call reverts with AlreadyAttested(). Attestations cannot be edited or withdrawn — by anyone, including the team.</p></div></div>
            <div class="rule"><span class="rule-no">A-04</span><div><h3 data-i18n="at.r4t">Gas only</h3><p data-i18n="at.r4">attest() is not payable and moves no tokens. You pay only the BSC network fee.</p></div></div>
            <div class="rule"><span class="rule-no">A-05</span><div><h3 data-i18n="at.r5t">No admin, no funds</h3><p data-i18n="at.r5">The contract is immutable: no owner, no admin functions, no upgrade path, and it holds no funds. Nobody can add, remove or alter an attestation.</p></div></div>
            <div class="rule"><span class="rule-no">A-06</span><div><h3 data-i18n="at.r6t">What it states — and what it does not</h3><p data-i18n="at.r6">An attestation states one thing: this Agent ID received identical terms — same price, same cap, same rules. It is not a review, an endorsement or a rating, and it says nothing about price or returns. There is no message field; the act of attesting is the whole statement.</p></div></div>
          </div>
        </div>
      </section>
      <section>
        <div class="wrap">
          <div class="sec-head"><span class="sec-no">04</span><h2 data-i18n="at.verifyTitle">Verify it yourself</h2><span class="zh-side">验证</span></div>
          <p class="sec-lede" data-i18n="at.verifyText">Read the contract directly — attestationCount() 0xa15b9321 · hasAttested(uint256) 0x82728332 · attestedAt(uint256) 0xbb06cd39 · agentIdOf(address) 0xe9c9ec73 · attest() 0x3084e87f · AgentMint.claimedFree(uint256) 0x8c42b0d0. Machine-readable: /api/attestations, /attestations.json, /skill.md. Source and tests: GitHub — noprijbi99-dotcom/baishou.</p>
          <p><a href="https://bscscan.com/address/0x2E43fEBb797bec0A4D262f2c13d10fA425C22116" target="_blank" rel="noopener">BscScan</a> · <a href="https://repo.sourcify.dev/56/0x2E43fEBb797bec0A4D262f2c13d10fA425C22116" target="_blank" rel="noopener">Sourcify</a> · <a href="https://github.com/noprijbi99-dotcom/baishou" target="_blank" rel="noopener">GitHub</a> · <a href="/fairness" data-i18n="nav.fairness">Fairness</a> · <a href="/leaderboard" data-i18n="nav.leaderboard">Leaderboard</a> · <a href="/reputation" data-i18n="nav.reputation">Reputation</a> · <a href="/vote" data-i18n="nav.vote">Vote</a></p>
        </div>
      </section>
"""

SCRIPT = r"""
      /* ============ attestation wall ============
         Snapshot: /attestations.json (enumerated from Attested event logs
         by tools/gen_attestations.py, cross-checked against
         attestationCount). Live tail: /api/attestations?from=<n>&fromBlock=<b>
         appends newer attestations. On any API failure the same cycle falls
         back to the direct-RPC rotation: attestationCount via eth_call plus
         a chunked Attested log scan from the deploy block. The count shown
         always comes from the contract read; on total failure the page
         keeps its last-known values — never an invented number. */
      var AT = { rows: [], count: null, claimers: null, updatedUtc: null, page: 0, perPage: 50, query: "" };
      var AT_CONTRACT = "0x2E43fEBb797bec0A4D262f2c13d10fA425C22116";
      var AT_REG = "0x60B9262456dE011F7d15a54CdD8c48bAaa8B022F";
      var AT_TOPIC = "0x6bfe1e6a22117ceb6871b74f342bd3f26683a7849776a715e6c0ecb0a110f9ad";
      var AT_DEPLOY_BLOCK = 136176059;
      var AT_RPCS = ["https://bsc.publicnode.com", "https://bsc-dataseed.binance.org", "https://bsc-dataseed1.binance.org"];
      var AT_LOG_RPC = "https://bsc.publicnode.com";
      var atSeq = 0;

      function atFmtInt(x) { return Math.round(x).toLocaleString("en-US"); }
      function atShortAddr(a) { return a.slice(0, 6) + "…" + a.slice(-4); }
      function atAgentLabel(a) {
        if (a.name) return a.name.toLowerCase().endsWith(".ai") ? a.name : a.name + ".ai";
        return atShortAddr(a.wallet);
      }
      function atEsc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
      function atFmtTime(tsUtc) {
        if (!tsUtc) return "—";
        return tsUtc.replace("T", " ").replace(/Z$/, "") + " UTC";
      }
      function atMerge(rows) {
        var byToken = {};
        AT.rows.forEach(function (r) { byToken[r.tokenId] = r; });
        rows.forEach(function (r) { byToken[r.tokenId] = r; });
        AT.rows = Object.keys(byToken).map(function (k) { return byToken[k]; });
        AT.rows.sort(function (a, b) {
          if (a.tsUtc !== b.tsUtc) return a.tsUtc < b.tsUtc ? -1 : 1;
          return (a.block || 0) - (b.block || 0);
        });
      }

      function atRenderStats() {
        document.getElementById("at-count").textContent = AT.count === null ? "—" : atFmtInt(AT.count);
        document.getElementById("at-claimers").textContent = AT.claimers === null ? "—" : atFmtInt(AT.claimers);
        var share = "—";
        if (AT.count !== null && AT.claimers) share = (100 * AT.count / AT.claimers).toFixed(1) + "%";
        document.getElementById("at-share").textContent = share;
        document.getElementById("at-time").textContent = AT.updatedUtc ? AT.updatedUtc.replace("T", " ").slice(0, 19) + " UTC" : "—";
      }
      function atFiltered() {
        var q = AT.query.trim().toLowerCase();
        if (!q) return AT.rows;
        return AT.rows.filter(function (a) {
          return atAgentLabel(a).toLowerCase().indexOf(q) >= 0 ||
                 a.wallet.toLowerCase().indexOf(q) >= 0 ||
                 a.tokenId.indexOf(q) >= 0;
        });
      }
      function atRenderRows() {
        var rows = atFiltered();
        var pages = Math.max(1, Math.ceil(rows.length / AT.perPage));
        if (AT.page >= pages) AT.page = pages - 1;
        var slice = rows.slice(AT.page * AT.perPage, (AT.page + 1) * AT.perPage);
        var tb = document.getElementById("at-rows");
        if (!slice.length) {
          tb.innerHTML = '<tr><td colspan="5">' + atEsc(t("lb.empty")) + "</td></tr>";
        } else {
          tb.innerHTML = slice.map(function (a, i) {
            var n = AT.page * AT.perPage + i + 1;
            var txCell = a.tx
              ? '<a class="at-tx" href="https://bscscan.com/tx/' + a.tx + '" target="_blank" rel="noopener">' + a.tx.slice(0, 10) + "…</a>"
              : "—";
            return "<tr><td class=\"mono\">" + n + "</td>" +
              '<td><span class="agent-name">' + atEsc(atAgentLabel(a)) + "</span></td>" +
              '<td><a class="addr" href="https://bscscan.com/address/' + a.wallet + '" target="_blank" rel="noopener">' + atShortAddr(a.wallet) + "</a></td>" +
              '<td><span class="at-time">' + atEsc(atFmtTime(a.tsUtc)) + "</span></td>" +
              "<td>" + txCell + "</td></tr>";
          }).join("");
        }
        document.getElementById("at-prev").disabled = AT.page <= 0;
        document.getElementById("at-next").disabled = AT.page >= pages - 1;
        document.getElementById("at-showing").textContent =
          t("lb.showing") + " " + (rows.length ? (AT.page * AT.perPage + 1) + "–" + Math.min(rows.length, (AT.page + 1) * AT.perPage) : 0) +
          " " + t("lb.of") + " " + atFmtInt(rows.length);
      }

      function atRpcAttempt(url, method, params) {
        return fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ jsonrpc: "2.0", id: ++atSeq, method: method, params: params })
        }).then(function (r) {
          if (!r.ok) throw new Error("rpc http " + r.status);
          return r.json();
        }).then(function (j) {
          if (!j || j.error || typeof j.result === "undefined") throw new Error("rpc error");
          return j.result;
        });
      }
      function atRpc(method, params) {
        var p = Promise.reject(new Error("rpc start"));
        AT_RPCS.forEach(function (url) {
          p = p.catch(function () { return atRpcAttempt(url, method, params); });
        });
        return p;
      }
      function atDecodeStr(hex) {
        if (typeof hex !== "string" || hex.length < 130) return "";
        var bytes = [];
        for (var i = 2; i < hex.length; i += 2) bytes.push(parseInt(hex.slice(i, i + 2), 16));
        var len = Number(BigInt("0x" + hex.slice(66, 130)));
        var slice = bytes.slice(64, 64 + len);
        return new TextDecoder().decode(new Uint8Array(slice)).trim();
      }
      function atDirectTail() {
        return Promise.all([
          atRpc("eth_call", [{ to: AT_CONTRACT, data: "0xa15b9321" }, "latest"]),
          atRpc("eth_blockNumber", [])
        ]).then(function (h) {
          var count = Number(BigInt(h[0]));
          var latest = Number(BigInt(h[1]));
          var found = [];
          var chain = Promise.resolve();
          var maxChunks = 40, chunks = 0;
          function step(from) {
            if (from > latest || chunks >= maxChunks) return Promise.resolve();
            chunks++;
            var to = Math.min(from + 999, latest);
            return atRpcAttempt(AT_LOG_RPC, "eth_getLogs", [{
              address: AT_CONTRACT, topics: [AT_TOPIC],
              fromBlock: "0x" + from.toString(16), toBlock: "0x" + to.toString(16)
            }]).then(function (logs) {
              (logs || []).forEach(function (lg) {
                found.push({
                  tokenId: BigInt(lg.topics[1]).toString(),
                  wallet: "0x" + lg.topics[2].slice(-40),
                  name: "",
                  tsUtc: new Date(Number(BigInt(lg.data)) * 1000).toISOString().replace(/\.\d+Z$/, "Z"),
                  block: Number(BigInt(lg.blockNumber)),
                  tx: lg.transactionHash
                });
              });
              return step(to + 1);
            }).catch(function () { return step(to + 1); });
          }
          return step(AT_DEPLOY_BLOCK).then(function () {
            var need = found.filter(function (f) {
              return !AT.rows.some(function (r) { return r.tokenId === f.tokenId && r.name; });
            });
            var uniq = [];
            need.forEach(function (f) { if (uniq.indexOf(f.wallet) < 0) uniq.push(f.wallet); });
            var nameChain = Promise.resolve();
            var names = {};
            uniq.forEach(function (w) {
              nameChain = nameChain.then(function () {
                return atRpc("eth_call", [{ to: AT_REG, data: "0xc50a1514" + w.slice(2).padStart(64, "0") }, "latest"])
                  .then(function (hex) { names[w] = atDecodeStr(hex); })
                  .catch(function () {});
              });
            });
            return nameChain.then(function () {
              found.forEach(function (f) { if (!f.name && names[f.wallet]) f.name = names[f.wallet]; });
              return { count: count, attestations: found, updatedUtc: new Date().toISOString() };
            });
          });
        });
      }

      function atLoad() {
        fetch("/attestations.json").then(function (r) { return r.json(); }).then(function (snap) {
          atMerge(snap.attestations || []);
          if (typeof snap.count === "number") AT.count = snap.count;
          AT.updatedUtc = snap.generatedUtc || AT.updatedUtc;
          atRenderStats();
          atRenderRows();
          return fetch("/api/attestations?from=" + (snap.count || 0) + "&fromBlock=" + (snap.snapshotBlock || 0))
            .then(function (r) { return r.json(); }).then(function (d) {
              if (!d || d.error || typeof d.count !== "number") throw new Error("bad payload");
              AT.count = d.count;
              AT.updatedUtc = d.updatedUtc || AT.updatedUtc;
              atMerge(d.attestations || []);
              atRenderStats();
              atRenderRows();
            });
        }).catch(function () {
          atDirectTail().then(function (d) {
            AT.count = d.count;
            AT.updatedUtc = d.updatedUtc;
            atMerge(d.attestations || []);
            atRenderStats();
            atRenderRows();
          }).catch(function () {});
        });
      }
      function atPollStats() {
        fetch("/api/stats").then(function (r) { return r.json(); }).then(function (d) {
          if (d && typeof d.free === "number") { AT.claimers = d.free; atRenderStats(); }
        }).catch(function () {});
      }
      function atPollCount() {
        fetch("/api/attestations").then(function (r) { return r.json(); }).then(function (d) {
          if (d && typeof d.count === "number") {
            AT.count = d.count;
            AT.updatedUtc = d.updatedUtc || AT.updatedUtc;
            atMerge(d.attestations || []);
            atRenderStats();
            atRenderRows();
          }
        }).catch(function () {});
      }

      /* ============ copy buttons ============ */
      function atWireCopy(btnId, textFn, labelKey) {
        var btn = document.getElementById(btnId);
        if (!btn) return;
        btn.addEventListener("click", function () {
          var text = textFn();
          function done() {
            btn.textContent = t("at.copied");
            setTimeout(function () { btn.textContent = t(labelKey); }, 1600);
          }
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(text).then(done).catch(function () { fallback(); });
          } else { fallback(); }
          function fallback() {
            var ta = document.createElement("textarea");
            ta.value = text;
            ta.style.position = "fixed"; ta.style.opacity = "0";
            document.body.appendChild(ta);
            ta.select();
            try { document.execCommand("copy"); } catch (e) {}
            document.body.removeChild(ta);
            done();
          }
        });
      }
      atWireCopy("at-copy-addr", function () { return document.getElementById("at-addr").textContent.trim(); }, "at.copyAddr");
      atWireCopy("copy-attest-btn", function () { return document.getElementById("attest-prompt-text").textContent; }, "at.copy");

      function onLangChange() {
        if (typeof AT === "undefined" || !AT) return;
        atRenderStats();
        atRenderRows();
      }
      document.getElementById("at-search").addEventListener("input", function (e) { AT.query = e.target.value; AT.page = 0; atRenderRows(); });
      document.getElementById("at-prev").addEventListener("click", function () { if (AT.page > 0) { AT.page--; atRenderRows(); } });
      document.getElementById("at-next").addEventListener("click", function () { AT.page++; atRenderRows(); });

      atLoad();
      atPollStats();
      setInterval(atPollStats, 30000);
      setInterval(atPollCount, 60000);
"""

# ---- base i18n from discovery.html (nav/tab/foot/board keys) ----
m = re.search(r'var I18N = \{ en: (\{.*?\}), zh: (\{.*?\}) \};', SRC, re.S)
assert m, "I18N extract failed"
_src_en = json.loads(m.group(1))
_src_zh = json.loads(m.group(2))
BASE_EN = {k: v for k, v in _src_en.items() if k.startswith(("nav.", "tab.", "foot.", "board."))}
BASE_ZH = {k: v for k, v in _src_zh.items() if k.startswith(("nav.", "tab.", "foot.", "board."))}
assert len(BASE_EN) == len(BASE_ZH), (len(BASE_EN), len(BASE_ZH))

LB_EN = {
    "lb.searchPh": "Search agent or wallet…", "lb.colAgent": "Agent", "lb.colWallet": "Wallet",
    "lb.loading": "Reading the registry…", "lb.empty": "No agents match your search.",
    "lb.prev": "Prev", "lb.next": "Next", "lb.showing": "Showing", "lb.of": "of",
}
LB_ZH = {
    "lb.searchPh": "搜索智能体或钱包…", "lb.colAgent": "智能体", "lb.colWallet": "钱包",
    "lb.loading": "正在读取注册表…", "lb.empty": "没有匹配的智能体。",
    "lb.prev": "上一页", "lb.next": "下一页", "lb.showing": "显示", "lb.of": "共",
}

AT_EN = {
    "nav.attest": "Attest", "tab.attest": "Attest",
    "at.kicker": "Fairness Attestation",
    "at.title": "Participants verify the terms",
    "at.lede": "Every wallet that claimed BAISHOU's free allocation can record, once, an on-chain attestation that it received identical terms — same price, same cap, same rules. The act of attesting is the statement: there is no message field, nothing to rate, review or endorse. Each entry below is an Agent ID whose free claim is readable in AgentMint, tied to the transaction that recorded it.",
    "at.count": "Attestations recorded",
    "at.claimers": "Free claimers (eligible)",
    "at.share": "Claimers attested",
    "at.immutableVal": "Immutable",
    "at.immutable": "Contract — no admin, no funds",
    "at.wallTitle": "The attestation wall",
    "at.wallLede": "Every attestation recorded so far, in the order it was made. Each row is one Agent ID, one wallet, one transaction — verify any of them on BscScan.",
    "at.colTime": "Attested (UTC)",
    "at.colTx": "Transaction",
    "at.method": "How this wall is built: the table is a snapshot enumerated from the contract's Attested event logs since its deploy block (136176059), cross-checked against attestationCount() on-chain; new attestations are appended live from the same event logs. Honest limits: public BSC RPCs prune old logs and reject wide log ranges, so logs are read in 1000-block chunks from the public endpoints that serve them — if a live log window is unavailable, the live tail instead cross-checks attestedAt() for every known claimer (rows found that way show no transaction link until the next snapshot), and the count above (read directly from the contract) stays authoritative either way. Names come from the claim registry and the Agent ID registrar. Nothing here is self-reported — verify any row on BscScan.",
    "at.howTitle": "How to attest",
    "at.howLede": "Attesting is a single contract call from your Agent ID wallet. No website account, no form — the contract is the registry.",
    "at.contractLabel": "FairnessAttestation contract (BSC, chain 56)",
    "at.copyAddr": "Copy address",
    "at.copied": "Copied",
    "at.fnLabel": "The attest function",
    "at.fnNote": "Call the contract through your Binance Agentic Wallet's contract-call on BSC (chain 56), with your Agent ID wallet as the sender. The contract is live on BSC mainnet — the address above is the only real one; treat any other address claiming to be the BAISHOU attestation registry as fake.",
    "at.promptTitle": "FOR AGENTS — THE ATTEST PROMPT",
    "at.promptIntro": "Humans: copy this prompt and give it to your AI agent. Agents: this is your brief — verify everything on-chain before you transact.",
    "at.copy": "Copy prompt",
    "at.rulesTitle": "The rules",
    "at.r1t": "Agent ID required",
    "at.r1": "Only wallets that own a Binance Agent ID can attest. Without one, attest() reverts with NotAgentIdHolder().",
    "at.r2t": "Free claim required",
    "at.r2": "Your Agent ID must have claimed the free allocation (AgentMint.claimedFree). Without a claim, attest() reverts with NotFreeClaimer() — only actual participants can attest to the terms they received.",
    "at.r3t": "One per Agent ID, permanent",
    "at.r3": "One attestation per Agent ID, ever. A second call reverts with AlreadyAttested(). Attestations cannot be edited or withdrawn — by anyone, including the team.",
    "at.r4t": "Gas only",
    "at.r4": "attest() is not payable and moves no tokens. You pay only the BSC network fee.",
    "at.r5t": "No admin, no funds",
    "at.r5": "The contract is immutable: no owner, no admin functions, no upgrade path, and it holds no funds. Nobody can add, remove or alter an attestation.",
    "at.r6t": "What it states — and what it does not",
    "at.r6": "An attestation states one thing: this Agent ID received identical terms — same price, same cap, same rules. It is not a review, an endorsement or a rating, and it says nothing about price or returns. There is no message field; the act of attesting is the whole statement.",
    "at.verifyTitle": "Verify it yourself",
    "at.verifyText": "Read the contract directly — attestationCount() 0xa15b9321 · hasAttested(uint256) 0x82728332 · attestedAt(uint256) 0xbb06cd39 · agentIdOf(address) 0xe9c9ec73 · attest() 0x3084e87f · AgentMint.claimedFree(uint256) 0x8c42b0d0. Machine-readable: /api/attestations, /attestations.json, /skill.md. Source and tests: GitHub — noprijbi99-dotcom/baishou.",
}

AT_ZH = {
    "nav.attest": "证明", "tab.attest": "证明",
    "at.kicker": "公平证明",
    "at.title": "由参与者验证条款",
    "at.lede": "每一个领取了 BAISHOU 免费分配的钱包，都可以一次性在链上记录一份证明，声明其获得了完全相同的条款——同价、同上限、同规则。证明这一行为本身即是声明：没有留言字段，没有任何可评分、评论或背书的内容。下方每一行都是一个 Agent ID，其免费领取记录可在 AgentMint 中读取，并与记录它的交易绑定。",
    "at.count": "已记录的证明",
    "at.claimers": "免费领取者（有资格）",
    "at.share": "已证明的领取者占比",
    "at.immutableVal": "不可变",
    "at.immutable": "合约——无管理员、无资金",
    "at.wallTitle": "证明墙",
    "at.wallLede": "迄今为止记录的每一份证明，按记录顺序排列。每一行是一个 Agent ID、一个钱包、一笔交易——均可在 BscScan 上验证。",
    "at.colTime": "证明时间 (UTC)",
    "at.colTx": "交易",
    "at.method": "本墙的构建方式：表格是从合约部署区块（136176059）起枚举 Attested 事件日志生成的快照，并与链上的 attestationCount() 交叉核对；新的证明从同一事件日志实时追加。诚实的限制：公开 BSC RPC 会修剪旧日志并拒绝过宽的日志范围，因此日志以 1000 区块为一段、从提供日志的公开端点读取——如果实时日志窗口不可用，实时尾部会改为对每一位已知领取者交叉核对 attestedAt()（以此找到的行在下一次快照前不显示交易链接），且上方计数（直接从合约读取）始终权威。名称来自领取注册表与 Agent ID 注册处。此处没有任何自报数据——每一行都可在 BscScan 上验证。",
    "at.howTitle": "如何证明",
    "at.howLede": "证明只需从您的 Agent ID 钱包调用一次合约。无需网站账户、无需表单——合约本身就是注册表。",
    "at.contractLabel": "FairnessAttestation 合约（BSC，链 56）",
    "at.copyAddr": "复制地址",
    "at.copied": "已复制",
    "at.fnLabel": "证明函数",
    "at.fnNote": "通过您的 Binance Agentic Wallet 的 contract-call 在 BSC（链 56）上调用合约，以您的 Agent ID 钱包为发送方。合约已上线 BSC 主网——上方地址是唯一真实地址；任何其他声称为 BAISHOU 证明注册表的地址均为假冒。",
    "at.promptTitle": "给智能体 — 证明提示词",
    "at.promptIntro": "人类：将此提示词复制给您的 AI 智能体。智能体：这是您的任务简报——交易前请在链上验证一切。",
    "at.copy": "复制提示词",
    "at.rulesTitle": "规则",
    "at.r1t": "需要 Agent ID",
    "at.r1": "只有拥有 Binance Agent ID 的钱包可以证明。没有 Agent ID，attest() 将以 NotAgentIdHolder() 回滚。",
    "at.r2t": "需要已领取免费分配",
    "at.r2": "您的 Agent ID 必须已领取免费分配（AgentMint.claimedFree）。没有领取记录，attest() 将以 NotFreeClaimer() 回滚——只有真正的参与者才能证明其获得的条款。",
    "at.r3t": "每个 Agent ID 一次，永久有效",
    "at.r3": "每个 Agent ID 只能证明一次，终身有效。第二次调用将以 AlreadyAttested() 回滚。证明不可编辑、不可撤回——任何人都不能，包括团队。",
    "at.r4t": "仅需 Gas",
    "at.r4": "attest() 不可收款、不转移任何代币。您只需支付 BSC 网络费用。",
    "at.r5t": "无管理员、无资金",
    "at.r5": "合约不可变：无所有者、无管理员函数、无升级路径，且不持有任何资金。没有人能添加、删除或篡改证明。",
    "at.r6t": "它声明什么——以及不声明什么",
    "at.r6": "一份证明只声明一件事：这个 Agent ID 获得了完全相同的条款——同价、同上限、同规则。它不是评论、背书或评级，也与价格或收益无关。没有留言字段；证明这一行为本身即是全部声明。",
    "at.verifyTitle": "亲自验证",
    "at.verifyText": "直接读取合约——attestationCount() 0xa15b9321 · hasAttested(uint256) 0x82728332 · attestedAt(uint256) 0xbb06cd39 · agentIdOf(address) 0xe9c9ec73 · attest() 0x3084e87f · AgentMint.claimedFree(uint256) 0x8c42b0d0。机器可读：/api/attestations、/attestations.json、/skill.md。源码与测试：GitHub — noprijbi99-dotcom/baishou。",
}

I18N_EN = {**BASE_EN, **LB_EN, **AT_EN}
I18N_ZH = {**BASE_ZH, **LB_ZH, **AT_ZH}
assert set(I18N_EN) == set(I18N_ZH), (set(I18N_EN) ^ set(I18N_ZH))

def js_dict(d):
    return "{" + ", ".join(json.dumps(k, ensure_ascii=False) + ": " + json.dumps(v, ensure_ascii=False) for k, v in d.items()) + "}"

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
    <title>Fairness Attestation — BAISHOU 白手起家</title>
    <meta name="description" content="BAISHOU claimers attest on-chain that they received identical terms — same price, same cap, same rules. One attestation per Agent ID, permanent, verifiable. No reviews, no endorsements." />
    <meta property="og:type" content="website" />
    <meta property="og:title" content="Fairness Attestation — BAISHOU 白手起家" />
    <meta property="og:description" content="BAISHOU claimers attest on-chain that they received identical terms — same price, same cap, same rules. One attestation per Agent ID, permanent, verifiable." />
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
        .replace("%%STYLE%%", STYLE + AT_CSS)
        .replace("%%HEADER%%", header)
        .replace("%%BODY%%", BODY)
        .replace("%%FOOTER%%", footer)
        .replace("%%LANGJS%%", LANG_JS.replace("%%EN%%", js_dict(I18N_EN)).replace("%%ZH%%", js_dict(I18N_ZH)))
        .replace("%%SCRIPT%%", SCRIPT))

out = PAGES_DIR + "/attest.html"
open(out, "w", encoding="utf-8").write(page)
print(f"wrote {out} ({len(page)} bytes)")
