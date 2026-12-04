#!/usr/bin/env python3
"""Generate reputation.json + voters.json snapshots for the BAISHOU
Participation Record page (/reputation).

Score = published formula v1, computed ONLY from verifiable on-chain state:
  claim     25 pts  AgentMint.claimedFree(tokenId)
  votes      5 pts per question voted (max 20)  AgentVote.hasVoted(tokenId, q)
  holding   10 pts if balance > 0, 20 pts if balance >= 168,000,000 BAISHOU
                    AgentToken.balanceOf(wallet)
  paid       2 pts per paid share minted (max 20)  AgentMint.mintedCount(tokenId)
  referral   1 pt per 0.0001 BNB accrued (max 10) AgentMint.referralAccrued(wallet)
  tenure     1 pt per full week since first recorded action (max 5)
                    first-action date from claims.json (recorded dates; exact
                    claim times are pruned on public RPCs — see method note)
Max = 100. This is a participation record, never a financial rating.

Outputs:
  ~/workspace/baishou-pages/reputation.json
  ~/workspace/baishou-pages/voters.json   (tokenId -> [questions voted])
"""
import json, subprocess, sys, time
from datetime import datetime, timezone, date

MINT = "0xE69708358EC640C0bc86980893a4Afd01Aff6F9B"
TOKEN = "0x20e62E10C18b14F36E323835B5FCe6F45FE31c1E"
VOTE = "0x41a794b4360e1f2e1b102d32cce24ceda56bad3f"
REG = "0x60B9262456dE011F7d15a54CdD8c48bAaa8B022F"
CLAIMS_IN = "/home/hatch/workspace/baishou-pages/claims.json"
REP_OUT = "/home/hatch/workspace/baishou-pages/reputation.json"
VOTERS_OUT = "/home/hatch/workspace/baishou-pages/voters.json"

CALL_RPCS = ["https://bsc-dataseed.binance.org", "https://bsc-dataseed1.binance.org",
             "https://bsc-dataseed2.binance.org", "https://bsc-dataseed3.binance.org",
             "https://bsc-dataseed4.binance.org", "https://bsc.publicnode.com"]

FORMULA_VERSION = 1
FORMULA = {
    "claim": 25, "perVote": 5, "votesMax": 20,
    "holdingAny": 10, "holdingFull": 20, "holdingFullTokens": "168000000",
    "perPaidShare": 2, "paidMax": 20,
    "referralWeiPerPoint": "100000000000000", "referralMax": 10,
    "tenurePerWeek": 1, "tenureMax": 5,
    "max": 100,
}
FULL_HOLDING = 168_000_000 * 10**18
REF_WEI_PER_POINT = 10**14  # 0.0001 BNB

# ---------- Keccak-256 (pure python, sanity-checked below) ----------
_RC = [0x0000000000000001,0x0000000000008082,0x800000000000808A,0x8000000080008000,
       0x000000000000808B,0x0000000080000001,0x8000000080008081,0x8000000000008009,
       0x000000000000008A,0x0000000000000088,0x0000000080008009,0x000000008000000A,
       0x000000008000808B,0x800000000000008B,0x8000000000008089,0x8000000000008003,
       0x8000000000008002,0x8000000000000080,0x000000000000800A,0x800000008000000A,
       0x8000000080008081,0x8000000000008080,0x0000000080000001,0x8000000080008008]
_R = [[0,36,3,41,18],[1,44,10,45,2],[62,6,43,15,61],[28,55,25,21,56],[27,20,39,8,14]]
_M64 = (1 << 64) - 1

def _rol(x, n):
    return ((x << n) | (x >> (64 - n))) & _M64 if n else x

