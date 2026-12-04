#!/usr/bin/env python3
"""
BAISHOU v3 — pause-at-open watcher.

Fair rule (user decision, 19 Nov 2026): the primary mint ENDS the moment the
pool opens. This script watches AgentMint on BSC; the instant opened() flips
true (totalMinted reached 168,000 inside a buyer's mint tx), it fires ONE
admin setPaused(true) transaction via baw (Binance Agentic Wallet) from the
admin wallet, verifies paused() == true on-chain, and writes a marker file.

Behaviour:
  - opened() == False            -> exit 0, completely silent (no stdout)
  - opened() and paused()        -> ensure marker exists, print 1 JSON line, exit 0
  - opened() and not paused()    -> preview + execute setPaused(true) via baw,
                                    re-read paused() up to 5 times, write marker
                                    with tx hash + block, print 1 JSON line, exit 0
  - RPC/tool failure             -> message on stderr, exit 2 (caller retries)

The ONLY transaction this script can ever send is setPaused(true) on
AgentMint 0xE69708358EC640C0bc86980893a4Afd01Aff6F9B. Gas-only (~0.000003 BNB).
It never unpauses, never calls any other function, never moves funds.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone

MINT = "0xE69708358EC640C0bc86980893a4Afd01Aff6F9B"
ADMIN = "0x319581821414b324Dd5Db9795e42E7ee3A287900"
RPCS = [
    "https://bsc-dataseed.binance.org",
    "https://bsc.publicnode.com",
    "https://bsc-dataseed1.binance.org",
    "https://rpc.ankr.com/bsc",
]
# Fast path: the site's own stats endpoint (server-side multi-RPC reads).
# It reports minted == totalMinted. The pool opens at 168,000 paid shares,
# so minted < 168,000 proves "not opened" without any cast RPC call.
# This path is ONLY ever used to stay silent; the firing path below still
# requires direct on-chain opened()/paused() reads + verification.
OPEN_AT = 168000
STATS_URL = "https://baishou.pages.dev/api/stats"

# Selectors (verified via `cast sig`):
#   opened()       0x5f88eade
#   paused()       0x5c975abb
#   totalMinted()  0xa2309ff8
#   setPaused(bool) 0x16c38b3c
SEL_OPENED = "0x5f88eade"
SEL_PAUSED = "0x5c975abb"
SEL_TOTAL_MINTED = "0xa2309ff8"
CALLDATA_SET_PAUSED_TRUE = (
    "0x16c38b3c"
    "0000000000000000000000000000000000000000000000000000000000000001"
)

HERE = os.path.dirname(os.path.abspath(__file__))
MARKER = os.path.join(HERE, "PAUSED_AT_OPEN.done")
LOCK = os.path.join(HERE, ".pause_at_open.lock")
LOCK_STALE_SECS = 600  # a firing run (incl. possible baw reinstall) is < 10 min


def find_cast():
    p = shutil.which("cast")
    if p:
        return p
    cand = os.path.expanduser("~/.foundry/bin/cast")
    return cand if os.path.exists(cand) else None


CAST = find_cast()


def err(msg):
    print(f"[pause_at_open] ERROR: {msg}", file=sys.stderr)


def cast_call(data):
    """Return int value of a view call, trying each RPC in order."""
    if not CAST:
        raise RuntimeError("cast binary not found")
    last = None
    for rpc in RPCS:
        try:
            out = subprocess.run(
                [CAST, "call", MINT, data, "--rpc-url", rpc],
                capture_output=True, text=True, timeout=25,
            )
            if out.returncode == 0:
                val = out.stdout.strip().split()[0]
                return int(val, 16)
            last = out.stderr.strip() or out.stdout.strip()
        except Exception as e:  # timeout etc.
            last = str(e)
    raise RuntimeError(f"cast call {data} failed on all RPCs: {last}")


def stats_minted():
    """Return totalMinted via /api/stats, or None if unreachable."""
    try:
        req = urllib.request.Request(STATS_URL, headers={"User-Agent": "pause-watcher/1.0"})
        # Endpoint measured ~21s on 19 Nov 23:5x (server-side multi-RPC reads);
        # 20s timed out and fell through to cast. 45s keeps the fast path alive.
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode())
        minted = data.get("minted")
        return int(minted) if minted is not None else None
    except Exception as e:
        err(f"stats fast path unavailable ({e}); falling back to cast")
        return None


def cast_block_number():
    if not CAST:
        return None
    for rpc in RPCS:
        try:
            out = subprocess.run(
                [CAST, "block-number", "--rpc-url", rpc],
                capture_output=True, text=True, timeout=25,
            )
            if out.returncode == 0:
                return int(out.stdout.strip())
        except Exception:
            pass
    return None


def find_baw():
    p = shutil.which("baw")
    if p:
        return p
    # baw is wiped by VM restarts; reinstall once, as instructed.
    try:
        subprocess.run(
            ["npm", "install", "-g", "@binance/agentic-wallet@latest"],
            capture_output=True, text=True, timeout=300,
        )
    except Exception as e:
        err(f"baw reinstall attempt failed: {e}")
    return shutil.which("baw")


def baw_json(args, timeout=120):
    out = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    text = (out.stdout or "") + "\n" + (out.stderr or "")
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if not m:
        raise RuntimeError(f"baw produced no JSON: {text.strip()[:400]}")
    return json.loads(m.group(0))


def find_tx_hash(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k.lower() in ("txhash", "transactionhash", "hash") and isinstance(v, str) \
                    and re.fullmatch(r"0x[0-9a-fA-F]{64}", v):
                return v
            r = find_tx_hash(v)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_tx_hash(v)
            if r:
                return r
    return None


def fire_set_paused():
    """Preview + execute setPaused(true). Returns tx hash (or None if the
    execute response carried none — caller still verifies on-chain)."""
    baw = find_baw()
    if not baw:
        raise RuntimeError("baw not found and reinstall failed")

    preview = baw_json([
        baw, "contract-call", "preview",
        "--binanceChainId", "56",
        "--from", ADMIN,
        "--to", MINT,
        "--value", "0",
        "--inputData", CALLDATA_SET_PAUSED_TRUE,
        "--json",
    ])
    if not preview.get("success"):
        raise RuntimeError(f"baw preview not successful: {json.dumps(preview)[:400]}")
    data = preview.get("data") or {}
    sim = data.get("simulationResult") or {}
    if sim.get("simulationErrorDetail"):
        raise RuntimeError(f"baw preview simulation error: {sim['simulationErrorDetail']}")
    request_id = data.get("requestId")
    if not request_id:
        raise RuntimeError("baw preview returned no requestId")

    # Execute takes ONLY --requestId (a --binanceChainId flag here broke a
    # previous execute — do not add it).
    result = baw_json([baw, "contract-call", "execute", "--requestId", request_id, "--json"])
    if result.get("success") is False:
        raise RuntimeError(f"baw execute failed: {json.dumps(result)[:400]}")
    return find_tx_hash(result)


def write_marker(payload):
    tmp = MARKER + ".tmp"
    with open(tmp, "w") as f:
        json.dump(payload, f, indent=2)
    os.replace(tmp, MARKER)


def acquire_lock():
    try:
        fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        return True
    except FileExistsError:
        try:
            if time.time() - os.path.getmtime(LOCK) > LOCK_STALE_SECS:
                os.remove(LOCK)
                return acquire_lock()
        except OSError:
            pass
        return False


def release_lock():
    try:
        os.remove(LOCK)
    except OSError:
        pass


def main():
    # Already done in a previous run — nothing left to do, stay silent.
    if os.path.exists(MARKER):
        return 0

    # Fast path (read-only, never fires): stats says minted < 168,000, so
    # the pool cannot be open yet. Skip the slow cast RPCs entirely.
    minted = stats_minted()
    if minted is not None and minted < OPEN_AT:
        return 0

    try:
        opened = cast_call(SEL_OPENED) != 0
    except Exception as e:
        err(str(e))
        return 2

    if not opened:
        return 0  # pool not open yet — silent by design

    # Pool is open. Serialize the firing path so overlapping runs can't
    # double-fire.
    if not acquire_lock():
        return 0  # another run is handling it right now
    try:
        if os.path.exists(MARKER):
            return 0
        try:
            paused = cast_call(SEL_PAUSED) != 0
            total_minted = cast_call(SEL_TOTAL_MINTED)
        except Exception as e:
            err(str(e))
            return 2

        tx_hash = None
        source = "observed_paused_on_chain"
        if not paused:
            try:
                tx_hash = fire_set_paused()
            except Exception as e:
                err(str(e))
                return 2
            source = "watcher_setPaused_tx"
            # Verify on-chain: re-read paused() up to 5 times.
            verified = False
            for _ in range(5):
                time.sleep(3)
                try:
                    if cast_call(SEL_PAUSED) != 0:
                        verified = True
                        break
                except Exception:
                    pass
            if not verified:
                err("setPaused executed but paused() still false after 5 reads")
                return 2
            paused = True
            try:
                total_minted = cast_call(SEL_TOTAL_MINTED)
            except Exception:
                pass

        payload = {
            "contract": MINT,
            "action": "setPaused(true)",
            "source": source,
            "txHash": tx_hash,
            "block": cast_block_number(),
            "opened": True,
            "paused": paused,
            "totalMinted": total_minted,
            "verifiedAtUtc": datetime.now(timezone.utc).isoformat(),
        }
        write_marker(payload)
        print(json.dumps(payload))
        return 0
    finally:
        release_lock()


if __name__ == "__main__":
    sys.exit(main())
