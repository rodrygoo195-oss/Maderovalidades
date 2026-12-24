import { createClient } from "npm:@supabase/supabase-js@2";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};

const json = (status: number, body: Record<string, unknown>) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { ...corsHeaders, "Content-Type": "application/json" },
  });

Deno.serve(async (request: Request) => {
  if (request.method === "OPTIONS") return new Response("ok", { headers: corsHeaders });
  if (request.method !== "POST") return json(405, { error: "Método não permitido." });

  const supabaseUrl = Deno.env.get("SUPABASE_URL");
  const anonKey = Deno.env.get("SUPABASE_ANON_KEY") ?? Deno.env.get("SUPABASE_PUBLISHABLE_KEY");
  const aiUrl = Deno.env.get("MADERO_AI_URL");
  const aiKey = Deno.env.get("MADERO_AI_API_KEY");
  if (!supabaseUrl || !anonKey || !aiUrl || !aiKey) {
    return json(503, { error: "Serviço Madero AI ainda não configurado." });
  }

  const authorization = request.headers.get("Authorization") || "";
  const token = authorization.replace(/^Bearer\s+/i, "");
  if (!token || token === authorization) return json(401, { error: "Autenticação necessária." });

  const supabase = createClient(supabaseUrl, anonKey, {
    global: { headers: { Authorization: `Bearer ${token}` } },
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const { data: userData, error: userError } = await supabase.auth.getUser(token);
  if (userError || !userData.user) return json(401, { error: "Sessão inválida." });

  let parsedBody: unknown;
  try {
    parsedBody = await request.json();
  } catch {
    return json(400, { error: "Corpo JSON inválido." });
  }
  if (!parsedBody || typeof parsedBody !== "object" || Array.isArray(parsedBody)) {
    return json(400, { error: "O corpo da requisição deve ser um objeto JSON." });
  }
  const payload = parsedBody as Record<string, unknown>;
  if (typeof payload.store_code !== "string" || typeof payload.image_base64 !== "string") {
    return json(422, { error: "Código da unidade ou imagem inválidos." });
  }
  if (payload.enhanced_image_base64 !== undefined && payload.enhanced_image_base64 !== null && typeof payload.enhanced_image_base64 !== "string") {
    return json(422, { error: "Imagem melhorada inválida." });
  }
  const storeCode = payload.store_code.trim();
  const image = payload.image_base64;
  const enhancedImage = typeof payload.enhanced_image_base64 === "string" ? payload.enhanced_image_base64 : "";
  const mime = typeof payload.mime_type === "string" ? payload.mime_type.toLowerCase() : "image/jpeg";
  // The catalog is loaded server-side from the authenticated unit snapshot.
  // Never trust a product list supplied by the browser for duplicate checks or AI matching.
  if (!storeCode || storeCode.length > 12 || !image || image.length > 17_000_000 || enhancedImage.length > 17_000_000) {
    return json(422, { error: "Dados da imagem ou unidade inválidos." });
  }
  if (!["image/jpeg", "image/png", "image/webp"].includes(mime)) {
    return json(422, { error: "Formato de imagem não suportado." });
  }

  const { data: isAdmin, error: adminError } = await supabase.rpc("mc_is_active_admin");
  if (adminError) return json(503, { error: "Não foi possível validar as permissões." });
  if (!isAdmin) {
    const { data: hasStoreRole, error: roleError } = await supabase.rpc("mc_has_active_store_role", {
      p_store_code: storeCode,
      p_roles: ["coordenador", "gerente", "gestor", "go"],
    });
    if (roleError) return json(503, { error: "Não foi possível validar o acesso à unidade." });
    if (!hasStoreRole) return json(403, { error: "Você não possui acesso autorizado a esta unidade." });
  }

  try {
    const { data: catalogStates, error: catalogError } = await supabase
      .from("mc_operational_state")
      .select("module,payload")
      .eq("store_code", storeCode)
      .in("module", ["batches", "inventory"]);
    if (catalogError) return json(503, { error: "Não foi possível consultar o catálogo sincronizado desta unidade." });

    const existingProducts: Array<{ product: string; sku: string; unit: string; lot: string; expiry_date: string }> = [];
    const seen = new Set<string>();
    for (const stateRow of catalogStates ?? []) {
      const rows = Array.isArray(stateRow.payload) ? stateRow.payload : [];
      for (const row of rows) {
        if (!row || typeof row !== "object" || Array.isArray(row)) continue;
        const item = row as Record<string, unknown>;
        if (typeof item.store === "string" && item.store !== storeCode) continue;
        const product = String(item.prod ?? item.product ?? item.name ?? "").trim().slice(0, 120);
        const sku = String(item.sku ?? item.productCode ?? item.product_code ?? item.code ?? "").trim().slice(0, 40);
        if (!product) continue;
        const lot = String(item.lot ?? "").trim().slice(0, 80);
        const expiryDate = String(item.exp ?? item.expiry_date ?? item.expiryDate ?? "").trim().slice(0, 10);
        const unit = String(item.unit ?? "").trim().slice(0, 12);
        const key = [sku.toUpperCase(), product.toLocaleLowerCase("pt-BR"), lot, expiryDate, unit].join("|");
        if (seen.has(key)) continue;
        seen.add(key);
        existingProducts.push({ product, sku, unit, lot, expiry_date: expiryDate });
        if (existingProducts.length >= 500) break;
      }
      if (existingProducts.length >= 500) break;
    }

    const response = await fetch(new URL("/v1/read-label", aiUrl), {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Madero-AI-Key": aiKey },
      body: JSON.stringify({
        image_base64: image,
        enhanced_image_base64: enhancedImage || null,
        mime_type: mime,
        store_code: storeCode,
        existing_products: existingProducts,
      }),
      signal: AbortSignal.timeout(55_000),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) {
      return json(response.status === 422 ? 422 : 503, {
        error: typeof result.detail === "string" ? result.detail : "A leitura está temporariamente indisponível.",
      });
    }
    return json(200, result);
  } catch {
    return json(503, { error: "Madero AI indisponível no momento. Nenhum dado foi salvo." });
  }
});
