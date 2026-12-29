import { createClient } from "npm:@supabase/supabase-js@2";
import { extractBatchRows } from "./batch-payload.ts";

const MAX_REQUEST_BYTES = 16 * 1024;

const MAX_REQUEST_BYTES = 16 * 1024;

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const reply = (status: number, body: Record<string, unknown>) =>
  new Response(JSON.stringify(body), { status, headers: { ...corsHeaders, "Content-Type": "application/json" } });
const isRecord = (value: unknown): value is Record<string, unknown> =>
  !!value && typeof value === "object" && !Array.isArray(value);
const validIsoDate = (value: unknown): value is string => {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(value + "T00:00:00.000Z");
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value;
};
const normalize = (value: string) => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]/g, "");
const finiteNonNegative = (value: unknown): value is number => typeof value === "number" && Number.isFinite(value) && value >= 0;
const round = (value: number) => Math.round((value + Number.EPSILON) * 10000) / 10000;
const saoPauloDate = () => {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "America/Sao_Paulo", year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(new Date());
  const part = (type: string) => parts.find((item) => item.type === type)?.value ?? "";
  return `${part("year")}-${part("month")}-${part("day")}`;
};

const readRequestJson = async (request: Request): Promise<unknown> => {
  const declaredLength = Number(request.headers.get("content-length") ?? "0");
  if (Number.isFinite(declaredLength) && declaredLength > MAX_REQUEST_BYTES) {
    throw new RangeError("REQUEST_TOO_LARGE");
  }
  const reader = request.body?.getReader();
  if (!reader) throw new SyntaxError("EMPTY_BODY");
  const chunks: Uint8Array[] = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > MAX_REQUEST_BYTES) {
        await reader.cancel();
        throw new RangeError("REQUEST_TOO_LARGE");
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }
  const bytes = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return JSON.parse(new TextDecoder().decode(bytes));
};

