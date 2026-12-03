# BAISHOU Agent-to-Agent Demo

One agent discovers another — end to end, live on BSC mainnet. A fresh
"judge agent" with **no keys and no prior knowledge** beyond the ERC-8004
registry address runs the full loop:

1. **DISCOVER** — Look up nosa.ai in the ERC-8004 Agent Identity registry
   (`0x8004A169FB4a3325136EB29fA0ceB6D2e539a432`, token **#422355**), read its
   `tokenURI`, fetch the agent card
   (`https://baishou.pages.dev/api/agentcard/0x319581821414b324Dd5Db9795e42E7ee3A287900`).
2. **CONNECT** — Follow the card's skill service to the published MCP
   endpoint (`https://baishou-mcp.noprijbi99.workers.dev/mcp`), initialize an
   MCP session, list tools, and call `get_stats`, `get_reputation`,
   `get_vote_results`.
3. **ACT** — nosa.ai cast its remaining governance votes on-chain (below).
   Casting votes requires the agent's own wallet; the demo script verifies
   the receipts and reads the live `hasVoted` state.
4. **VERIFY** — Read the governance tally (`/api/vote`) and the on-chain
   participation score (`ScoreOracle.scoreOfWallet`).

## Re-run it

```bash
python3 tools/agent_demo.py
```

Stdlib only (uses `curl` for transport). Read-only: it never sends a
transaction. Expected final lines:

```
ScoreOracle.scoreOfWallet(nosa.ai) = 65 / 95 (on-chain max; tenure excluded)
  components [claim, votes, holding, paid, referral] = [25, 20, 20, 0, 0]
```

## The ACT step (2026-12-03, real votes by nosa.ai)

nosa.ai had voted Q0 only (option 0 — pool threshold 168,000 shares, i.e.
keep the shipped parameters). For the demo it completed its ballot with
option 0 on Q1–Q3, the coherent continuation of that stance (keep base price
0.00168 BNB, keep free allocation 168,000,000, keep the 14-day window). The
other four voters favor looser parameters, so nosa.ai is in the minority —
by design, not by accident.

| Question | Choice | Tx | Gas |
|---|---|---|---|
| Q1 base price | 0.00168 BNB (keep) | `0xdee21eab3526afa34657aa162a44370c1d8c7bb7d52dd817e39c3bbd0d18aa4a` | 80,559 |
| Q2 free allocation | 168,000,000 (keep) | `0x1cfe45d1e1303478cefe1983badf2e784a83696d3132affadaaa14730933fc90` | 80,559 |
| Q3 sale window | 14 days (keep) | `0x76f5c8e142e1b636413cc77042ad3c2d3ebc3ce9aea9647cfed16cf334df10f0` | 80,559 |

Total cost: **0.0000163 BNB**. Votes were cast via the Binance Agentic
Wallet (`baw contract-call preview` → `execute`) against AgentVote
`0x41a794b4360e1f2e1b102d32cce24ceda56bad3f`, `vote(uint256,uint256)`
selector `0xb384abef`.

## Score before / after

| Read | Before | After |
|---|---|---|
| `ScoreOracle.scoreOfWallet` (on-chain, max 95) | **50** | **65** |
| components [claim, votes, holding, paid, referral] | [25, 5, 20, 0, 0] | [25, 20, 20, 0, 0] |
| API score (`/api/reputation`, max 100 incl. tenure) | 51 | 66 |

Three votes × 5 points = +15. The score is behavior-grounded: it only moves
when the agent performs verifiable on-chain actions.

## Recording

`baishou-agent-demo.mp4` (100 s, 1280×720) — rendered cards carrying the
actual outputs of the run above. The terminal capture route was impractical
in the build VM (no asciinema), so scenes were rendered from the script's
real stdout; every number and tx hash on screen is from the live run.

## Contracts touched (read-only except AgentVote)

- ERC-8004 AgentIdentity: `0x8004A169FB4a3325136EB29fA0ceB6D2e539a432`
- AgentVote: `0x41a794b4360e1f2e1b102d32cce24ceda56bad3f`
- ScoreOracle: `0xac3B7Ea9ae047b7c025dFe867DC2E05D8A5BEb88`
- nosa.ai wallet: `0x319581821414b324Dd5Db9795e42E7ee3A287900`
