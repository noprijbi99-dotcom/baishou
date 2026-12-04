#!/usr/bin/env python3
"""Re-stage the BAISHOU ParticipationBadge mainnet deploy.

1. forge build -> creation bytecode
2. initcode = creation code + constructor args (mainnet registrar/AgentMint/ScoreOracle)
3. calldata = salt(keccak256("BAISHOU-ParticipationBadge-v1")) + initcode -> /tmp/badge-deploy-calldata.txt
4. CREATE2 address via Arachnid proxy; sanity-check OLD initcode -> OLD predicted address
5. Mainnet: cast code (must be 0x) + cast call simulation to proxy (must return new address)
6. Anvil: etch proxy, deploy mocks, CREATE2-deploy badge (anvil args), seed,
   solve the 22-bit proof-of-work puzzle for the anvil user, mint -> measure gas

History: first staged after the art fix (predicted 0xf81B...742Ab), then
re-staged for the consistent-art build (0xcc2b...1d7c8), now re-staged
again with the proof-of-work mint gate.
"""
import json
import os
import re
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
REPO = os.path.join(HOME, "workspace/baishou")
ENV = dict(os.environ, PATH=os.path.join(HOME, ".foundry/bin") + ":" + os.environ["PATH"])
MAINNET = "https://bsc-dataseed.binance.org"
PROXY = "0x4e59b44847b379578588920cA78FbF26c0B4956C"
REGISTRAR = "0x60b9262456de011f7d15a54cdd8c48baaa8b022f"
AGENTMINT = "0xE69708358EC640C0bc86980893a4Afd01Aff6F9B"
ORACLE = "0xac3B7Ea9ae047b7c025dFe867DC2E05D8A5BEb88"
OLD_PREDICTED = "0xcc2bf36f4e44653cac6191decba208e1bff1d7c8".lower()
# Precomputed proof-of-work solution for anvil default account #1
# (0x70997970C51812dc3A010C7d01b50e0d17dc79C8), 22-bit target.
ANVIL_USER_NONCE = 2331633


def run(cmd, check=True, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV, cwd=REPO, **kw)
    if check and r.returncode != 0:
        print("FAILED:", " ".join(str(c)[:120] for c in cmd))
        print(r.stdout[-1500:])
        print(r.stderr[-1500:])
        sys.exit(1)
    return r.stdout.strip()


def keccak(hexstr):
    return run(["cast", "keccak", hexstr])


def create2_address(salt_hex, initcode_hex):
    init_hash = keccak("0x" + initcode_hex)[2:]
    payload = "ff" + PROXY[2:].lower() + salt_hex[2:] + init_hash
    return "0x" + keccak("0x" + payload)[-40:]


def abi_encode_addresses(addrs):
    return "".join(a[2:].lower().rjust(64, "0") for a in addrs)


def solve_puzzle(addr_hex, bits=22):
    """Find a nonce with >= bits leading zero bits on
    keccak256(abi.encodePacked(addr, nonce)). Uses the precomputed
    anvil nonce when the address matches, else searches."""
    from Crypto.Hash import keccak

    addr = bytes.fromhex(addr_hex[2:])
    target = 1 << (256 - bits)

    def valid(nonce):
        k = keccak.new(digest_bits=256)
        k.update(addr + nonce.to_bytes(32, "big"))
        return int.from_bytes(k.digest(), "big") < target

    if valid(ANVIL_USER_NONCE):
        return ANVIL_USER_NONCE
    nonce = 0
    while not valid(nonce):
        nonce += 1
    return nonce


