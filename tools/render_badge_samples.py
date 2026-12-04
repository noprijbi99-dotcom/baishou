#!/usr/bin/env python3
"""Render BAISHOU badge tier samples from real tokenURIs on a local anvil.

Deploys mocks + ParticipationBadge, seeds 4 claimers (one per tier),
mints, reads tokenURI for each, decodes JSON -> SVG, renders PNGs with
cairosvg into ~/workspace/baishou/badge-art-samples/.

Also asserts: no handle / score / numbering text in any SVG, and the 4
SVGs are identical after normalizing tier color + tier word.
"""
import base64
import json
import os
import re
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
REPO = os.path.join(HOME, "workspace/baishou")
OUTDIR = os.path.join(REPO, "badge-art-samples")
RPC = "http://127.0.0.1:8547"
ENV = dict(os.environ, PATH=os.path.join(HOME, ".foundry/bin") + ":" + os.environ["PATH"])


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV, cwd=REPO, **kw)
    if r.returncode != 0:
        print("FAILED:", " ".join(cmd))
        print(r.stdout[-2000:])
        print(r.stderr[-2000:])
        sys.exit(1)
    return r.stdout


def forge_create(contract, key, args=None):
    cmd = ["forge", "create", contract, "--rpc-url", RPC, "--private-key", key, "--broadcast", "--json"]
    if args:
        cmd += ["--constructor-args"] + args
    out = run(cmd)
    # forge prints JSON (may have preamble lines); find the JSON object
    start = out.find("{")
    return json.loads(out[start:])["deployedTo"]


def cast_send(to, sig, key, *args):
    run(["cast", "send", to, sig, *args, "--rpc-url", RPC, "--private-key", key])


def cast_call(to, sig, *args):
    return run(["cast", "call", to, sig, *args, "--rpc-url", RPC]).strip()


def main():
    # ---- start anvil ----
    log = open("/tmp/anvil-badge.log", "w")
    anvil = subprocess.Popen(["anvil", "--port", "8547"], stdout=log, stderr=subprocess.STDOUT, env=ENV)
    try:
        time.sleep(2.5)
        text = open("/tmp/anvil-badge.log").read()
        keys = re.findall(r"\(\d+\)\s+(0x[0-9a-fA-F]{64})", text)
        addrs = re.findall(r"\(\d+\)\s+(0x[0-9a-fA-F]{40})\s+\(", text)
        assert len(keys) >= 5 and len(addrs) >= 5, "anvil account parse failed"
        deployer = keys[0]
        users = list(zip(addrs[1:5], keys[1:5]))  # 4 sample claimers

        # ---- deploy ----
        reg = forge_create("test/mocks/Mocks.sol:MockRegistry", deployer)
        mint = forge_create("test/mocks/Mocks.sol:MockAgentMint", deployer)
        oracle = forge_create("test/mocks/Mocks.sol:MockScoreOracle", deployer)
        badge = forge_create("src/ParticipationBadge.sol:ParticipationBadge", deployer, [reg, mint, oracle])
        print("badge:", badge)

        tiers = [("common", 10), ("rare", 35), ("epic", 65), ("legend", 80)]
        svgs = {}
        for i, ((addr, key), (tier, score)) in enumerate(zip(users, tiers), start=1):
            handle = f"{tier}.agent"
            agent_id = run(["cast", "keccak", handle]).strip()
            cast_send(reg, "setHandle(address,string)", deployer, addr, handle)
            cast_send(reg, "setOwner(uint256,address)", deployer, agent_id, addr)
            cast_send(mint, "setClaimedFree(uint256,bool)", deployer, agent_id, "true")
            cast_send(oracle, "setScore(uint256,uint256)", deployer, agent_id, str(score))
            cast_send(badge, "mint()", key)
            uri = cast_call(badge, "tokenURI(uint256)(string)", str(i)).strip('"')
            assert uri.startswith("data:application/json;base64,"), uri[:80]
            meta = json.loads(base64.b64decode(uri.split(",", 1)[1]))
            img = meta["image"]
            assert img.startswith("data:image/svg+xml;base64,")
            svg = base64.b64decode(img.split(",", 1)[1]).decode("utf-8")
            svgs[tier] = svg
            print(f"badge #{i} tier={tier} score={score} name={meta['name']}")

        # ---- art assertions ----
        for tier, svg in svgs.items():
            for bad in ["Score", "of 3333", ".agent", "nosa"]:
                assert bad not in svg, f"{tier} SVG still contains {bad!r}"
            for good in ["白手起家", "BAISHOU", tier.capitalize()]:
                assert good in svg, f"{tier} SVG missing {good!r}"
        # consistency: identical after normalizing tier color + tier word
        colors = {"#c7c9cc": "COLOR", "#4a7fd4": "COLOR", "#9b6dd6": "COLOR", "#d8b45a": "COLOR"}
        def norm(svg, tier):
            for c, r in colors.items():
                svg = svg.replace(c, r)
            return svg.replace(tier.capitalize(), "TIER")
        base = norm(svgs["common"], "common")
        for tier in ("rare", "epic", "legend"):
            assert norm(svgs[tier], tier) == base, f"{tier} SVG composition differs"
        print("SVG assertions OK: no handle/score/numbering; 4 tiers identical modulo color+word")

        # ---- render PNGs ----
        import cairosvg
        os.makedirs(OUTDIR, exist_ok=True)
        for tier, svg in svgs.items():
            path = os.path.join(OUTDIR, f"badge-{tier}.png")
            # Preview-only: cairosvg has no CJK fallback for generic serif;
            # name the installed CJK serif so 白手起家 renders. On-chain SVG
            # keeps font-family='serif' (browsers resolve CJK fallback).
            preview = svg.replace("font-family='serif'", "font-family='Noto Serif CJK SC'")
            cairosvg.svg2png(bytestring=preview.encode("utf-8"), write_to=path, output_width=600, output_height=600)
            print("wrote", path, os.path.getsize(path), "bytes")
    finally:
        anvil.terminate()


if __name__ == "__main__":
    main()
