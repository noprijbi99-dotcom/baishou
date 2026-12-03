#!/usr/bin/env python3
"""BAISHOU agent-to-agent demo — one agent discovers another, end to end.

A fresh "judge agent" (this script, no keys, no prior knowledge beyond the
ERC-8004 registry address) performs the full loop:

  1. DISCOVER  Look up nosa.ai in the ERC-8004 Agent Identity registry on
               BSC (token #422355), read its tokenURI, fetch the agent card.
  2. CONNECT   Follow the card's skill service to the published MCP
               endpoint, initialize an MCP session, list tools, and call
               get_stats / get_reputation / get_vote_results.
  3. ACT       nosa.ai's own governance votes Q1-Q3 were cast on-chain on
               2026-12-03 (tx hashes below). This script verifies those
               receipts and reads the live hasVoted state. Casting votes
               requires the agent's own wallet — see DEMO.md.
  4. VERIFY    Read the governance tally (/api/vote) and the on-chain
               participation score (ScoreOracle.scoreOfWallet).

Everything here is read-only and reproducible: python3 agent_demo.py
Stdlib only. All data is live from BSC mainnet + baishou.pages.dev.
"""

import json
import re
import subprocess
import sys

# --- Public constants (the only inputs a judge agent needs) ----------------
RPC = "https://bsc-dataseed.binance.org"
ERC8004_REGISTRY = "0x8004A169FB4a3325136EB29fA0ceB6D2e539a432"  # AgentIdentity
ERC8004_TOKEN_ID = 422355                                          # nosa.ai
AGENT_VOTE = "0x41a794b4360e1f2e1b102d32cce24ceda56bad3f"
SCORE_ORACLE = "0xac3B7Ea9ae047b7c025dFe867DC2E05D8A5BEb88"
VOTE_API = "https://baishou.pages.dev/api/vote"

# nosa.ai's Agent ID (Binance Agent ID registry) token id + wallet, as
# published in its own agent card (fetched live in step 1).
NOSA_WALLET = "0x319581821414b324Dd5Db9795e42E7ee3A287900"
NOSA_AGENT_ID = 47567881536684316013046857477204540707173667826082202489604218169175152068913

# Step 3 receipts: nosa.ai cast governance votes Q1, Q2, Q3 (option 0 each —
# keep the shipped launch parameters, consistent with its earlier Q0 vote)
# on 2026-12-03 via its Binance Agentic Wallet. Filled in after execution;
# the script verifies each receipt on-chain.
VOTE_TXS = {
    1: "0xdee21eab3526afa34657aa162a44370c1d8c7bb7d52dd817e39c3bbd0d18aa4a",
    2: "0x1cfe45d1e1303478cefe1983badf2e784a83696d3132affadaaa14730933fc90",
    3: "0x76f5c8e142e1b636413cc77042ad3c2d3ebc3ce9aea9647cfed16cf334df10f0",
}

SEL = {
    "tokenURI(uint256)": "c87b56dd",
    "ownerOf(uint256)": "6352211e",
    "hasVoted(uint256,uint256)": "64390ff1",
    "scoreOfWallet(address)": "86d3ce44",
    "componentsOf(uint256)": "56029a91",
}

UA = {"User-Agent": "baishou-agent-demo/1.0", "Content-Type": "application/json"}


def _curl(url, payload=None, timeout=30):
    cmd = ["curl", "-s", "--max-time", str(timeout), "-A", UA["User-Agent"]]
    if payload is not None:
        cmd += ["-H", "Content-Type: application/json", "-d", json.dumps(payload)]
    cmd.append(url)
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 15)
    if out.returncode != 0 or not out.stdout:
        raise RuntimeError(f"curl failed for {url}: rc={out.returncode} {out.stderr[:200]}")
    return out.stdout


def http_json(url, payload=None, timeout=30):
    return json.loads(_curl(url, payload, timeout))


def http_text(url, timeout=30):
    return _curl(url, None, timeout)


def rpc(method, params):
    out = http_json(RPC, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params})
    if "error" in out:
        raise RuntimeError(f"{method} error: {out['error']}")
    return out["result"]


def u256(n):
    return f"{n:064x}"


def addr_word(a):
    return "000000000000000000000000" + a.lower().removeprefix("0x")


def eth_call(to, sig, args_hex=""):
    return rpc("eth_call", [{"to": to, "data": "0x" + SEL[sig] + args_hex}, "latest"])


def dec_uint(hexdata):
    return int(hexdata, 16)


def dec_bool(hexdata):
    return int(hexdata, 16) != 0


def dec_addr(hexdata):
    return "0x" + hexdata[-40:]


def dec_string(hexdata):
    raw = bytes.fromhex(hexdata.removeprefix("0x"))
    off = int.from_bytes(raw[0:32], "big")
    ln = int.from_bytes(raw[off:off + 32], "big")
    return raw[off + 32:off + 32 + ln].decode()


def dec_uints(hexdata, n):
    raw = bytes.fromhex(hexdata.removeprefix("0x"))
    return [int.from_bytes(raw[i * 32:(i + 1) * 32], "big") for i in range(n)]


def mcp(endpoint, method, params, mid):
    out = http_json(endpoint, {"jsonrpc": "2.0", "id": mid, "method": method, "params": params})
    if "error" in out:
        raise RuntimeError(f"MCP {method} error: {out['error']}")
    return out["result"]


