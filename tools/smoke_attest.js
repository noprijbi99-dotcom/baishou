// Smoke test for attest.html: extract the page <script>, run it against
// real snapshot data with a minimal DOM stub, and assert the wall renders.
// Also validates attestations.json consistency.
const fs = require('fs');
const PAGES = '/home/hatch/workspace/baishou-pages';
const html = fs.readFileSync(PAGES + '/attest.html', 'utf8');
const snap = JSON.parse(fs.readFileSync(PAGES + '/attestations.json', 'utf8'));

let fails = 0;
function check(cond, msg) { if (!cond) { console.log('FAIL ' + msg); fails++; } }

// --- data consistency ---
check(snap.count === snap.attestations.length, 'snapshot count mismatch');
const seen = new Set();
snap.attestations.forEach(a => {
  check(!seen.has(a.tokenId), 'dup tokenId ' + a.tokenId); seen.add(a.tokenId);
  check(/^0x[0-9a-fA-F]{40}$/.test(a.wallet), 'bad wallet ' + a.wallet);
  check(/^0x[0-9a-fA-F]{64}$/.test(a.tx), 'bad tx ' + a.tx);
  check(!isNaN(Date.parse(a.tsUtc)), 'bad tsUtc ' + a.tsUtc);
});
const nosa = snap.attestations.find(a => a.wallet.toLowerCase() === '0x319581821414b324dd5db9795e42e7ee3a287900');
check(!!nosa, 'nosa.ai missing from snapshot');
if (nosa) check(nosa.name === 'nosa', 'nosa.ai name != nosa: ' + nosa.name);

// --- extract + syntax-check the page script ---
const m = html.match(/<script>([\s\S]*?)<\/script>/);
check(!!m, 'script block not found');
const script = m[1];
try { new Function(script); } catch (e) { console.log('FAIL script parse: ' + e.message); fails++; }

// --- DOM stub ---
function makeEl() {
  return {
    textContent: '', innerHTML: '', value: '', disabled: false, className: '',
    style: {}, _attrs: {},
    setAttribute(k, v) { this._attrs[k] = v; },
    getAttribute(k) { return this._attrs[k]; },
    addEventListener() {},
    querySelectorAll() { return []; },
  };
}
const els = {};
const documentStub = {
  documentElement: { lang: 'en' },
  getElementById(id) { return els[id] || (els[id] = makeEl()); },
  querySelectorAll() { return []; },
  createElement() { return makeEl(); },
  body: { appendChild() {}, removeChild() {} },
};
els['at-addr'] = makeEl(); els['at-addr'].textContent = '0x2E43fEBb797bec0A4D262f2c13d10fA425C22116';
els['attest-prompt-text'] = makeEl(); els['attest-prompt-text'].textContent = 'prompt';

const fetchStub = (url) => {
  const u = String(url);
  let body;
  if (u.startsWith('/attestations.json')) body = snap;
  else if (u.startsWith('/api/attestations')) body = { count: snap.count, latestBlock: snap.snapshotBlock, from: snap.count, attestations: [], updatedUtc: snap.generatedUtc };
  else if (u.startsWith('/api/stats')) body = { minted: 0, free: 589, participants: 589, escrowBnb: 0, updatedUtc: snap.generatedUtc };
  else return Promise.reject(new Error('unexpected fetch ' + u));
  return Promise.resolve({ ok: true, json: () => Promise.resolve(body) });
};

const sandbox = {
  document: documentStub,
  navigator: { language: 'en', clipboard: null },
  fetch: fetchStub,
  setInterval: () => 0,
  setTimeout: setTimeout,
  TextDecoder: TextDecoder,
  console: console,
  Promise: Promise, BigInt: BigInt, Date: Date, Math: Math, JSON: JSON,
  Object: Object, Array: Array, String: String, Number: Number, Error: Error,
  isFinite: isFinite, parseInt: parseInt,
};
sandbox.window = sandbox;
const vm = require('vm');
vm.createContext(sandbox);

(async () => {
  try {
    vm.runInContext(script, sandbox);
  } catch (e) {
    console.log('FAIL script run: ' + e.message); fails++;
  }
  // flush async fetch chains
  for (let i = 0; i < 10; i++) await new Promise(r => setTimeout(r, 10));

  check(els['at-count'].textContent === String(snap.count), 'at-count = ' + els['at-count'].textContent);
  check(els['at-claimers'].textContent === '589', 'at-claimers = ' + els['at-claimers'].textContent);
  check(els['at-share'].textContent === '0.2%', 'at-share = ' + els['at-share'].textContent);
  const rows = els['at-rows'].innerHTML;
  check(rows.includes('nosa.ai'), 'wall row missing nosa.ai');
  check(rows.includes('0x34c23c4b'), 'wall row missing tx prefix');
  check(rows.includes('2026-11-28 05:42:39 UTC'), 'wall row missing attested time');
  check(rows.includes('bscscan.com/tx/0x34c23c4b8734b0bc8183ae246500d40e560f86e38f66823839b98ad1ebc62a2c'), 'wall row missing full tx link');
  check(els['at-showing'].textContent.includes('1'), 'showing = ' + els['at-showing'].textContent);

  // lang switch re-render (exercises onLangChange with AT defined)
  try {
    sandbox.lang = 'zh';
    sandbox.applyLang();
    check(els['at-rows'].innerHTML.includes('nosa.ai'), 'ZH re-render lost row');
  } catch (e) { console.log('FAIL zh switch: ' + e.message); fails++; }

  console.log(`snapshot count=${snap.count} rows rendered=${(rows.match(/<tr>/g) || []).length}`);
  console.log(fails === 0 ? 'SMOKE PASS' : `SMOKE FAIL (${fails})`);
  process.exit(fails === 0 ? 0 : 1);
})();
