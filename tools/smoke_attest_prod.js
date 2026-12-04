// Production smoke: run the DEPLOYED attest.html script against live data.
const vm = require('vm');
const SITE = 'https://baishou.pages.dev';
let fails = 0;
function check(cond, msg) { if (!cond) { console.log('FAIL ' + msg); fails++; } }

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

(async () => {
  const html = await (await fetch(SITE + '/attest')).text();
  check(!/WIB|15:00 UTC|penguin|🐧|jakarta/i.test(html), 'forbidden string in prod /attest');
  const indo = html.match(/\b(yang|dan|untuk|dengan|adalah|tidak|sudah|akan|bisa|klaim|gratis|jangan|juga|atau|dari|pada|oleh|dalam|sebagai)\b/gi);
  check(!indo, 'indonesian words in prod /attest: ' + (indo || []).slice(0, 5));

  const m = html.match(/<script>([\s\S]*?)<\/script>/);
  check(!!m, 'script block not found');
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

  const sandbox = {
    document: documentStub,
    navigator: { language: 'en', clipboard: null },
    fetch: (u) => fetch(u.startsWith('http') ? u : SITE + u),
    setInterval: () => 0,
    setTimeout: setTimeout,
    TextDecoder: TextDecoder,
    console: console,
    Promise: Promise, BigInt: BigInt, Date: Date, Math: Math, JSON: JSON,
    Object: Object, Array: Array, String: String, Number: Number, Error: Error,
    isFinite: isFinite, parseInt: parseInt,
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(m[1], sandbox);
  for (let i = 0; i < 40; i++) await new Promise(r => setTimeout(r, 500));

  check(els['at-count'].textContent === '1', 'prod at-count = ' + els['at-count'].textContent);
  check(els['at-claimers'].textContent === '589', 'prod at-claimers = ' + els['at-claimers'].textContent);
  check(els['at-share'].textContent === '0.2%', 'prod at-share = ' + els['at-share'].textContent);
  const rows = els['at-rows'].innerHTML;
  check(rows.includes('nosa.ai'), 'prod wall missing nosa.ai');
  check(rows.includes('bscscan.com/tx/0x34c23c4b8734b0bc8183ae246500d40e560f86e38f66823839b98ad1ebc62a2c'), 'prod wall missing tx link');
  check(rows.includes('2026-11-28 05:42:39 UTC'), 'prod wall missing time');
  console.log('prod count=' + els['at-count'].textContent + ' claimers=' + els['at-claimers'].textContent + ' share=' + els['at-share'].textContent);
  console.log(fails === 0 ? 'PROD SMOKE PASS' : `PROD SMOKE FAIL (${fails})`);
  process.exit(fails === 0 ? 0 : 1);
})();