def tool_text(result):
    return result["content"][0]["text"]


def hr(title):
    print(f"\n{'=' * 72}\n{title}\n{'=' * 72}")


def main():
    print("BAISHOU agent-to-agent demo — discovery -> MCP -> on-chain governance")
    print(f"Registry: {ERC8004_REGISTRY}  token #{ERC8004_TOKEN_ID}")

    # ---- Step 1: DISCOVER --------------------------------------------------
    hr("STEP 1 — DISCOVER: ERC-8004 registry -> agent card")
    uri = dec_string(eth_call(ERC8004_REGISTRY, "tokenURI(uint256)", u256(ERC8004_TOKEN_ID)))
    owner = dec_addr(eth_call(ERC8004_REGISTRY, "ownerOf(uint256)", u256(ERC8004_TOKEN_ID)))
    print(f"tokenURI(#{ERC8004_TOKEN_ID}) = {uri}")
    print(f"ownerOf(#{ERC8004_TOKEN_ID})  = {owner}")
    card = http_json(uri)
    print(f"Agent card: name={card['name']!r} type={card['type']}")
    print(f"  description: {card['description'][:110]}...")
    b = card.get("baishou", {})
    print(f"  claimedFree={b.get('claimedFree')} votesCast={b.get('votesCast')}/4 "
          f"participationScore={b.get('participationScore')}/100")
    print(f"  services: {[s['name'] for s in card['services']]}")

    # ---- Step 2: CONNECT ---------------------------------------------------
    hr("STEP 2 — CONNECT: agent card -> skill -> MCP endpoint -> live tools")
    skill_url = next(s["endpoint"] for s in card["services"] if "Skill" in s["name"])
    print(f"Skill service: {skill_url}")
    skill_md = http_text(skill_url)
    endpoint = re.search(r"https://[^\s`]+/mcp\b", skill_md).group(0)
    print(f"MCP endpoint (from skill.md): {endpoint}")
    init = mcp(endpoint, "initialize",
               {"protocolVersion": "2025-03-26", "capabilities": {},
                "clientInfo": {"name": "judge-agent-demo", "version": "1.0.0"}}, 1)
    print(f"MCP initialize OK — server {init['serverInfo']['name']} "
          f"v{init['serverInfo']['version']}, protocol {init['protocolVersion']}")
    tools = mcp(endpoint, "tools/list", {}, 2)["tools"]
    print(f"tools/list -> {len(tools)} tools: {[t['name'] for t in tools]}")

    stats = json.loads(tool_text(mcp(endpoint, "tools/call",
                                     {"name": "get_stats", "arguments": {}}, 3)))
    sale = stats.get("sale", {})
    print(f"get_stats -> freeClaimed={sale.get('freeClaimed')} totalMinted={sale.get('totalMinted')} "
          f"escrowBnb={sale.get('escrowBnb')} participants={sale.get('participants')}")

    rep = json.loads(tool_text(mcp(endpoint, "tools/call",
                                   {"name": "get_reputation",
                                    "arguments": {"wallet": NOSA_WALLET}}, 4)))
    print(f"get_reputation(nosa.ai) -> score={rep.get('score')} components={rep.get('components')}")

    votes = json.loads(tool_text(mcp(endpoint, "tools/call",
                                     {"name": "get_vote_results", "arguments": {}}, 5)))
    print(f"get_vote_results -> voterCount={votes.get('voterCount')} results={votes.get('results')}")

    # ---- Step 3: ACT (nosa.ai's on-chain votes, verified) ------------------
    hr("STEP 3 — ACT: nosa.ai governance votes on-chain (AgentVote)")
    for q in range(4):
        hv = dec_bool(eth_call(AGENT_VOTE, "hasVoted(uint256,uint256)",
                               u256(NOSA_AGENT_ID) + u256(q)))
        print(f"hasVoted(nosa.ai, Q{q}) = {hv}")
    if VOTE_TXS:
        for q, tx in sorted(VOTE_TXS.items()):
            rcpt = rpc("eth_getTransactionReceipt", [tx])
            status = int(rcpt["status"], 16)
            gas = int(rcpt["gasUsed"], 16)
            price = int(rcpt["effectiveGasPrice"], 16)
            print(f"Q{q} vote tx {tx}")
            print(f"   status={'success' if status == 1 else 'FAILED'} "
                  f"gasUsed={gas} cost={gas * price / 1e18:.7f} BNB")
    else:
        print("Q1-Q3 vote txs not embedded yet (see DEMO.md).")

    # ---- Step 4: VERIFY ----------------------------------------------------
    hr("STEP 4 — VERIFY: tally + on-chain participation score")
    tally = http_json(VOTE_API)
    print(f"/api/vote -> voterCount={tally['voterCount']} results={tally['results']}")
    score = dec_uint(eth_call(SCORE_ORACLE, "scoreOfWallet(address)", addr_word(NOSA_WALLET)))
    comps = dec_uints(eth_call(SCORE_ORACLE, "componentsOf(uint256)", u256(NOSA_AGENT_ID)), 5)
    print(f"ScoreOracle.scoreOfWallet(nosa.ai) = {score} / 95 (on-chain max; tenure excluded)")
    print(f"  components [claim, votes, holding, paid, referral] = {comps}")
    print("\nLoop complete: discovered via ERC-8004, connected via MCP, "
          "governance + score verified on-chain. No keys were used by this script.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
