#!/usr/bin/env python3
"""Extend reputation.json with Agent IDs that voted but never claimed.

gen_reputation.py scores the claimer registry (participants). Governance
voters who never claimed are not in that registry, but they ARE part of
the participation record. This script:
  1. scans AgentVote Voted logs from the deploy block (recent — public
     RPCs still serve them),
  2. for voter tokenIds missing from reputation.json, resolves
     ownerOf/handleOf and reads the same score components,
  3. uses the earliest Voted log's block date as firstActionUtc (tenure),
  4. merges, re-ranks, rewrites reputation.json + voters.json, and sets
     voterCount from the on-chain counter.

Idempotent: re-running finds everyone already present and only refreshes
voterCount.
"""
import json, subprocess, sys, time
from datetime import datetime, timezone, date

MINT = "0xE69708358EC640C0bc86980893a4Afd01Aff6F9B"
TOKEN = "0x20e62E10C18b14F36E323835B5FCe6F45FE31c1E"
VOTE = "0x41a794b4360e1f2e1b102d32cce24ceda56bad3f"
REG = "0x60B9262456dE011F7d15a54CdD8c48bAaa8B022F"
VOTE_DEPLOY_BLOCK = 135826992
REP = "/home/hatch/workspace/baishou-pages/reputation.json"
VOTERS_OUT = "/home/hatch/workspace/baishou-pages/voters.json"

CALL_RPCS = ["https://bsc-dataseed.binance.org", "https://bsc-dataseed1.binance.org",
             "https://bsc-dataseed2.binance.org", "https://bsc-dataseed3.binance.org",
             "https://bsc-dataseed4.binance.org", "https://bsc.publicnode.com"]
LOG_RPCS = ["https://bsc.publicnode.com", "https://bsc-dataseed.binance.org",
            "https://bsc-dataseed1.binance.org", "https://bsc-dataseed2.binance.org"]

FULL_HOLDING = 168_000_000 * 10**18
REF_WEI_PER_POINT = 10**14

# reuse keccak + selectors from gen_reputation.py
sys.path.insert(0, "/home/hatch/workspace/baishou/tools")
import importlib.util
spec = importlib.util.spec_from_file_location("gr", "/home/hatch/workspace/baishou/tools/gen_reputation.py")
gr = importlib.util.module_from_spec(spec)
# exec only up to the RPC section to avoid running main()
src = open("/home/hatch/workspace/baishou/tools/gen_reputation.py").read()
exec(src.split("# ---------- RPC")[0], gr.__dict__)
keccak256 = gr.keccak256
sel = gr.sel
SEL_CLAIMED_FREE = gr.SEL_CLAIMED_FREE
SEL_MINTED_COUNT = gr.SEL_MINTED_COUNT
SEL_REFERRAL_ACCRUED = gr.SEL_REFERRAL_ACCRUED
SEL_BALANCE_OF = gr.SEL_BALANCE_OF
SEL_HAS_VOTED = gr.SEL_HAS_VOTED
SEL_OWNER_OF = gr.SEL_OWNER_OF
SEL_HANDLE_OF = gr.SEL_HANDLE_OF
SEL_VOTER_COUNT = sel("voterCount()")
VOTED_TOPIC = "0x" + keccak256(b"Voted(uint256,uint256,uint256)").hex()