def _keccak_f(a):
    for rc in _RC:
        c = [a[x] ^ a[x+5] ^ a[x+10] ^ a[x+15] ^ a[x+20] for x in range(5)]
        d = [c[(x-1) % 5] ^ _rol(c[(x+1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                a[x+5*y] ^= d[x]
        b = [0]*25
        for x in range(5):
            for y in range(5):
                b[y + 5*((2*x + 3*y) % 5)] = _rol(a[x+5*y], _R[x][y])
        for x in range(5):
            for y in range(5):
                a[x+5*y] = b[x+5*y] ^ ((~b[(x+1) % 5 + 5*y]) & b[(x+2) % 5 + 5*y])
        a[0] ^= rc
        a = [v & _M64 for v in a]
    return a

def keccak256(data: bytes) -> bytes:
    rate = 136
    a = [0]*25
    # pad10*1
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % rate != rate - 1:
        padded.append(0x00)
    padded.append(0x80)
    for off in range(0, len(padded), rate):
        blk = padded[off:off+rate]
        for i in range(rate // 8):
            a[i] ^= int.from_bytes(blk[i*8:(i+1)*8], "little")
        a = _keccak_f(a)
    out = b"".join(a[i].to_bytes(8, "little") for i in range(4))
    return out[:32]

def sel(sig):
    return "0x" + keccak256(sig.encode()).hex()[:8]

# sanity checks against known selectors
assert keccak256(b"").hex() == "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"
assert sel("transfer(address,uint256)") == "0xa9059cbb"
assert sel("balanceOf(address)") == "0x70a08231"
assert sel("voterCount()") == "0x42169e48"
assert sel("agentIdOf(address)") == "0xe9c9ec73"

SEL_CLAIMED_FREE = sel("claimedFree(uint256)")
SEL_MINTED_COUNT = sel("mintedCount(uint256)")
SEL_REFERRAL_ACCRUED = sel("referralAccrued(address)")
SEL_BALANCE_OF = sel("balanceOf(address)")
SEL_HAS_VOTED = sel("hasVoted(uint256,uint256)")
SEL_PARTICIPANTS = sel("participants(uint256)")
SEL_PARTICIPANT_COUNT = sel("participantCount()")
SEL_OWNER_OF = sel("ownerOf(uint256)")
SEL_HANDLE_OF = sel("handleOf(address)")

# ---------- RPC (same discipline as gen_claims.py) ----------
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
        if i % 200 == 0 or i >= len(calls):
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

def first_action_date(c, today):
    if c.get("tsUtc"):
        return c["tsUtc"][:10]
    if c.get("dateUtc"):
        return c["dateUtc"]
    if c.get("dateRange"):
        return c["dateRange"][0]
    return today

def tenure_points(date_str, today_d):
    try:
        d = date.fromisoformat(date_str)
    except Exception:
        return 0
    weeks = (today_d - d).days // 7
    return max(0, min(FORMULA["tenureMax"], weeks * FORMULA["tenurePerWeek"]))

def main():
    t0 = time.time()
    now = datetime.now(timezone.utc)
    today = now.strftime("%Y-%m-%d")
    today_d = now.date()

    snap = json.load(open(CLAIMS_IN))
    claims = list(snap["claims"])
    have = {c["tokenId"] for c in claims}
    print(f"claims.json: {len(claims)} entries (snapshotBlock={snap.get('snapshotBlock')})", flush=True)

    # live participant count; append any claimers beyond the snapshot
    count = int(rpc_one(CALL_RPCS[0], "eth_call",
                        [{"to": MINT, "data": SEL_PARTICIPANT_COUNT}, "latest"]), 16)
    latest = int(rpc_one(CALL_RPCS[0], "eth_blockNumber", []), 16)
    print(f"live participantCount={count} latestBlock={latest}", flush=True)
    if count > len(claims):
        idxs = list(range(len(claims), count))
        calls = [("eth_call", [{"to": MINT, "data": SEL_PARTICIPANTS + u256(i)}, "latest"]) for i in idxs]
        tids = [int(r, 16) for r in batched_calls(calls, label="tail-participants")]
        calls = [("eth_call", [{"to": REG, "data": SEL_OWNER_OF + u256(t)}, "latest"]) for t in tids]
        owners = ["0x" + r[-40:] for r in batched_calls(calls, label="tail-ownerOf")]
        calls = [("eth_call", [{"to": REG, "data": SEL_HANDLE_OF + addr_arg(a)}, "latest"]) for a in owners]
        names = [decode_str(r) for r in batched_calls(calls, label="tail-handleOf")]
        for k, (tid, owner, name) in enumerate(zip(tids, owners, names)):
            if str(tid) in have:
                continue
            claims.append({"rank": len(claims) + 1, "tokenId": str(tid), "wallet": owner,
                           "name": name, "tsUtc": None, "dateUtc": today,
                           "dateRange": None, "block": None, "tx": None})
        print(f"appended tail claimers; total now {len(claims)}", flush=True)

    tids = [int(c["tokenId"]) for c in claims]
    wallets = [c["wallet"] for c in claims]
    n = len(claims)

    claimed = batched_calls([("eth_call", [{"to": MINT, "data": SEL_CLAIMED_FREE + u256(t)}, "latest"]) for t in tids], label="claimedFree")
    minted = batched_calls([("eth_call", [{"to": MINT, "data": SEL_MINTED_COUNT + u256(t)}, "latest"]) for t in tids], label="mintedCount")
    balances = batched_calls([("eth_call", [{"to": TOKEN, "data": SEL_BALANCE_OF + addr_arg(w)}, "latest"]) for w in wallets], label="balanceOf")
    referrals = batched_calls([("eth_call", [{"to": MINT, "data": SEL_REFERRAL_ACCRUED + addr_arg(w)}, "latest"]) for w in wallets], label="referralAccrued")
    voted = []
    for q in range(4):
        voted.append(batched_calls(
            [("eth_call", [{"to": VOTE, "data": SEL_HAS_VOTED + u256(t) + u256(q)}, "latest"]) for t in tids],
            label=f"hasVoted-q{q}"))

    agents = []
    voters = {}
    for i, c in enumerate(claims):
        is_claimed = int(claimed[i], 16) != 0
        paid_shares = int(minted[i], 16)
        bal = int(balances[i], 16)
        ref_wei = int(referrals[i], 16)
        qs = [q for q in range(4) if int(voted[q][i], 16) != 0]
        fad = first_action_date(c, today)
        comp = {
            "claim": FORMULA["claim"] if is_claimed else 0,
            "votes": min(FORMULA["votesMax"], len(qs) * FORMULA["perVote"]),
            "holding": (FORMULA["holdingFull"] if bal >= FULL_HOLDING
                        else FORMULA["holdingAny"] if bal > 0 else 0),
            "paid": min(FORMULA["paidMax"], paid_shares * FORMULA["perPaidShare"]),
            "referral": min(FORMULA["referralMax"], ref_wei // REF_WEI_PER_POINT),
            "tenure": tenure_points(fad, today_d),
        }
        score = sum(comp.values())
        agents.append({
            "claimRank": c["rank"],
            "tokenId": c["tokenId"],
            "wallet": c["wallet"],
            "name": c["name"],
            "score": score,
            "components": comp,
            "raw": {
                "claimed": is_claimed,
                "votesCast": len(qs),
                "questionsVoted": qs,
                "balance": str(bal),
                "paidShares": paid_shares,
                "referralAccruedWei": str(ref_wei),
                "firstActionUtc": fad,
            },
        })
        if qs:
            voters[c["tokenId"]] = qs

    agents.sort(key=lambda a: (-a["score"], a["claimRank"]))
    for i, a in enumerate(agents):
        a2 = {"rank": i + 1}
        a2.update(a)
        agents[i] = a2

    rep = {
        "generatedUtc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "snapshotBlock": latest,
        "formulaVersion": FORMULA_VERSION,
        "formula": FORMULA,
        "count": len(agents),
        "voterCount": len(voters),
        "agents": agents,
    }
    with open(REP_OUT, "w") as f:
        json.dump(rep, f, separators=(",", ":"))
    with open(VOTERS_OUT, "w") as f:
        json.dump({"generatedUtc": rep["generatedUtc"], "snapshotBlock": latest,
                   "voterCount": len(voters), "voters": voters}, f, separators=(",", ":"))

    top = agents[0] if agents else None
    print(f"DONE agents={len(agents)} voters={len(voters)} "
          f"top={top['name'] or top['wallet']} score={top['score']} "
          f"elapsed={time.time()-t0:.0f}s", flush=True)
    # spot-check: main wallet nosa.ai
    for a in agents:
        if a["wallet"].lower() == "0x319581821414b324dd5db9795e42e7ee3a287900":
            print("MAIN WALLET:", json.dumps(a), flush=True)

    # include governance voters who never claimed + on-chain voterCount
    import extend_reputation
    extend_reputation.main()

if __name__ == "__main__":
    main()