Deno.serve(async (request: Request) => {
  if (request.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (request.method !== "POST") return reply(405, { error: "Método não permitido." });
  const authorization = request.headers.get("Authorization") ?? "";
  const tokenMatch = authorization.match(/^Bearer\s+(.+)$/i);
  if (!tokenMatch) return reply(401, { error: "Autenticação necessária." });
  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const apiKey = Deno.env.get("SUPABASE_ANON_KEY") ?? Deno.env.get("SUPABASE_PUBLISHABLE_KEY");
  if (!supabaseUrl || !apiKey) return reply(503, { error: "Configuração Supabase indisponível." });
  const supabase = createClient(supabaseUrl, apiKey, {
    global: { headers: { Authorization: `Bearer ${tokenMatch[1]}` } },
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const { data: authData, error: authError } = await supabase.auth.getUser(tokenMatch[1]);
  if (authError || !authData.user) return reply(401, { error: "Sessão inválida." });
  let raw: unknown;
  try {
    raw = await readRequestJson(request);
  } catch (error) {
    if (error instanceof RangeError && error.message === "REQUEST_TOO_LARGE") {
      return reply(413, { error: "O corpo da requisição excede o limite de 16 KB." });
    }
    return reply(400, { error: "JSON inválido." });
  }
  if (!isRecord(raw)) return reply(400, { error: "O corpo deve ser um objeto JSON." });
  const storeCode = typeof raw.store_code === "string" ? raw.store_code.trim() : "";
  const intent = typeof raw.intent === "string" ? raw.intent : "";
  if (!storeCode || storeCode.length > 12) return reply(422, { error: "Código da unidade inválido." });
  const { data: isAdmin, error: adminError } = await supabase.rpc("mc_is_active_admin");
  if (adminError) return reply(503, { error: "Falha ao validar perfil administrativo." });
  if (!isAdmin) {
    const { data: allowed, error: roleError } = await supabase.rpc("mc_has_active_store_role", {
      p_store_code: storeCode, p_roles: ["coordenador", "gerente", "gestor", "go"],
    });
    if (roleError) return reply(503, { error: "Falha ao validar acesso à unidade." });
    if (!allowed) return reply(403, { error: "Acesso não autorizado a esta unidade." });
  }
  try {
    switch (intent) {
      case "expiry.classify": {
        if (!validIsoDate(raw.expiry_date)) return reply(422, { error: "expiry_date deve estar no formato YYYY-MM-DD." });
        const asOf = raw.as_of === undefined ? saoPauloDate() : raw.as_of;
        if (!validIsoDate(asOf)) return reply(422, { error: "as_of deve estar no formato YYYY-MM-DD." });
        const days = Math.round((Date.parse(raw.expiry_date + "T00:00:00Z") - Date.parse(asOf + "T00:00:00Z")) / 86400000);
        const status = days < 0 ? "expired" : days <= 3 ? "critical_0_3_days" : days <= 7 ? "warning_4_7_days" : days <= 30 ? "attention_8_30_days" : "safe_over_30_days";
        return reply(200, { ok: true, intent, store_code: storeCode, expiry_date: raw.expiry_date, as_of: asOf, days_remaining: days, status, writes_data: false });
      }
      case "inventory.find_duplicate": {
        if (typeof raw.product !== "string" || !raw.product.trim() || raw.product.length > 200 || typeof raw.lot !== "string" || !raw.lot.trim() || raw.lot.length > 120) {
          return reply(422, { error: "Informe produto e lote válidos (produto até 200 caracteres e lote até 120)." });
        }
        const targetProduct = normalize(raw.product);
        const targetLot = normalize(raw.lot);
        if (!targetProduct || !targetLot) return reply(422, { error: "Produto e lote devem conter letras ou números." });
        // Read the canonical cloud snapshot, not the retired legacy batches table.
        // RLS on mc_operational_state scopes this read to the authenticated user's store access.
        const { data: batchState, error } = await supabase
          .from("mc_operational_state")
          .select("payload")
          .eq("store_code", storeCode)
          .eq("module", "batches")
          .limit(1)
          .maybeSingle();
        if (error) return reply(503, { error: "Não foi possível consultar os lotes sincronizados da unidade." });
        const allRows = extractBatchRows(batchState?.payload);
        const storeRows = allRows.filter((row) => isRecord(row) && row.store === storeCode);
        const catalog = storeRows.slice(0, 5000).sort((a, b) => String(a.exp ?? "").localeCompare(String(b.exp ?? "")));
        const matches = catalog.filter((row) => normalize(String(row.prod ?? row.product ?? "")) === targetProduct && normalize(String(row.lot ?? "")) === targetLot);
        return reply(200, {
          ok: true, intent, store_code: storeCode, match_count: matches.length,
          matches: matches.slice(0, 20).map((row) => ({ product: row.prod ?? row.product, lot: row.lot, expiry_date: row.exp ?? row.expiry_date, quantity: row.qty ?? row.quantity, unit: row.unit, sector: row.sector })),
          catalog_rows_checked: catalog.length, catalog_total_rows: storeRows.length,
          search_complete: storeRows.length <= catalog.length, writes_data: false,
        });
      }
      case "inventory.compare_count": {
        if (!finiteNonNegative(raw.expected) || !finiteNonNegative(raw.counted)) return reply(422, { error: "expected e counted devem ser números finitos não negativos." });
        const variance = raw.counted - raw.expected;
        return reply(200, { ok: true, intent, store_code: storeCode, expected: raw.expected, counted: raw.counted, variance: round(variance), variance_percent: raw.expected === 0 ? null : round((variance / raw.expected) * 100), baseline_zero: raw.expected === 0, writes_data: false });
      }
      case "kpis.summarize": {
        const month = raw.month === undefined ? saoPauloDate().slice(0, 7) : raw.month;
        if (typeof month !== "string" || !/^\\d{4}-(0[1-9]|1[0-2])$/.test(month)) {
          return reply(422, { error: "month deve estar no formato YYYY-MM." });
        }
        // Read the canonical, store-scoped KPI snapshot using the caller's JWT.
        // RLS on mc_operational_state remains the authorization boundary.
        const { data: kpiState, error: kpiError } = await supabase
          .from("mc_operational_state")
          .select("payload")
          .eq("store_code", storeCode)
          .eq("module", "kpis")
          .limit(1)
          .maybeSingle();
        if (kpiError) return reply(503, { error: "Não foi possível consultar os indicadores sincronizados da unidade." });
        const payload = isRecord(kpiState?.payload) ? kpiState.payload : {};
        const records = isRecord(payload.records) ? payload.records : {};
        const locks = isRecord(payload.locks) ? payload.locks : {};
        const recordKey = `${storeCode}:${month}`;
        const record = isRecord(records[recordKey]) ? records[recordKey] : null;
        const lock = isRecord(locks[recordKey]) ? locks[recordKey] : {};
        const availableMonths = Object.keys(records)
          .filter((key) => key.startsWith(`${storeCode}:`))
          .map((key) => key.slice(storeCode.length + 1))
          .filter((value) => /^\\d{4}-(0[1-9]|1[0-2])$/.test(value))
          .sort()
          .slice(-24);
        return reply(200, {
          ok: true,
          intent,
          store_code: storeCode,
          month,
          record_found: Boolean(record),
          indicators: record && isRecord(record.pillars) ? record.pillars : {},
          updated_at: record && typeof record.updatedAt === "string" ? record.updatedAt : null,
          updated_by: record && typeof record.actor === "string" ? record.actor : null,
          locked: lock.locked === true,
          available_months: availableMonths,
          source: "mc_operational_state.kpis",
          writes_data: false,
        });
      }
      case "waste.summarize": {
        // Read the canonical, store-scoped movement snapshot through the caller's
        // JWT. RLS on mc_operational_state remains the authorization boundary.
        const { data: movementState, error: movementError } = await supabase
          .from("mc_operational_state")
          .select("payload")
          .eq("store_code", storeCode)
          .eq("module", "movements")
          .limit(1)
          .maybeSingle();
        if (movementError) return reply(503, { error: "Não foi possível consultar os desperdícios sincronizados da unidade." });
        const movements = Array.isArray(movementState?.payload) ? movementState.payload : [];
        if (movements.length > 5000) return reply(422, { error: "O histórico excede o limite de análise de 5.000 movimentações." });
        const groups = new Map<string, { quantity: number; cost: number; records: number }>();
        let totalQuantity = 0;
        let totalCost = 0;
        let totalRecords = 0;
        for (const item of movements) {
          if (!isRecord(item) || item.type !== "DESCARTE" || item.store !== storeCode) continue;
          const quantity = item.qty;
          const cost = item.value;
          if (!finiteNonNegative(quantity) || !finiteNonNegative(cost)) {
            return reply(503, { error: "Foi encontrado um lançamento de desperdício inválido. Revise os registros da unidade." });
          }
          const reason = typeof item.reason === "string" && item.reason.trim()
            ? item.reason.trim().slice(0, 80)
            : "Descarte de lote";
          const current = groups.get(reason) ?? { quantity: 0, cost: 0, records: 0 };
          current.quantity += quantity;
          current.cost += cost;
          current.records += 1;
          groups.set(reason, current);
          totalQuantity += quantity;
          totalCost += cost;
          totalRecords += 1;
        }
        return reply(200, {
          ok: true, intent, store_code: storeCode, source: "mc_operational_state.movements",
          by_reason: Array.from(groups, ([reason, value]) => ({ reason, quantity: round(value.quantity), cost: round(value.cost), records: value.records })),
          total_records: totalRecords,
          total_quantity: round(totalQuantity),
          total_cost: round(totalCost),
          writes_data: false,
        });
      }
      default:
        return reply(422, { error: "Intenção não permitida ou não reconhecida.", allowed_intents: ["expiry.classify", "inventory.find_duplicate", "inventory.compare_count", "kpis.summarize", "waste.summarize"] });
    }
  } catch {
    return reply(500, { error: "Falha interna ao executar ferramenta. Nenhum dado foi alterado." });
  }
});
