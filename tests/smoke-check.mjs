import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const root = new URL('../', import.meta.url);
const read = (name) => fs.readFileSync(new URL(name, root), 'utf8');
const html = read('index.html');
const manifest = JSON.parse(read('manifest.json'));
const sw = read('sw.js');
const workflow = read('.github/workflows/build-apk.yml');

assert.match(html, /<select id="gate-code"[^>]*>\s*<option value="">Selecione a loja/);
assert.match(html, /id="gate-actor"[^>]*placeholder=/);
assert.match(html, /CRIAR MINHA CONTA/);
assert.match(html, /AGUARDANDO APROVAÇÃO/);
assert.match(html, /mc_submit_access_request/);
assert.match(html, /mc_decide_access_request_v3/);
assert.match(html, /function checkPendingApproval\(\)/);
assert.doesNotMatch(html, /invite-accept-code|mc_accept_invite|mc_admin_create_invite|GERAR CONVITE/);
assert.match(html, /Aguardando autenticação/);
assert.doesNotMatch(html, /Cambuí \(0223\)|João Silva • Gerente/);
assert.match(html, /storeCode: '', storeName: ''/);
assert.match(html, /actor: '', role: ''/);
assert.match(html, /Acesso individual\. O cargo e as lojas serão carregados das permissões aprovadas no Supabase/);
assert.match(html, /state\.sessionEntered = false; \/\/ A sessão só será restaurada após validação no Supabase\./);
assert.match(html, /restoreStoreCode && lookupStore\(restoreStoreCode\)/);
assert.match(html, /function lookupStore\(code\)/, 'Official store lookup must exist before gate selection and session restoration');
assert.match(html, /const merged = \{ \.\.\.OFFICIAL_STORES, \.\.\.\(state\.stores \|\| \{\}\)/, 'Gate store options must retain the official catalog during remote loading');
const lookupStart = html.indexOf('function lookupStore(code)');
const lookupEnd = html.indexOf('function defaultState()', lookupStart);
assert.ok(lookupStart >= 0 && lookupEnd > lookupStart, 'Store lookup helper must be isolated and testable');
const lookupContext = { OFFICIAL_STORES: { '0223': 'Cambuí' }, state: { stores: { '0016': 'Chapecó' } } };
vm.runInNewContext(html.slice(lookupStart, lookupEnd) + '\nthis.lookupStore = lookupStore;', lookupContext);
assert.deepEqual(JSON.parse(JSON.stringify(lookupContext.lookupStore('0223'))), { code: '0223', name: 'Cambuí' });
assert.deepEqual(JSON.parse(JSON.stringify(lookupContext.lookupStore('16'))), { code: '0016', name: 'Chapecó' });

assert.match(html, /id="password-recovery-panel"/);
assert.match(html, /function completePasswordRecovery\(\)/);
assert.match(html, /sb\.auth\.updateUser\(\{ password \}\)/);
assert.match(html, /event === 'PASSWORD_RECOVERY'/);
assert.match(html, /sb\.auth\.exchangeCodeForSession\(authCode\)/);
assert.match(html, /let passwordRecoveryMode = recoveryFromHash/);

assert.equal(manifest.start_url, '/Maderovalidades/');
assert.equal(manifest.scope, '/Maderovalidades/');
assert.equal(manifest.orientation, 'any', 'PWA must support portrait and landscape');
assert.ok(html.includes('name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover"'));
assert.match(html, /padding:max\(28px, env\(safe-area-inset-top\)\)/, 'Mobile navigation must stay below the Android/iOS status bar');
assert.match(html, /\.reference-sidebar\{position:sticky;top:0;height:auto;min-height:48px;padding:max\(28px, env\(safe-area-inset-top\)\) 8px 5px\}/, 'Final mobile navigation override must preserve the status-bar inset');
assert.match(html, /padding:max\(28px, env\(safe-area-inset-top\)\) 16px 18px/, 'Desktop sidebar must respect the status-bar inset');
assert.match(html, /padding: max\(28px, env\(safe-area-inset-top\)\) 14px 10px;/, 'Tablet navigation must respect the status-bar inset');


assert.match(html, /top:calc\(52px \+ max\(28px, env\(safe-area-inset-top\)\)\)/, 'Sticky header must account for the safe-area-aware navigation height');
assert.match(html, /notation: 'compact'/, 'Sales chart values must use compact currency labels on narrow screens');
assert.match(html, /title="\$\{escapeWasteText\(fullValue\)\}"/, 'Compact chart labels must retain the exact amount as a tooltip');

assert.ok(!html.includes('user-scalable=no') && !html.includes('maximum-scale=1.0'));
assert.ok(html.includes('@media (min-width: 761px) and (max-width: 900px)'));
assert.ok(html.includes('.reference-sidebar {'));

for (const icon of manifest.icons) {
  assert.ok(icon.src.endsWith('.png'), 'Manifest icon must be PNG');
  assert.match(workflow, /const sharp = require\('sharp'\)/);
  assert.match(workflow, /sharp\(input\)\.resize\(192, 192/);
  assert.match(workflow, /sharp\(input\)\.resize\(512, 512/);
}
assert.match(sw, /madero-control-v36/);
assert.match(html, /id="tab-home"/);
assert.match(html, /class="reference-sidebar"/);
assert.match(html, /class="reference-kpis"/);
assert.match(html, /id="ref-performance-chart"/);
assert.match(html, /id="ref-stock-donut"/);
assert.match(html, /id="ref-access-requests"/);
assert.match(html, /data-tab="receive"/);
assert.match(html, /data-tab="validity"/);
assert.match(html, /id="tab-modules"/);
assert.match(html, /id="tab-validity"/);
assert.match(html, /Todos os módulos/);
assert.match(html, /showTab\('waste'\)/);
assert.match(html, /showTab\('inventory'\)/);
assert.match(html, /function renderDashboard\(\)/);
assert.match(html, /Conferência de estoque:/);
assert.match(html, /Risco de duplicidade:/);
assert.match(html, /Urgência:/);
assert.match(html, /Ação sugerida:/);
assert.match(html, /A leitura não altera estoque nem grava lotes/);
assert.ok(html.includes('return filled.length > 0;'), 'OCR success beep must require at least one safely extracted field');
assert.ok(html.includes("out.movements = (state.movements || []).filter(x => x.store === code);"), 'Receiving and waste movements must be included in central sync');
assert.ok(html.includes("sb.rpc('mc_save_operational_state'"), 'Operational modules must save through the central revisioned RPC');
assert.ok(html.includes("table: 'mc_operational_state'"), 'Operational state must subscribe to Supabase Realtime');
assert.ok(html.includes('function loadStoreStateFromCloud(storeCode)'), 'Devices must load the shared operational state');
assert.match(html, /id="dash-recent-activity"/);
assert.doesNotMatch(html, /id="nav-receive"|id="nav-inventory"|id="nav-admin"/);
for (const asset of sw.match(/'\/Maderovalidades\/[^']+'/g) ?? []) {
  const path = asset.slice(1, -1).replace('/Maderovalidades/', '');
  if (path.endsWith('.png')) continue; // Created by the Android/PWA build workflow.
  assert.ok(fs.existsSync(new URL(path, root)), `Missing cached asset: ${path}`);
}

const inlineScripts = [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi)];
assert.ok(inlineScripts.length > 0, 'Expected inline application script');
for (const [index, match] of inlineScripts.entries()) {
  new vm.Script(match[1], { filename: `index-inline-${index}.js` });
}

const ids = [...html.matchAll(/\bid="([^"]+)"/g)].map((m) => m[1]);
const duplicates = ids.filter((id, i) => ids.indexOf(id) !== i);
assert.deepEqual([...new Set(duplicates)], [], 'HTML IDs must be unique');

// Cash input regression tests: accept Brazilian decimal comma and thousands separators.
assert.match(html, /id="cash-value-input" type="text" inputmode="decimal"/);
const cashStart = html.indexOf('function parseCashAmount');
const cashEnd = html.indexOf('function formatCashInput', cashStart);
assert.ok(cashStart >= 0 && cashEnd > cashStart, 'Cash parsing helper must exist');
const cashContext = {};
vm.runInNewContext(html.slice(cashStart, cashEnd) + '; this.parseCashAmount = parseCashAmount;', cashContext);
assert.equal(cashContext.parseCashAmount('25,50'), 25.5);
assert.equal(cashContext.parseCashAmount('1.250,90'), 1250.9);
assert.equal(cashContext.parseCashAmount('1250.90'), 1250.9);
assert.ok(Number.isNaN(cashContext.parseCashAmount('25,999')), 'Cash input must reject more than two decimal places');

// KPI scoring regression tests: the dashboard and final score must share the same capped points.
const kpiStart = html.indexOf('function parseKpiNumber');
const kpiEnd = html.indexOf('function renderDashboard', kpiStart);
assert.ok(kpiStart >= 0 && kpiEnd > kpiStart, 'KPI calculation functions must exist before the dashboard');
const kpiFunctions = html.slice(kpiStart, kpiEnd);
const kpiContext = {
  KPI_SCHEMA: [
    { id: 'qualidade', max: 59, items: [
      { key: 'reclamacoes' }, { key: 'detratores' }, { key: 'check' }
    ] },
    { id: 'rh', max: 41, items: [{ key: 'people' }] },
    { id: 'estoque', max: 25, items: [{ key: 'stock_a' }, { key: 'stock_b' }] },
    { id: 'delivery', max: 115, items: [
      { key: 'packed' }, { key: 'route' }, { key: 'cancel' }, { key: 'platform' }, { key: 'rating' }
    ] }
  ]
};
vm.runInNewContext(kpiFunctions + '\nthis.kpiFns = { computeKpisStrict, computeKpiPillarScore };', kpiContext);
const sampleKpis = {
  qualidade: { reclamacoes: { ating: '20' }, detratores: { ating: '30' }, check: { ating: '10,5' } },
  rh: { people: { ating: '50' } },
  estoque: { stock_a: { ating: '20' }, stock_b: { ating: '20' } },
  delivery: {
    packed: { ating: '20' }, route: { ating: '26' }, cancel: { ating: '28' },
    platform: { ating: '25' }, rating: { ating: '10' }
  }
};
const kpiResult = JSON.parse(JSON.stringify(kpiContext.kpiFns.computeKpisStrict(sampleKpis)));
assert.deepEqual(kpiResult, { base: 106.5, mult: 1.09, final: 116.1 });
assert.equal(kpiContext.kpiFns.computeKpiPillarScore('qualidade', sampleKpis), 40.5,
  'Quality must use the greater of complaints/detractors, not sum both');
assert.equal(kpiContext.kpiFns.computeKpiPillarScore('rh', sampleKpis), 41,
  'Pillar points must respect the configured cap');
assert.match(html, /computeKpiPillarScore\(p\.id,kpiRec\.pillars\|\|\{\}\)/,
  'Dashboard chart must reuse the same pillar scoring function');
assert.doesNotMatch(html, /vals\.reduce\(\(a,b\)=>a\+b,0\)\/vals\.length/,
  'Dashboard must not average raw indicator values');


// Product cost catalog regression tests: weighted average by product + exact unit, scoped to store.
const catalogStart = html.indexOf('function normalizeProductName');
const catalogEnd = html.indexOf('function safeInlineArg', catalogStart);
assert.ok(catalogStart >= 0 && catalogEnd > catalogStart, 'Product cost lookup helpers must exist');
const catalogContext = {
  state: {
    storeCode: '0223',
    batches: [
      { store: '0223', sku: '789001', prod: 'Queijo prato', unit: 'kg', qty: 20, price: 31.5, createdAt: '2026-12-20T10:00:00Z' },
      { store: '0016', sku: '789002', prod: 'Queijo prato', unit: 'kg', qty: 20, price: 27.0, createdAt: '2026-12-22T10:00:00Z' }
    ],
    movements: [
      { store: '0223', type: 'ENTRADA', sku: '789001', prod: 'Queijo prato', unit: 'kg', qty: 20, unitCost: 33.25, value: 665, ts: '2026-12-23T10:00:00Z' },
      { store: '0223', type: 'ENTRADA', sku: '789001', prod: 'Queijo prato', unit: 'kg', qty: 20, unitCost: 31.5, value: 630, ts: '2026-12-24T10:00:00Z' },
      { store: '0223', type: 'ENTRADA', sku: '789001', prod: 'Queijo prato', unit: 'un', qty: 1, unitCost: 40, value: 40, ts: '2026-12-24T11:00:00Z' },
      { store: '0016', type: 'ENTRADA', sku: '789002', prod: 'Queijo prato', unit: 'kg', qty: 10, unitCost: 27, value: 270, ts: '2026-12-22T10:00:00Z' }
    ]
  },
  normSku: (v) => String(v || '').trim().toUpperCase().replace(/[^A-Z0-9._-]/g, ''),
  money: (v) => 'R$ ' + Number(v).toFixed(2),
  escapeWasteText: (v) => String(v ?? '')
};
vm.runInNewContext(html.slice(catalogStart, catalogEnd) + '\nthis.catalogFns = { productCatalogRows, findCatalogProduct };', catalogContext);
const catalogProduct = JSON.parse(JSON.stringify(catalogContext.catalogFns.findCatalogProduct('789001', '')));
assert.equal(catalogProduct.unitCost, 32.375, 'Product cost must be weighted by total value / total quantity');
assert.equal(catalogProduct.totalQty, 40);
assert.equal(catalogProduct.totalValue, 1295);
assert.equal(catalogProduct.unit, 'kg');
assert.equal(catalogContext.catalogFns.productCatalogRows().length, 2, 'Different units must have separate product costs');
assert.equal(catalogContext.catalogFns.findCatalogProduct('789002', 'Queijo prato'), null, 'Product costs from another store must not leak into the active store');
assert.ok(html.includes('const cost = matchedProduct ? matchedProduct.unitCost : costInput'));
assert.ok(html.includes('value: Math.round(totalValue * 100) / 100'), 'Receiving movement must retain total purchase value');
assert.ok(html.includes("costSource:matchedProduct ? 'historico_recebimento' : 'informado_manual'"));
assert.match(html, /id="waste-sku"/);
assert.match(html, /id="waste-cost-hint"/);
assert.match(html, /Valor total do lote \\(R\\$\\)/);
assert.match(html, /Custo médio ponderado do produto/);
// Label workflow: server-side catalog matching and explicit human-confirmed, lot-safe grouping.
assert.ok(!html.includes("existing_products }"), 'Browser must not submit a trusted catalog to the OCR gateway');
assert.match(html, /function queueCurrentLabel\(\)/);
assert.match(html, /function confirmLabelQueue\(\)/);
assert.match(html, /pendingLabelQueue\.push\(\{ prod, sku, lot, exp, mfg, qty, unit, totalValue, unitCost, sector:/);
assert.match(html, /Os lotes e suas datas serão gravados separadamente/);
assert.match(html, /Confirmar e registrar/);
assert.match(html, /data\.product_match/);


console.log('Madero Control smoke tests: OK');
console.log(`Inline scripts syntax-checked: ${inlineScripts.length}`);
console.log(`Unique HTML IDs checked: ${ids.length}`);
