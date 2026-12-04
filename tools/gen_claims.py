#!/usr/bin/env python3
"""Generate claims.json snapshot for the BAISHOU Agent Leaderboard page.

Data sources (all on-chain reads, no archive node required):
  1. AgentMint.participants(i) enumeration  -> Agent ID tokenIds in claim order
  2. Agent ID registrar ownerOf(tokenId)    -> claimer wallet
  3. Agent ID registrar handleOf(wallet)    -> .ai handle (may be empty)
  4. Recent FreeMinted logs via publicnode  -> exact block/time for recent claims
     (public RPCs prune historical logs; older claims get a recorded date or
     date range from the monitoring counter readings below)

Output: ~/workspace/baishou-pages/claims.json
"""
import json, subprocess, sys, time
from datetime import datetime, timezone

MINT = "0xE69708358EC640C0bc86980893a4Afd01Aff6F9B"
REG = "0x60B9262456dE011F7d15a54CdD8c48bAaa8B022F"
TOPIC = "0x5a0e51394f8477f330b117d919f4a3579ab0d9bf3c77d750b80d06bf6ee5ab45"
SALE_BLOCK = 134524066
FREE_TOTAL = 16800
OUT = "/home/hatch/workspace/baishou-pages/claims.json"

CALL_RPCS = ["https://bsc-dataseed.binance.org", "https://bsc-dataseed1.binance.org",
             "https://bsc-dataseed2.binance.org", "https://bsc-dataseed3.binance.org",
             "https://bsc-dataseed4.binance.org"]
LOG_RPC = "https://bsc.publicnode.com"

# Recorded on-chain counter readings (UTC epoch, freeClaimed) from the
# 3-hourly monitoring runs + opening-day reads. Used ONLY to date claims
# whose exact log time is unavailable from public RPCs.
READINGS = [
    (1795100652, 0),      # sale start 2026-11-19 15:04:12 UTC
    (1795100820, 57),     # 2026-11-19 15:07 UTC
    (1795108500, 173),    # 2026-11-19 17:15 UTC
    (1795110300, 226),    # 2026-11-19 17:45 UTC
    (1795119964, 268), (1795130764, 282), (1795141564, 315), (1795152364, 322),
    (1795163164, 326), (1795173964, 328), (1795184764, 342), (1795195564, 345),
    (1795206364, 350), (1795217164, 350), (1795227964, 353), (1795238764, 356),
    (1795682580, 552),    # 2026-11-26 08:43 UTC
    (1795684497, 553),    # 2026-11-26 09:14 UTC
]

def rpc_batch(ep, calls):
    """calls: list of (method, params). Returns list of results (or raises)."""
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
    """Run many JSON-RPC calls with rotation + retries. Returns results list."""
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
        print(f"  [{label}] {min(i, len(calls))}/{len(calls)}", flush=True)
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

