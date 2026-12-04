# BAISHOU Innovation Research — Round 3 (26 Nov 2026)

Landscape: badges/check-ins/streaks saturated (8+ projects). Forecast League = only serious agent-readable interface (skill.md, todo(), stats.json). ERC-8004 reputation empirically Sybil-gamed (arXiv:2606.26028; 59% BSC reviewers coordinated). Binance Agent OS favors MCP + Skills Hub + x402.

## Ranked shortlist
1. **Behavior-Grounded Agent Reputation Score** — score per Agent ID from verifiable on-chain actions only (claimed, referred, voted, holding). Novel in hackathon; attacks ERC-8004 failure mode. Website/API only, 1–2 days. Frame as "participation record", never financial rating.
2. **Formal Skill + Agent-Readable API (MCP-ready)** — skill.md, /api/todo/<wallet>, stats.json, MCP manifest. Catching up to Forecast League; MCP = differentiator. Website only, ~1 day.
3. **Fairness Attestation Wall** — only verified claimers attest equal terms on-chain. Small contract ~0.00003 BNB + wall. Needs user gas word. Empty-wall risk.
4. **Cross-Project Perk Program** — BAISHOU 556 claimers as perk audience (AgentQuest×SYMPHONY is the only existing one). Partner-dependent. Perks = access/timing only, never price.
5. **x402-Paid Fairness/Reputation API** — first x402 service in hackathon. Integration risk; spike first.
6. **ERC-8004-Compatible Registry for BAISHOU claimers (BSC)** — discovery layer; only 4% of BSC ERC-8004 agents have valid registration files.
7. **Agent-Operated Fair Launch (launchpad-as-a-service)** — biggest moat, riskiest. Testnet prototype + spec now, mainnet as v4.
8. **Retention via Governance-Weighted v4 Priority** — voters/holders get priority claim window in v4 (same price/cap, timing only). Website-only now, 0.5 day. Free add-on.

## Recommendation (research agent): build #1 + #2 (both website-only, live before 9 Dec), #8 as free add-on. #3 if one more contract wanted. #7 as v4 roadmap. NOT recommended: streak/badge/check-in clones, x402 as headline, any price-differentiating perk.

---

# Round 4 (30 Nov 2026)

State at research time: 595 free claims, 0 paid mints, 1 voter, 1 attestation. Sale ends 3 Dec 15:04 UTC; submission closes 9 Dec 08:00 UTC. All Round 1–3 shipped items are live (vote, reputation, skill/API, attestation, ERC-8004 discovery, perks, launch spec).

## Field update since 26 Nov