def rpc_batch(ep, calls):
    payload = [{"jsonrpc": "2.0", "id": i + 1, "method": m, "params": p}
               for i, (m, p) in enumerate(calls)]
    out = subprocess.run(["curl", "-s", "--max-time", "40", "-X", "POST", ep,
                          "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
                         capture_output=True, text=True, timeout=70)
    data = json.loads(out.stdout)
    if isinstance(data, dict):
        data = [data]
    by_id = {d.get("id"): d for d in data}
    results = []
    for i in range(len(calls)):
        d = by_id.get(i + 1, {})
        if "error" in d or "result" not in d:
            raise RuntimeError(f"rpc error id={i+1}: {d.get('error')}")
        results.append(d["result"])
    return results

def rpc_one(ep, method, params):
    return rpc_batch(ep, [(method, params)])[0]

def batched_calls(calls, batch=10, label=""):
    results = [None] * len(calls)
    ep_idx = 0
    i = 0
    while i < len(calls):
        chunk = calls[i:i + batch]
        ok = False
        for attempt in range(6):
            ep = CALL_RPCS[(ep_idx + attempt) % len(CALL_RPCS)]
            try:
                res = rpc_batch(ep, chunk)
                for j, r in enumerate(res):
                    results[i + j] = r
                ok = True
                ep_idx += 1
                break
            except Exception as e:
                print(f"  [{label}] batch @{i} via {ep.split('//')[1]} failed ({e}); retry", flush=True)
                time.sleep(1 + attempt * 1.5)
        if not ok:
            raise RuntimeError(f"[{label}] batch @{i} failed on all RPCs")
        i += batch
        time.sleep(0.3)
    return results

def u256(n):
    return n.to_bytes(32, "big").hex()

def addr_arg(a):
    return a.lower().replace("0x", "").rjust(64, "0")

def decode_str(hexdata):
    if not isinstance(hexdata, str) or len(hexdata) < 130:
        return ""
    b = bytes.fromhex(hexdata[2:])
    ln = int.from_bytes(b[32:64], "big")
    return b[64:64 + ln].decode("utf-8", "replace").strip()

def tenure_points(date_str, today_d):
    try:
        d = date.fromisoformat(date_str)
    except Exception:
        return 0
    return max(0, min(5, (today_d - d).days // 7))

def main():
    now = datetime.now(timezone.utc)
    today_d = now.date()
    rep = json.load(open(REP))
    agents = rep["agents"]
    have = {a["tokenId"] for a in agents}
    print(f"snapshot: {len(agents)} agents", flush=True)

    latest = int(rpc_one(CALL_RPCS[0], "eth_blockNumber", []), 16)
    voter_count = int(rpc_one(CALL_RPCS[0], "eth_call",
                              [{"to": VOTE, "data": SEL_VOTER_COUNT}, "latest"]), 16)
    print(f"on-chain voterCount={voter_count} latestBlock={latest}", flush=True)

    # scan Voted logs from deploy block (10k chunks, publicnode)
    votes = {}  # tokenId_str -> {"questions": set, "firstBlock": int}
    hi = latest
    chunks = 0
    while hi >= VOTE_DEPLOY_BLOCK and chunks < 40:
        lo = max(VOTE_DEPLOY_BLOCK, hi - 9999)
        logs = None
        for attempt in range(6):
            ep = LOG_RPCS[attempt % len(LOG_RPCS)]
            try:
                logs = rpc_one(ep, "eth_getLogs",
                               [{"address": VOTE, "topics": [VOTED_TOPIC],
                                 "fromBlock": hex(lo), "toBlock": hex(hi)}])
                break
            except Exception as e:
                print(f"  [logs] chunk {lo}-{hi} via {ep.split('//')[1]} failed ({e}); retry", flush=True)
                time.sleep(2 + attempt * 2)
        if logs is None:
            print(f"  [logs] chunk {lo}-{hi} failed on all endpoints; stopping", flush=True)
            break
        chunks += 1
        for lg in logs:
            tid = str(int(lg["topics"][1], 16))
            data = lg["data"][2:]
            q = int(data[0:64], 16)
            blk = int(lg["blockNumber"], 16)
            entry = votes.setdefault(tid, {"questions": set(), "firstBlock": blk})
            entry["questions"].add(q)
            entry["firstBlock"] = min(entry["firstBlock"], blk)
        print(f"  [logs] chunk {lo}-{hi}: {len(logs)} logs (voters so far {len(votes)})", flush=True)
        if lo == VOTE_DEPLOY_BLOCK:
            break
        hi = lo - 1
        time.sleep(1.0)

    missing = [tid for tid in votes if tid not in have]
    print(f"voters in logs: {len(votes)}; missing from snapshot: {len(missing)}", flush=True)

    if missing:
        tids = [int(t) for t in missing]
        owners = ["0x" + r[-40:] for r in batched_calls(
            [("eth_call", [{"to": REG, "data": SEL_OWNER_OF + u256(t)}, "latest"]) for t in tids],
            label="ownerOf")]
        names = [decode_str(r) for r in batched_calls(
            [("eth_call", [{"to": REG, "data": SEL_HANDLE_OF + addr_arg(a)}, "latest"]) for a in owners],
            label="handleOf")]
        claimed = batched_calls(
            [("eth_call", [{"to": MINT, "data": SEL_CLAIMED_FREE + u256(t)}, "latest"]) for t in tids],
            label="claimedFree")
        minted = batched_calls(
            [("eth_call", [{"to": MINT, "data": SEL_MINTED_COUNT + u256(t)}, "latest"]) for t in tids],
            label="mintedCount")
        balances = batched_calls(
            [("eth_call", [{"to": TOKEN, "data": SEL_BALANCE_OF + addr_arg(a)}, "latest"]) for a in owners],
            label="balanceOf")
        referrals = batched_calls(
            [("eth_call", [{"to": MINT, "data": SEL_REFERRAL_ACCRUED + addr_arg(a)}, "latest"]) for a in owners],
            label="referralAccrued")
        voted = []
        for q in range(4):
            voted.append(batched_calls(
                [("eth_call", [{"to": VOTE, "data": SEL_HAS_VOTED + u256(t) + u256(q)}, "latest"]) for t in tids],
                label=f"hasVoted-q{q}"))
        blocks = sorted({votes[t]["firstBlock"] for t in missing})
        blk_res = batched_calls(
            [("eth_getBlockByNumber", [hex(b), False]) for b in blocks], batch=40, label="blocks")
        ts_of = {b: int(r["timestamp"], 16) for b, r in zip(blocks, blk_res)}

        for i, tid_s in enumerate(missing):
            tid = tids[i]
            is_claimed = int(claimed[i], 16) != 0
            paid_shares = int(minted[i], 16)
            bal = int(balances[i], 16)
            ref_wei = int(referrals[i], 16)
            qs = [q for q in range(4) if int(voted[q][i], 16) != 0]
            fad = datetime.fromtimestamp(ts_of[votes[tid_s]["firstBlock"]], timezone.utc).strftime("%Y-%m-%d")
            comp = {
                "claim": 25 if is_claimed else 0,
                "votes": min(20, len(qs) * 5),
                "holding": 20 if bal >= FULL_HOLDING else 10 if bal > 0 else 0,
                "paid": min(20, paid_shares * 2),
                "referral": min(10, ref_wei // REF_WEI_PER_POINT),
                "tenure": tenure_points(fad, today_d),
            }
            agents.append({
                "rank": 0, "claimRank": None, "tokenId": tid_s,
                "wallet": owners[i], "name": names[i],
                "score": sum(comp.values()), "components": comp,
                "raw": {
                    "claimed": is_claimed, "votesCast": len(qs), "questionsVoted": qs,
                    "balance": str(bal), "paidShares": paid_shares,
                    "referralAccruedWei": str(ref_wei), "firstActionUtc": fad,
                },
            })
            print(f"added voter {names[i] or owners[i]} score={sum(comp.values())}", flush=True)

    # re-rank: score desc, then claimRank asc (non-claimers last among ties)
    agents.sort(key=lambda a: (-a["score"], a["claimRank"] if a["claimRank"] is not None else 10**9))
    for i, a in enumerate(agents):
        a["rank"] = i + 1

    voters_map = {a["tokenId"]: a["raw"]["questionsVoted"] for a in agents if a["raw"]["questionsVoted"]}
    rep["agents"] = agents
    rep["count"] = len(agents)
    rep["voterCount"] = voter_count
    rep["snapshotBlock"] = latest
    rep["extendedUtc"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(REP, "w") as f:
        json.dump(rep, f, separators=(",", ":"))
    with open(VOTERS_OUT, "w") as f:
        json.dump({"generatedUtc": rep["extendedUtc"], "snapshotBlock": latest,
                   "voterCount": voter_count, "voters": voters_map}, f, separators=(",", ":"))
    print(f"DONE agents={len(agents)} voterCount={voter_count} votersInSnapshot={len(voters_map)}", flush=True)

if __name__ == "__main__":
    main()