def date_of(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%d")

def recorded_date(rank):
    """rank is 1-based. Returns (dateUtc, dateRange) from READINGS."""
    prev_t, prev_n = READINGS[0]
    for t, n in READINGS[1:]:
        if rank <= n:
            d_from, d_to = date_of(prev_t), date_of(t)
            if d_from == d_to:
                return d_from, None
            return None, [d_from, d_to]
        prev_t, prev_n = t, n
    # after last reading: between last reading and generation time
    return None, [date_of(prev_t), date_of(int(time.time()))]

def main():
    t0 = time.time()
    # 1) count + latest block
    count = int(rpc_one(CALL_RPCS[0], "eth_call",
                        [{"to": MINT, "data": "0x362f04c0"}, "latest"]), 16)
    latest = int(rpc_one(CALL_RPCS[0], "eth_blockNumber", []), 16)
    print(f"participantCount={count} latestBlock={latest}", flush=True)

    # 2) enumerate participants(i)
    calls = [("eth_call", [{"to": MINT, "data": "0x35c1d349" + u256(i)}, "latest"])
             for i in range(count)]
    token_ids = [int(r, 16) for r in batched_calls(calls, label="participants")]

    # 3) ownerOf(tokenId)
    calls = [("eth_call", [{"to": REG, "data": "0x6352211e" + u256(t)}, "latest"])
             for t in token_ids]
    owners = ["0x" + r[-40:] for r in batched_calls(calls, label="ownerOf")]

    # 4) handleOf(owner) — unique owners only
    uniq = sorted(set(owners))
    calls = [("eth_call", [{"to": REG, "data": "0xc50a1514" + addr_arg(a)}, "latest"])
             for a in uniq]
    handles = {a: decode_str(r) for a, r in zip(uniq, batched_calls(calls, label="handleOf"))}

    # 5) recent FreeMinted logs via publicnode (backwards 10k chunks)
    log_map = {}  # (minter_lower, tokenId_str) -> {block, tx}
    empty_streak = 0
    hi = latest
    chunks = 0
    while empty_streak < 3 and chunks < 30 and hi > SALE_BLOCK:
        lo = max(SALE_BLOCK, hi - 9999)
        try:
            logs = rpc_one(LOG_RPC, "eth_getLogs",
                           [{"address": MINT, "topics": [TOPIC],
                             "fromBlock": hex(lo), "toBlock": hex(hi)}])
        except Exception as e:
            print(f"  [logs] chunk {lo}-{hi} failed ({e}); stopping log scan", flush=True)
            break
        chunks += 1
        if logs:
            empty_streak = 0
            for lg in logs:
                minter = "0x" + lg["topics"][1][-40:]
                tid = str(int(lg["topics"][2], 16))
                log_map[(minter.lower(), tid)] = {
                    "block": int(lg["blockNumber"], 16), "tx": lg["transactionHash"]}
        else:
            empty_streak += 1
        print(f"  [logs] chunk {lo}-{hi}: {len(logs)} logs (total {len(log_map)})", flush=True)
        hi = lo - 1
        time.sleep(1.5)

    # 6) block timestamps for log-found claims
    blocks = sorted({v["block"] for v in log_map.values()})
    ts_of_block = {}
    if blocks:
        calls = [("eth_getBlockByNumber", [hex(b), False]) for b in blocks]
        for b, blk in zip(blocks, batched_calls(calls, batch=40, label="blocks")):
            ts_of_block[b] = int(blk["timestamp"], 16)

    # 7) assemble
    claims = []
    exact = 0
    for i, (tid, owner) in enumerate(zip(token_ids, owners)):
        rank = i + 1
        name = handles.get(owner, "")
        entry = {
            "rank": rank,
            "tokenId": str(tid),
            "wallet": owner,
            "name": name,
            "tsUtc": None,
            "dateUtc": None,
            "dateRange": None,
            "block": None,
            "tx": None,
        }
        hit = log_map.get((owner.lower(), str(tid)))
        if hit and hit["block"] in ts_of_block:
            entry["tsUtc"] = datetime.fromtimestamp(
                ts_of_block[hit["block"]], timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            entry["block"] = hit["block"]
            entry["tx"] = hit["tx"]
            exact += 1
        else:
            d, rng = recorded_date(rank)
            entry["dateUtc"] = d
            entry["dateRange"] = rng
        claims.append(entry)

    payload = {
        "generatedUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fromBlock": SALE_BLOCK,
        "snapshotBlock": latest,
        "count": count,
        "freeTotal": FREE_TOTAL,
        "exactTimes": exact,
        "readings": [[t, n] for t, n in READINGS],
        "claims": claims,
    }
    with open(OUT, "w") as f:
        json.dump(payload, f, separators=(",", ":"))
    named = sum(1 for c in claims if c["name"])
    print(f"DONE count={count} named={named} exactTimes={exact} "
          f"file={OUT} elapsed={time.time()-t0:.0f}s", flush=True)

if __name__ == "__main__":
    main()