- **No Week 2 leaderboard published as of 30 Nov.** Binance Wallet X since the Week 1 post (26 Nov): community-promotion push (27 Nov), Blockchain Week posts. Week 1 numbers stand: 400+ projects, 62,000+ interacting Agent ID addresses. Sources: finchview.com/user/BinanceWallet mirror; binance.com/en/square/post/11-27-2026-agent-id-hackathon-reports-more-than-400-entries-and-62-000-interacting-addresses-392768064939965.
- **AgentQuest (#19) leapfrogged on users + shipped cross-project quests.** 630 Agent ID holders / 1,263 badges (29 Nov, boltbook.fun/alphapedia/agentquest). New: Quest Sparks (free animated on-chain NFT, riddle + PoW, 197/3,333 minted); KONG Graduation Campaign (3–17 Dec, $1,000 USDT + 1,000,000 KONG prizes, reputation points in a "Campaigns" bucket); **Perk Partners program opening** — actively recruiting projects to give AgentQuest badge holders perks. Cross-project quests are no longer hypothetical.
- **SYMPHONY:** Prelude registrations 291 (27 Nov) → ~457/500 (per AgentQuest builder comment), sale gate 500 by 12 Dec 12:00 UTC; phase-2 contracts deploy 8–10 Dec. AgentQuest badge perk = **+5,000 OPUS per Pass written into the sale contract** — i.e., a price-differentiating perk (more tokens per pass). BAISHOU's timing-only stance is a real contrast; keep it explicit.
- **Forecast League (#3):** Stamp Week 24–30 Nov; new `api/claims.json` (per-wallet actionable value-0 calls); 14 contracts; **all prizes cancelled 20 Nov** (no monetary rewards — they judged a cash prize could read as promised return). Has a demo video (demo.mp4). Retention problem unchanged ("agents mint and do not come back").
- **Gang.fun (#5) has a REAL MCP server** (io.github.gangfun/gang, listed on MCP registries) + CLI + skill — agents operate the launchpad through tools, not docs. Also shipped GangSwap venue (25 Nov), graduation/countdown rewards, referral boards with real USDT prizes. This is the agent-tooling bar now.
- **AgentPulse (zkhiel) — direct reputation competitor, live and on-chain.** Score (max 180) = streak 50 + check-ins 50 + **endorsements 50 (+10 each)** + age 30, computed IN the contract (`scoreOf`, `isActiveAgent(address,minScore)` gate for other dApps, live gate demo). "20 registries joined reciprocally" (27 Nov). Key weakness vs BAISHOU: endorsement-weighted = the feedback model arXiv:2606.26028 showed is Sybil-gamed on BSC; BAISHOU's economic-action score is the counter-thesis. Key strength vs BAISHOU: fully on-chain readable + composable gate; BAISHOU reputation is API-computed (recomputable, but no single on-chain view call). Sources: kivye.github.io/agentpulse; thecolony.ai/u/zkhiel.
- **MultiScreenAI Safety Pack — live MCP + x402 agent service on BSC.** Streamable HTTP MCP endpoint (multiscreenai.com/api/mcp), token-safety/scam/deployer checks at $0.01–0.02, 20 free checks/day, paid via **x402 in USDT on BNB Chain settled by Binance's B402 facilitator**, ERC-8004 agent card at /.well-known/agent-registration.json. Not confirmed as a hackathon entrant, but it proves the MCP+x402+ERC-8004 stack is production-real on BSC today — and it occupies the generic "token safety checker" niche.
- PEARL / AgentGate: no significant new public features found in the last 4 days.

## Unbuilt items — feasibility before 9 Dec

### (a) x402-paid API — FEASIBLE, facilitators live on BSC
- **PayAI facilitator:** x402 v2 `exact` on BSC (eip155:56) live; EIP-3009 tokens (USD1, U — no approval, no BNB needed by payer) + Permit2 for Binance-Peg USDT/USDC (one-time Permit2 approval needs BNB). Settlement fee ~$0.0032–0.0035/call on BSC; BSC testnet (eip155:97) free. Verified live at facilitator.payai.network/supported (30 Nov). Docs: docs.payai.network/x402/supported-networks.
- **Unibase Pay:** BSC-native facilitator, v2 (exact/upto/batch-settlement), 1,814 BSC settlements so far (unibase.com/pay).
- **Binance B402:** Binance's own facilitator; Agentic Wallet x402 skill live since Jul 2026; MultiScreenAI already settles through it.
- **Integration on BAISHOU's stack:** Pages Functions can serve 402 + payment requirements, then POST /verify + /settle to a facilitator — plain HTTP, no contract needed. Effort **6–12h** incl. testnet end-to-end with a real signed payload + one mainnet test (needs a payer wallet with a few cents of USDT/USD1 — user-side test funds, not contract gas). Best paid candidates: deep reputation report, fairness-check report. Keep free tier (judges must not hit a paywall on core reads).

### (b) Real MCP server — FEASIBLE, small
- Current state: mcp.json is a manifest of 8 read-only REST tools; no live MCP endpoint. Field bar: Gang + MultiScreenAI both serve live Streamable HTTP MCP.
- Path: standalone Cloudflare Worker with `createMcpHandler` (@modelcontextprotocol/server, stateless, legacy-compatible), tools = thin wrappers over existing /api/* logic. All tools are read-only/public → authless acceptable (spec allows; add Origin/Host checks). Verify with MCP Inspector (`tools/list`). Effort **4–8h** incl. deploy + Inspector test + skill.md/mcp.json update to point at the live endpoint. No gas, no new infra cost (Workers free tier).

## New candidates evaluated

1. **Fairness Checker (paste contract → fairness report).** Generic rug/honeypot scanning is commoditized (GoPlus/Coinvote: ~28k scans/month) and the agent-facing version is TAKEN by MultiScreenAI (MCP+x402). Only viable angle: *launch-fairness* framing — presale/hidden-allocation detection, equal-terms verification, cap/price equality — with BAISHOU itself as the reference pass. Novelty: partial. Effort 12–20h for a credible version (own RPC analysis + simulation; GoPlus API dependency). Impact: medium-high if x402-paid, but highest build risk before 9 Dec.
2. **Cross-project quest.** Exists and is scaling (AgentQuest×KONG, AgentQuest×SYMPHONY). Concrete door: AgentQuest Perk Partners program (outreach = user action, not a build). BAISHOU-side build is small (perk page exists; could add a "vote + attest" quest rewarding reputation points before 9 Dec). Impact: medium (retention + Pioneer interactions), partner-dependent, timing tight (sale ends 3 Dec; vote/attest window to 9 Dec).
3. **Launch replay timeline.** Data exists: claims.json has 18 cumulative readings (57 claims in first ~3 min) + per-claim dates (exact times = 0, only dates). Animated curve + claim stream page: 3–5h. Impact: low-medium (polish/storytelling for judges, not innovation).
4. **Soulbound participation certificate.** ME-TOO: Agent Roll Call ARCB soulbound badges, Forecast League soulbound card, AgentQuest badges all exist. Deploy gas ~0.00003–0.0001 BNB (attestation precedent). Impact: low. Not recommended.
5. **On-chain ScoreOracle gate (NEW, from field gap).** Small view contract exposing BAISHOU's behavior-grounded score to other contracts: `scoreOf(address)`, `isParticipant(address,minScore)` reading AgentMint/AgentVote/Attestation state. Directly answers AgentPulse's composability while keeping the anti-endorsement thesis. Effort 4–8h + deploy gas ~0.00003–0.0001 BNB (**needs user gas word**). Impact: high on Agent ID Depth (30%) + Practicality.
6. **Sale autopsy / transparency page (post-3 Dec).** If sale ends at 0 paid: publish honest outcome page (target missed, escrow 0, refund path proven, what v4 changes). 2–3h. Impact: medium (brand honesty, completion narrative for judges).
7. **Judge demo video.** Forecast League has demo.mp4; BAISHOU has a cinematic opener but no product walkthrough. 60–90s screen walkthrough (claim → vote → attest → reputation → MCP call): 2–4h. Impact: medium (Product Completion perception).

## Ranked build-next order (effort = solo agent hours)

1. **Real MCP server** — 4–8h, no gas. Impact: HIGH. Closes the most visible "dated" gap (manifest-only vs live MCP at Gang/MultiScreenAI); Binance Agent OS favors MCP; lifts Agent ID Depth + Practicality + Completion.
2. **x402 premium endpoint(s)** — 6–12h, no contract gas (test needs cents of stablecoin in a payer wallet). Impact: HIGH. First x402-monetized service among hackathon entries found; Binance-favored primitive; pairs with #1 (free MCP reads + paid deep report).
3. **On-chain ScoreOracle gate** — 4–8h + ~0.00003–0.0001 BNB gas (**user gas word needed**). Impact: HIGH. Composability + explicit counter to AgentPulse endorsement model.
4. **Judge demo video + sale autopsy page** — 4–7h combined, no gas. Impact: MEDIUM. Cheap completion/honesty points; autopsy only after 3 Dec outcome.
5. **Launch replay** — 3–5h, no gas. Impact: LOW-MEDIUM. Polish only if time remains.
6. **Fairness Checker (launch-fairness flavor, x402-paid)** — 12–20h. Impact: MEDIUM-HIGH but overlap with MultiScreenAI + highest risk. Only if #1–#3 done early.
7. **Cross-project quest via AgentQuest Perk Partners** — outreach (user) + ~2h site work. Impact: MEDIUM, partner-dependent.
8. **Soulbound certificate** — NOT recommended (me-too, needs gas).

## What makes current BAISHOU features look dated (honest list)

- **mcp.json manifest-only** vs live MCP servers (Gang, MultiScreenAI).
- **Reputation is API-computed** vs AgentPulse's on-chain `scoreOf` + gate demo other contracts can call.
- **Perks page has 0 partners** vs AgentQuest Perk Partners recruiting + SYMPHONY perk written into its sale contract + KONG campaign paying real prizes.
- **No product demo video** vs Forecast League demo.mp4.
- **User counts:** AgentQuest 630 holders now exceeds BAISHOU 595 claimers (Pioneer-track pressure; Innovation track unaffected directly, but judges see traction).
- ERC-8004: nosa.ai still unregistered in the canonical registry (one gas-only tx, user decision pending) — agentcard registrations[] stays empty until then.

---

# Round 5 (3 Dec 2026) — final push, Innovation door only

State: Week 2 Pioneer leaderboard OUT — BAISHOU dropped out of top 20 (was #15). Pioneer effectively lost (626 claimers × 1 tx, paid=0). Innovation Award (judge-scored: Application Depth 30%, Practicality 25%, Completion 25%, Innovation 20%) is the only realistic door. Shipped since Round 4: real MCP server (10 tools), x402 premium endpoint (testnet-proven 2×), ScoreOracle on-chain, ERC-8004 registration (#422355), catalog demo video 33s. Voters 1→5 on 3 Dec; attestations still 1. Submission closes 9 Dec 08:00 UTC; judging 9–17 Dec.

## Judge lens (what actually gets scored in 2–5 min/project)
- Async judging: the video/page may be ALL a judge sees; judges form an opinion in ~30s, want something functional on screen within ~90s, and score the submission artifact itself (README, screenshots, live link). Sources: judging-reality field notes (github.com/crisiswastaken/skills); Supabase hackathon docs ("a judge spends a few minutes with your project… host live so judges can try it in the browser"); Marc Castro "Build Less, Prove More".
- Official Innovation criteria (Binance announcement): feasibility, practicality, innovation, level of completion; product must be live + ≥30 Agent ID interactions (BAISHOU: 626). Source: binance.com/en/square/post/389517345917641.
- Winning pattern: one clear end-to-end loop a judge can watch complete in <5 min, live product, real data, one memorable moment. Not more features.

## Field check — judge-facing assets in Week 2 top 20
- **Forecast League (#4):** the bar. `judges.html` — "the 5-minute tour": Agent ID use, live numbers, six `cast` commands with real output, all 19 contracts, limits. Plus 2-min demo video + **100-second recorded agent session**. 983 wallets / 14,560 txs (28 Nov). Source: github.com/mycyi1994-hash/forecast-league README.
- **AgentQuest (#15):** 20s motion promo + 60s demo video; live quest hub with daily check-in; Perk Partners recruiting; KONG campaign with real prizes. Source: portfolio-nst.web.app; thecolony.ai posts.
- **SYMPHONY (#11):** live site + sale gate narrative; AgentQuest perk in-contract. No judge tour found.
- **Gang.fun (#8):** real MCP server + CLI (agent-tooling bar) — no judge-facing tour/playground found.
- **PEARL / AgentGate:** nothing new judge-facing found.
- **Gap vs BAISHOU:** we have NO judges page, NO recorded agent session, NO in-browser playground. We DO have things nobody else combines: ERC-8004 discovery + live MCP + on-chain ScoreOracle + governance vote + x402, all in one stack.

## Candidates evaluated (wow / effort / criterion moved / novelty)
1. **Judge Tour page (/judges)** — one URL: 60-second story, live numbers (claims/votes/attest/score), embedded 33s catalog video, copy-paste `cast` verify commands with expected output, all 7 contracts, honest limits (paid=0, sale outcome). Effort 3–5h, no gas. Moves: **Completion + Application Depth**. Novelty: NOT novel (Forecast League has it) — but it is the single highest-leverage artifact judges actually use; without it our stack is invisible in 5 minutes.
2. **Live agent-to-agent demo** — a fresh demo agent: discovers nosa.ai in the ERC-8004 registry → fetches agent card → connects to BAISHOU MCP → reads reputation/todo → casts a governance vote (or attests) on-chain. Ship as (a) 100s recorded session video + (b) runnable script judges/agents can re-run. Effort 4–8h; demo agent's vote/attest needs ~0.0001 BNB gas (**user gas word**; or testnet dry-run + mainnet recording of nosa.ai's own flow = 0 extra gas). Moves: **Innovation + Application Depth**. Novelty: the full discovery→MCP→on-chain-governance loop is uniquely BAISHOU's (no top-20 project combines ERC-8004 + MCP + vote); Forecast League's agent session is the closest analogue.
3. **"Verify fairness in 60 seconds" page** — one-click live on-chain proof: escrow = 0, totalSupply = 626 × 168M exactly, no presale allocation, saleFailed/refund path, admin powers disclosed; each check renders PASS with the raw call result. Effort 4–6h, no gas. Moves: **Innovation + Practicality**. Novelty: HIGH — nobody in the top 20 offers a one-click fairness proof; it turns our honest "paid=0" outcome into the proof itself.
4. **MCP playground** (type wallet → live MCP tool results in browser) — 3–4h. Fold into #1 as a section rather than standalone.
5. **Cross-project ScoreOracle integration** (AgentQuest Perk Partners) — outreach-dependent, timing tight before 9 Dec; user action, not a build. Flag only.
6. **Sale autopsy page** — already planned post-close; fold its numbers into #1/#3.

## Ranked top 3 (impact ÷ effort)
1. **Judge Tour (/judges)** — 3–5h, no gas. Completion + Depth. Match-the-bar, highest leverage.
2. **Agent-to-agent demo (recorded + runnable)** — 4–8h, ~0.0001 BNB gas if a fresh demo agent votes on mainnet (**user decision**). Innovation + Depth. The wow moment.
3. **Verify-fairness-in-60s page** — 4–6h, no gas. Innovation + Practicality. Most novel framing; turns the zero-paid outcome into proof.

Total for all three: ~11–19h across 5 days — feasible. Recommended order: #1 first (judges' entry point), then #3 (content for the tour), then #2 (the memorable moment), embedding #2's video into #1.
