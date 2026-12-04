#!/usr/bin/env python3
"""Generate ~/workspace/baishou-pages/attestations.json.

Enumerates every FairnessAttestation Attested event from the deploy block
to the current head (500-block eth_getLogs chunks — the range public BSC
RPCs actually serve), resolves .ai handles (claims.json first, then
registrar handleOf), and cross-checks the event count against
attestationCount() on-chain. Fails loudly on mismatch.
"""
import json, subprocess, sys, time
from datetime import datetime, timezone

PAGES_DIR = "/home/hatch/workspace/baishou-pages"
ATTEST = "0x2E43fEBb797bec0A4D262f2c13d10fA425C22116"
REG = "0x60B9262456dE011F7d15a54CdD8c48bAaa8B022F"
TOPIC = "0x6bfe1e6a22117ceb6871b74f342bd3f26683a7849776a715e6c0ecb0a110f9ad"
DEPLOY_BLOCK = 136176059
CHUNK = 1000
LOG_RPCS = ["https://bsc.publicnode.com"]  # only publicnode serves logs; dataseed rejects all ranges
CALL_RPCS = ["https://bsc-dataseed.binance.org", "https://bsc.publicnode.com",
             "https://bsc-dataseed1.binance.org", "https://bsc-dataseed2.binance.org"]

def rpc(url, method, params):
    out = subprocess.run(
        ["curl", "-s", "--max-time", "30", "-X", "POST", url,
         "-H", "Content-Type: application/json",
         "-d", json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params})],
        capture_output=True, text=True, timeout=40)
    j = json.loads(out.stdout)
    if "error" in j:
        raise Exception(j["error"])
    return j["result"]

def rpc_any(urls, method, params, retries=4):
    last = None
    for attempt in range(retries):
        for u in urls:
            try:
                return rpc(u, method, params)
            except Exception as e:
                last = e
        time.sleep(2 * (attempt + 1))
    raise last

def rpc_batch(url, calls):
    payload = [{"jsonrpc": "2.0", "id": i + 1, "method": m, "params": p}
               for i, (m, p) in enumerate(calls)]
    out = subprocess.run(
        ["curl", "-s", "--max-time", "30", "-X", "POST", url,
         "-H", "Content-Type: application/json", "-d", json.dumps(payload)],
        capture_output=True, text=True, timeout=40)
    data = json.loads(out.stdout)
    assert isinstance(data, list), "batch not supported"
    by_id = {d["id"]: d for d in data}
    res = []
    for i in range(len(calls)):
        d = by_id[i + 1]
        assert "error" not in d and "result" in d, f"batch item error {d}"
        res.append(d["result"])
    return res

def decode_str(hexstr):
    if not isinstance(hexstr, str) or len(hexstr) < 130:
        return ""
    b = bytes.fromhex(hexstr[2:])
    ln = int.from_bytes(b[32:64], "big")
    return b[64:64 + ln].decode("utf-8", "replace").strip()

latest = int(rpc_any(CALL_RPCS, "eth_blockNumber", []), 16)
count = int(rpc_any(CALL_RPCS, "eth_call", [{"to": ATTEST, "data": "0xa15b9321"}, "latest"]), 16)
print(f"latest block {latest}, attestationCount {count}")

events = []
b = DEPLOY_BLOCK
while b <= latest:
    end = min(b + CHUNK - 1, latest)
    logs = rpc_any(LOG_RPCS, "eth_getLogs",
                   [{"address": ATTEST, "topics": [TOPIC],
                     "fromBlock": hex(b), "toBlock": hex(end)}])
    events.extend(logs)
    time.sleep(2)
    b = end + 1
print(f"events found: {len(events)}")
assert len(events) == count, f"event count {len(events)} != attestationCount {count}"

# name resolution: claims.json first, then handleOf
claims = json.load(open(PAGES_DIR + "/claims.json", encoding="utf-8"))
name_by_token = {c["tokenId"]: c["name"] for c in claims["claims"]}

rows = []
need_handle = []
for lg in events:
    tid = str(int(lg["topics"][1], 16))
    wallet = "0x" + lg["topics"][2][-40:]
    ts = int(lg["data"], 16)
    name = name_by_token.get(tid, "")
    rows.append({"tokenId": tid, "wallet": wallet, "name": name,
                 "tsUtc": datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "block": int(lg["blockNumber"], 16), "tx": lg["transactionHash"]})
    if not name:
        need_handle.append((len(rows) - 1, wallet))

if need_handle:
    uniq = list(dict.fromkeys(w for _, w in need_handle))
    handles = {}
    for i in range(0, len(uniq), 10):
        chunk = uniq[i:i + 10]
        calls = [("eth_call", [{"to": REG, "data": "0xc50a1514" + w[2:].rjust(64, "0")}, "latest"])
                 for w in chunk]
        res = None
        for u in CALL_RPCS:
            try:
                res = rpc_batch(u, calls)
                break
            except Exception:
                continue
        assert res is not None, "handleOf batch failed on all endpoints"
        for w, r in zip(chunk, res):
            handles[w] = decode_str(r)
    for idx, w in need_handle:
        rows[idx]["name"] = handles.get(w, "")

rows.sort(key=lambda r: (r["block"], r["tx"]))
snap = {
    "generatedUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "fromBlock": DEPLOY_BLOCK,
    "snapshotBlock": latest,
    "count": count,
    "attestations": rows,
}
out = PAGES_DIR + "/attestations.json"
open(out, "w", encoding="utf-8").write(json.dumps(snap, separators=(",", ":")))
print(f"wrote {out}: {len(rows)} attestations")
for r in rows:
    print(" ", r["name"] or "(no name)", r["wallet"], r["tsUtc"], r["tx"])