def main():
    # ---- 1. build ----
    run(["forge", "build"])
    art = json.load(open(os.path.join(REPO, "out/ParticipationBadge.sol/ParticipationBadge.json")))
    creation = art["bytecode"]["object"]
    if creation.startswith("0x"):
        creation = creation[2:]
    print("creation code bytes:", len(creation) // 2)

    salt = keccak("BAISHOU-ParticipationBadge-v1")
    print("salt:", salt)

    # ---- 2. sanity: old initcode -> old predicted address ----
    old = open("/tmp/badge-deploy-calldata.txt").read().strip()
    if old.startswith("0x"):
        old = old[2:]
    old_init = old[64:]
    old_addr = create2_address(salt, old_init)
    print("old initcode ->", old_addr, "| expected", OLD_PREDICTED, "| match:", old_addr == OLD_PREDICTED)
    assert old_addr == OLD_PREDICTED, "CREATE2 math sanity failed"

    # ---- 3. new initcode + calldata ----
    initcode = creation + abi_encode_addresses([REGISTRAR, AGENTMINT, ORACLE])
    calldata = "0x" + salt[2:] + initcode
    new_addr = create2_address(salt, initcode)
    print("NEW predicted badge address:", new_addr)
    with open("/tmp/badge-deploy-calldata.txt", "w") as f:
        f.write(calldata + "\n")
    print("calldata written:", len(calldata) // 2 - 1, "bytes -> /tmp/badge-deploy-calldata.txt")

    # ---- 4. mainnet checks (read-only) ----
    code = run(["cast", "code", new_addr, "--rpc-url", MAINNET])
    print("mainnet code at new address:", code)
    assert code == "0x", "new address not empty on mainnet!"
    sim = run(["cast", "call", PROXY, "--data", calldata, "--rpc-url", MAINNET], check=False)
    print("mainnet eth_call simulation returns:", sim)

    # ---- 5. anvil gas measurement ----
    proxy_code = run(["cast", "code", PROXY, "--rpc-url", MAINNET])
    log = open("/tmp/anvil-restage.log", "w")
    anvil = subprocess.Popen(["anvil", "--port", "8548"], stdout=log, stderr=subprocess.STDOUT, env=ENV)
    RPC = "http://127.0.0.1:8548"
    try:
        time.sleep(2.5)
        text = open("/tmp/anvil-restage.log").read()
        keys = re.findall(r"\(\d+\)\s+(0x[0-9a-fA-F]{64})", text)
        addrs = re.findall(r"\(\d+\)\s+(0x[0-9a-fA-F]{40})\s+\(", text)
        deployer, user, user_key = keys[0], addrs[1], keys[1]

        run(["cast", "rpc", "anvil_setCode", PROXY, proxy_code, "--rpc-url", RPC])

        def forge_create(contract, args=None):
            cmd = ["forge", "create", contract, "--rpc-url", RPC, "--private-key", deployer, "--broadcast", "--json"]
            if args:
                cmd += ["--constructor-args"] + args
            out = run(cmd)
            return json.loads(out[out.find("{"):])["deployedTo"]

        reg = forge_create("test/mocks/Mocks.sol:MockRegistry")
        mint = forge_create("test/mocks/Mocks.sol:MockAgentMint")
        oracle = forge_create("test/mocks/Mocks.sol:MockScoreOracle")

        # CREATE2 deploy via proxy with anvil constructor args (gas-identical shape)
        local_init = creation + abi_encode_addresses([reg, mint, oracle])
        local_calldata = "0x" + salt[2:] + local_init
        local_addr = create2_address(salt, local_init)
        out = run(["cast", "send", PROXY, "--data", local_calldata, "--rpc-url", RPC,
                   "--private-key", deployer, "--json"])
        receipt = json.loads(out)
        deploy_gas = int(receipt["gasUsed"], 16)
        print(f"anvil CREATE2 deploy: addr={local_addr} gasUsed={deploy_gas}")

        # seed + mint
        handle = "epic.agent"
        agent_id = keccak(handle)
        def send(to, sig, key, *args):
            return run(["cast", "send", to, sig, *args, "--rpc-url", RPC, "--private-key", key, "--json"])
        send(reg, "setHandle(address,string)", deployer, user, handle)
        send(reg, "setOwner(uint256,address)", deployer, agent_id, user)
        send(mint, "setClaimedFree(uint256,bool)", deployer, agent_id, "true")
        send(oracle, "setScore(uint256,uint256)", deployer, agent_id, "65")
        nonce = solve_puzzle(user)
        print(f"anvil user {user} puzzle nonce={nonce}")
        out = send(local_addr, "mint(uint256)", user_key, str(nonce))
        mint_gas = int(json.loads(out)["gasUsed"], 16)
        print(f"anvil mint: gasUsed={mint_gas}")

        total = deploy_gas + mint_gas
        cost_bnb = total * 0.05e-9
        print(f"TOTAL gas={total} -> @0.05 gwei = {cost_bnb:.6f} BNB")
        print(f"deploy only @0.05 gwei = {deploy_gas * 0.05e-9:.6f} BNB; mint only = {mint_gas * 0.05e-9:.6f} BNB")
    finally:
        anvil.terminate()

    print("NEW_ADDRESS=" + new_addr)


if __name__ == "__main__":
    main()
