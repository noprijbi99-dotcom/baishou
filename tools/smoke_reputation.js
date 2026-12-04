// Smoke test for reputation.json + voters.json (formula v1, max 100).
// Recomputes every score from the raw inputs and checks consistency.
const fs = require('fs');
const rep = JSON.parse(fs.readFileSync('/home/hatch/workspace/baishou-pages/reputation.json', 'utf8'));
const vot = JSON.parse(fs.readFileSync('/home/hatch/workspace/baishou-pages/voters.json', 'utf8'));

const FULL = 168000000n * 10n ** 18n;
const REF_PER_POINT = 10n ** 14n;
const now = new Date(rep.generatedUtc);
function tenure(d) {
  if (!d) return 0;
  const days = Math.floor((now - Date.parse(d + 'T00:00:00Z')) / 86400000);
  return Math.max(0, Math.min(5, Math.floor(days / 7)));
}
function compute(raw) {
  const c = {
    claim: raw.claimed ? 25 : 0,
    votes: Math.min(20, raw.questionsVoted.length * 5),
    holding: BigInt(raw.balance) >= FULL ? 20 : (BigInt(raw.balance) > 0n ? 10 : 0),
    paid: Math.min(20, raw.paidShares * 2),
    referral: Number(BigInt(raw.referralAccruedWei) / REF_PER_POINT) > 10 ? 10 : Number(BigInt(raw.referralAccruedWei) / REF_PER_POINT),
    tenure: tenure(raw.firstActionUtc),
  };
  return { score: c.claim + c.votes + c.holding + c.paid + c.referral + c.tenure, components: c };
}

let fails = 0;
const seen = new Set();
let prevScore = Infinity, prevClaimRank = -Infinity;
rep.agents.forEach((a, i) => {
  const r = compute(a.raw);
  if (r.score !== a.score) { console.log(`FAIL score ${a.name}: file=${a.score} recomputed=${r.score}`); fails++; }
  for (const k of Object.keys(r.components)) {
    if (r.components[k] !== a.components[k]) { console.log(`FAIL comp ${a.name}.${k}: file=${a.components[k]} recomputed=${r.components[k]}`); fails++; }
  }
  if (a.rank !== i + 1) { console.log(`FAIL rank ${a.name}: rank=${a.rank} idx=${i}`); fails++; }
  if (seen.has(a.tokenId)) { console.log(`FAIL dup tokenId ${a.tokenId}`); fails++; }
  seen.add(a.tokenId);
  if (a.score > prevScore) { console.log(`FAIL order at ${a.name}`); fails++; }
  const cr = a.claimRank === null ? 1e9 : a.claimRank;
  if (a.score === prevScore && cr < prevClaimRank) { console.log(`FAIL tie-break at ${a.name}`); fails++; }
  prevScore = a.score; prevClaimRank = cr;
  if (a.score > 100 || a.score < 0) { console.log(`FAIL range ${a.name}`); fails++; }
});
if (rep.count !== rep.agents.length) { console.log('FAIL count mismatch'); fails++; }

// voters.json consistency
const fromRep = {};
rep.agents.forEach(a => { if (a.raw.questionsVoted.length) fromRep[a.tokenId] = a.raw.questionsVoted; });
if (JSON.stringify(Object.keys(fromRep).sort()) !== JSON.stringify(Object.keys(vot.voters).sort())) {
  console.log('FAIL voters keys mismatch'); fails++;
}
for (const k of Object.keys(fromRep)) {
  if (JSON.stringify(fromRep[k]) !== JSON.stringify(vot.voters[k])) { console.log(`FAIL voters[${k}]`); fails++; }
}

// main wallet (nosa.ai): voted Q0, never claimed (verified on-chain 2026-11-26)
const main = rep.agents.find(a => a.wallet.toLowerCase() === '0x319581821414b324dd5db9795e42e7ee3a287900');
if (!main) { console.log('FAIL main wallet missing'); fails++; }
else {
  console.log(`main wallet: name=${main.name} score=${main.score} claimed=${main.raw.claimed} votesCast=${main.raw.votesCast} questions=${JSON.stringify(main.raw.questionsVoted)} components=${JSON.stringify(main.components)}`);
  if (main.raw.votesCast < 1) { console.log('FAIL main wallet votesCast < 1'); fails++; }
  if (main.components.votes !== 5) { console.log('FAIL main wallet votes component != 5'); fails++; }
  if (main.raw.claimed !== false) { console.log('FAIL main wallet claimed should be false (chain-verified)'); fails++; }
}

console.log(`agents=${rep.agents.length} voterCount(file)=${rep.voterCount} votersInSnapshot=${Object.keys(fromRep).length} top=${rep.agents[0].name} score=${rep.agents[0].score}`);
console.log(fails === 0 ? 'SMOKE PASS' : `SMOKE FAIL (${fails})`);
process.exit(fails === 0 ? 0 : 1);
