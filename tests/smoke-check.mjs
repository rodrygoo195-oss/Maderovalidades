import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const root = new URL('../', import.meta.url);
const read = (name) => fs.readFileSync(new URL(name, root), 'utf8');
const html = read('index.html');
const manifest = JSON.parse(read('manifest.json'));
const sw = read('sw.js');
const goReadOnlyMigration = read('supabase/migrations/20261225173023_restrict_access_approval_to_admin_and_manager.sql');
const workflow = read('.github/workflows/build-apk.yml');

assert.match(html, /<select id="gate-code"[^>]*>\s*<option value="">Selecione a loja/);
assert.match(html, /id="gate-actor"[^>]*placeholder=/);
assert.match(html, /CRIAR MINHA CONTA/);
assert.match(html, /AGUARDANDO APROVAÇÃO/);
assert.match(html, /mc_submit_access_request/);
assert.match(html, /mc_decide_access_request_v3/);
assert.match(html, /const canManageAccessRequests = \['administrativo', 'gestor'\]\.includes\(state\.role\);/);
assert.match(html, /accessRequestsCard\.classList\.toggle\('hidden', !canManageAccessRequests\)/);
assert.match(html, /async function loadAccessRequests\(\) \{[\s\S]*?\['administrativo', 'gestor'\]\.includes\(state\.role\)/);
assert.match(html, /async function decideAccessRequest\(requestId, decision\) \{[\s\S]*?\['administrativo', 'gestor'\]\.includes\(state\.role\)/);
assert.doesNotMatch(html, /if \(\['administrativo', 'gestor', 'go'\]\.includes\(state\.role\)\) loadAccessRequests\(\);/);
assert.match(goReadOnlyMigration, /mc_has_active_store_role\(v_store_code, ARRAY\['gestor'\]::text\[\]\)/, 'Only an ADM or active GESTOR may decide access requests; G.O. remains read-only.');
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
const officialStoresBlock = html.match(/const OFFICIAL_STORES = \{([\s\S]*?)\n    \};/);
assert.ok(officialStoresBlock, 'Official store catalog must exist');
const officialStoreCodes = [...officialStoresBlock[1].matchAll(/^\s*'([^']+)'\s*:/gm)].map(match => match[1]);
assert.equal(officialStoreCodes.length, 295, 'All 295 official stores must remain in the catalog');
assert.equal(new Set(officialStoreCodes).size, 295, 'Official store codes must remain unique');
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
assert.match(sw, /madero-control-v38/);
assert.ok(html.includes('function wasteProductCost(prod, unit)'), 'Waste entry must resolve unit cost from the independent product catalog');
assert.ok(html.includes('function syncWasteProductCost()'), 'Waste product selection must trigger automatic cost lookup');
const productStart = html.indexOf('function wasteProductKey');
const productEnd = html.indexOf('function updateWastePreview', productStart);
assert.ok(productStart >= 0 && productEnd > productStart, 'Product catalog helpers must be isolated and testable');
const productContext = {
  state: { storeCode:'0223', batches:[], productCatalog:[] },
  persistLocalState() {},
  escapeWasteText: value => String(value ?? ''),
  Date, Map, Number, String, Math
};
vm.runInNewContext(html.slice(productStart, productEnd) + '\nthis.productFns = { updateProductCatalogFromPurchase, wasteProductCost, resolveProductCatalogEntry, productCatalogKey };', productContext);
productContext.productFns.updateProductCatalogFromPurchase({store:'0223',prod:'Leite Integral',unit:'L',qty:10,qtyReceived:10,price:5});
productContext.productFns.updateProductCatalogFromPurchase({store:'0223',prod:'Leite Integral',unit:'L',qty:10,qtyReceived:10,price:7});
assert.equal(productContext.productFns.wasteProductCost('Leite Integral','L').unitCost, 6,
  'Waste cost must use the weighted average saved in the product catalog');
assert.equal(productContext.productFns.wasteProductCost('Leite Integral','L').product, 'Leite Integral');
productContext.state.batches = [];
assert.equal(productContext.productFns.wasteProductCost('Leite Integral','L').unitCost, 6,
  'Waste lookup must work without consulting or selecting a lot');
assert.equal(productContext.productFns.wasteProductCost('leite','L').unitCost, 6,
  'A unique partial product-name match must resolve from the product catalog');
productContext.state.productCatalog.push({store:'0223',name:'Leite Desnatado',unit:'L',unitCost:4,totalQty:1,totalValue:4});
assert.equal(productContext.productFns.wasteProductCost('leite','L'), null,
  'Waste lookup must not guess when multiple product names match');
assert.equal(productContext.productFns.wasteProductCost('Leite Integral','kg'), null,
  'Waste lookup must respect the product unit');

assert.equal(productContext.productFns.resolveProductCatalogEntry('Leite Integral','un').unit, 'L',
  'Exact product lookup must infer the catalog unit when the waste form starts with the default unit');
assert.equal(productContext.productFns.wasteProductCost('LEITE INTEGRAL','L').unitCost, 6,
  'Product lookup must be case-insensitive and independent of lot selection');

// Receiving autocomplete regression tests: preserve same-name products with different units.
const receiveStart = html.indexOf('function refreshReceiveProductOptions()');
const receiveEnd = html.indexOf('// O custo do desperdício é resolvido', receiveStart);
assert.ok(receiveStart >= 0 && receiveEnd > receiveStart, 'Receiving autocomplete helpers must exist');
const receiveElements = {
  'rec-product-options': { innerHTML: '' },
  'rec-prod': { value: '' },
  'rec-product-status': { textContent: '' },
  'rec-unit': { value: 'un', options: [{ value: 'un' }, { value: 'kg' }, { value: 'pct' }, { value: 'cx' }] },
  'rec-price': { value: '' }
};
const receiveContext = {
  state: {
    storeCode: '0223',
    productCatalog: [
      { store: '0223', name: 'Leite Integral', unit: 'un', unitCost: 5.25 },
      { store: '0223', name: 'Leite Integral', unit: 'kg', unitCost: 8.75 },
      { store: '0016', name: 'Leite Integral', unit: 'kg', unitCost: 99 }
    ]
  },
  document: { getElementById: id => receiveElements[id] || null },
  wasteProductKey: value => String(value || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim().toLowerCase().replace(/\s+/g, ' '),
  productCatalogKey: (store, name, unit) => [String(store || '').trim().toUpperCase(), String(name || '').trim().toLowerCase(), String(unit || 'un').trim().toLowerCase()].join('|'),
  escapeWasteText: value => String(value ?? '').replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
};
vm.runInNewContext(html.slice(receiveStart, receiveEnd) + '\nthis.receiveFns = { refreshReceiveProductOptions, syncReceiveProduct };', receiveContext);
receiveContext.receiveFns.refreshReceiveProductOptions();
assert.match(receiveElements['rec-product-options'].innerHTML, /Leite Integral — un/);
assert.match(receiveElements['rec-product-options'].innerHTML, /Leite Integral — kg/);
assert.doesNotMatch(receiveElements['rec-product-options'].innerHTML, /99/);
receiveElements['rec-prod'].value = 'Leite Integral — kg';
receiveContext.receiveFns.syncReceiveProduct();
assert.equal(receiveElements['rec-prod'].value, 'Leite Integral');
assert.equal(receiveElements['rec-unit'].value, 'kg');
assert.equal(receiveElements['rec-price'].value, '8.75');
assert.match(receiveElements['rec-product-status'].textContent, /custo oficial preenchidos automaticamente/);
receiveElements['rec-unit'].value = 'un';
receiveElements['rec-price'].value = '';
receiveElements['rec-prod'].value = 'Leite Integral';
receiveContext.receiveFns.syncReceiveProduct();
assert.equal(receiveElements['rec-unit'].value, 'un', 'Ambiguous same-name products must not overwrite the selected unit');
assert.equal(receiveElements['rec-price'].value, '', 'Ambiguous same-name products must not guess a cost');
assert.match(receiveElements['rec-product-status'].textContent, /mais de uma apresentação/);

receiveContext.state.productCatalog.push(
  { store: '0223', name: 'Azeite', unit: 'L', unitCost: 12.3 },
  { store: '0223', name: 'Produto sem custo', unit: 'un', unitCost: 0 }
);
receiveElements['rec-prod'].value = 'Azeite — L';
receiveElements['rec-unit'].value = 'un';
receiveElements['rec-price'].value = '';
receiveContext.receiveFns.syncReceiveProduct();
assert.equal(receiveElements['rec-unit'].value, 'un', 'Unsupported catalog units must not silently change the receiving unit');
assert.equal(receiveElements['rec-price'].value, '12.30', 'A valid official cost must still fill when the catalog unit is unsupported');
assert.match(receiveElements['rec-product-status'].textContent, /unidade "l" não disponível no campo/);
receiveElements['rec-prod'].value = 'Produto sem custo — un';
receiveElements['rec-unit'].value = 'un';
receiveElements['rec-price'].value = '';
receiveContext.receiveFns.syncReceiveProduct();
assert.equal(receiveElements['rec-price'].value, '', 'Missing official costs must not overwrite the receiving price');
assert.match(receiveElements['rec-product-status'].textContent, /custo oficial não disponível/);


assert.ok(html.includes('function updateProductCatalogFromPurchase(batch)'), 'Purchases must update the independent product catalog');
assert.ok(html.includes('out.batches = { batches: state.batches.filter(x => x.store === code), products: (state.productCatalog || []).filter(x => x.store === code) };'), 'Product catalog must sync centrally with the batches module');
assert.ok(html.includes('wasteProductKey(p.name) === key'), 'Waste cost lookup must use the exact product name, not a selected lot');
assert.ok(html.includes('oninput="syncWasteProductCost()"'), 'Typing a product must update its unit cost');
assert.ok(html.includes('const resolvedCost = matchedCost.unitCost;'), 'Waste save must use only the matched catalog cost');
assert.ok(html.includes('Number.isFinite(resolvedCost) || resolvedCost < 0'), 'Waste save must validate the resolved catalog cost');
assert.ok(html.includes("if (!matchedCost || wasteProductKey(matchedCost.product) !== wasteProductKey(typedProduct)) return toast('Pesquise e selecione um produto válido do cadastro desta unidade.')"), 'Waste registration must require an exact product match from the current store catalog');
assert.ok(workflow.includes('android.permission.CAMERA'), 'Generated Android APK must declare camera permission');
assert.ok(html.includes('Permissão da câmera negada'), 'Camera permission errors must explain Android settings recovery');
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

console.log('Madero Control smoke tests: OK');
console.log(`Inline scripts syntax-checked: ${inlineScripts.length}`);
console.log(`Unique HTML IDs checked: ${ids.length}`);
