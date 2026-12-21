/*
 * Miasto Rozmów — Cloudflare Worker
 *
 * Rola:
 *  - /api/events   → najświeższa migawka wydarzeń (KV → GitHub raw → migawka w assets)
 *  - /api/health   → stan usługi
 *  - /api/refresh  → ręczne odświeżenie (tylko z tokenem ADMIN_TOKEN)
 *  - cron (co godzinę) → pobiera data/events.json z GitHuba i zapisuje do KV
 *  - pozostałe ścieżki → statyczny panel z bindingu ASSETS
 */

const KV_KEY = "events:latest";
const JSON_CACHE = "public, max-age=300, stale-while-revalidate=600";

const SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "X-Frame-Options": "DENY",
  "Permissions-Policy": "geolocation=(), microphone=(), camera=(), payment=()",
  "Content-Security-Policy": [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data: https:",
    "font-src 'self'",
    "connect-src 'self' https://miasto-rozmow-api.autodrogeria.workers.dev https://raw.githubusercontent.com",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'"
  ].join("; ")
};

function corsHeaders(extra = {}) {
  return {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
    "Access-Control-Allow-Headers": "Accept, Content-Type",
    "Access-Control-Max-Age": "86400",
    ...extra
  };
}

function jsonResponse(body, { status = 200, headers = {}, cacheControl = "no-store" } = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": cacheControl,
      ...corsHeaders(),
      "X-Content-Type-Options": "nosniff",
      ...headers
    }
  });
}

function isValidPayload(data) {
  return Boolean(
    data &&
      typeof data === "object" &&
      Array.isArray(data.events) &&
      typeof data.generated_at === "string" &&
      !Number.isNaN(Date.parse(data.generated_at))
  );
}

/*
 * Odświeżanie działa bez cronu Cloudflare (darmowy plan konta ma limit 5 triggerów):
 *  - GitHub Actions buduje data/events.json 4× dziennie,
 *  - Worker przy żądaniu /api/events sprawdza wiek KV (metadata.stored_at)
 *    i po REVALIDATE_SECONDS (domyślnie 45 min) dociąga świeży JSON z GitHuba.
 * Handlery `scheduled` zostaje na wypadek dodania triggera cron na koncie z wolnym slotem.
 */
const DEFAULT_REVALIDATE_SECONDS = 2700;

async function readKvEntry(env) {
  if (!env.EVENTS_KV) return null;
  try {
    const result = await env.EVENTS_KV.getWithMetadata(KV_KEY, { type: "json" });
    const data = result && result.value;
    if (!isValidPayload(data)) return null;
    const metadata = (result && result.metadata) || {};
    const storedAt = Date.parse(metadata.stored_at || "") || 0;
    return { data, storedAt };
  } catch (error) {
    console.error("KV read failed", error);
    return null;
  }
}

async function writeKvPayload(env, data, { previous = null } = {}) {
  if (!env.EVENTS_KV) return { written: false, updated: false, reason: "brak bindingu KV" };
  const updated = !previous || previous.generated_at !== data.generated_at;
  try {
    await env.EVENTS_KV.put(KV_KEY, JSON.stringify(data), {
      metadata: {
        generated_at: data.generated_at,
        event_count: Number(data.event_count || data.events.length || 0),
        source: "github",
        stored_at: new Date().toISOString()
      }
    });
    return { written: true, updated };
  } catch (error) {
    console.error("KV write failed", error);
    return { written: false, updated: false, reason: String(error && error.message ? error.message : error) };
  }
}

async function refreshFromRemote(env) {
  const sourceUrl = env.DATA_SOURCE_URL;
  if (!sourceUrl) return { ok: false, error: "Brak DATA_SOURCE_URL" };

  let response;
  try {
    response = await fetch(sourceUrl, {
      method: "GET",
      headers: {
        Accept: "application/json",
        "User-Agent": "MiastoRozmowWorker/1.0 (+https://github.com/adgr3/miasto-rozmow)",
        "Cache-Control": "no-cache"
      },
      cf: { cacheTtl: 0, cacheEverything: false }
    });
  } catch (error) {
    return { ok: false, error: `Błąd sieci: ${error && error.message ? error.message : error}` };
  }

  if (!response.ok) {
    return { ok: false, error: `GitHub raw zwrócił HTTP ${response.status}` };
  }

  let data;
  try {
    data = await response.json();
  } catch (error) {
    return { ok: false, error: "Nieprawidłowy JSON z GitHuba" };
  }

  if (!isValidPayload(data)) {
    return { ok: false, error: "Nieprawidłowa struktura danych" };
  }

  const existing = await readKvEntry(env);
  const kvResult = await writeKvPayload(env, data, { previous: existing ? existing.data : null });
  return {
    ok: true,
    written: kvResult.written,
    updated: kvResult.updated,
    reason: kvResult.reason || "",
    generated_at: data.generated_at,
    event_count: data.events.length,
    data
  };
}

async function readSnapshot(env, requestUrl) {
  try {
    const assetUrl = new URL("/data/events.json", requestUrl).toString();
    const response = await env.ASSETS.fetch(new Request(assetUrl, { method: "GET" }));
    if (!response.ok) return null;
    const data = await response.json();
    return isValidPayload(data) ? data : null;
  } catch (error) {
    console.error("Snapshot read failed", error);
    return null;
  }
}

async function handleEvents(request, env) {
  const revalidateSeconds = Math.max(300, Number(env.REVALIDATE_SECONDS || DEFAULT_REVALIDATE_SECONDS));
  let entry = await readKvEntry(env);
  let origin = "kv";

  const ageMs = entry && entry.storedAt ? Date.now() - entry.storedAt : Number.POSITIVE_INFINITY;
  if (!entry || ageMs > revalidateSeconds * 1000) {
    const refresh = await refreshFromRemote(env);
    if (refresh.ok) {
      origin = "github";
      entry = (await readKvEntry(env)) || { data: refresh.data, storedAt: Date.now() };
    }
  }

  let data = entry ? entry.data : null;
  if (!data) {
    data = await readSnapshot(env, request.url);
    origin = "snapshot";
  }

  if (!data) {
    return jsonResponse(
      { error: "Brak danych o wydarzeniach. Spróbuj ponownie za chwilę." },
      { status: 503 }
    );
  }

  const body = request.method === "HEAD" ? null : JSON.stringify(data);
  return new Response(body, {
    status: 200,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": JSON_CACHE,
      ...corsHeaders(),
      "X-Content-Type-Options": "nosniff",
      "X-Data-Origin": origin,
      "X-Data-Generated-At": data.generated_at
    }
  });
}

async function handleHealth(env) {
  const entry = await readKvEntry(env);
  const data = entry ? entry.data : null;
  return jsonResponse({
    status: "ok",
    service: "miasto-rozmow-api",
    time: new Date().toISOString(),
    kv_ready: Boolean(env.EVENTS_KV),
    revalidate_seconds: Math.max(300, Number(env.REVALIDATE_SECONDS || DEFAULT_REVALIDATE_SECONDS)),
    kv_stored_at: entry && entry.storedAt ? new Date(entry.storedAt).toISOString() : null,
    data: data
      ? {
          generated_at: data.generated_at,
          event_count: data.events.length,
          sources: data.sources ? data.sources.length : 0
        }
      : null
  });
}

async function timingSafeEqual(a, b) {
  const encoder = new TextEncoder();
  const [ha, hb] = await Promise.all([
    crypto.subtle.digest("SHA-256", encoder.encode(String(a))),
    crypto.subtle.digest("SHA-256", encoder.encode(String(b)))
  ]);
  const ua = new Uint8Array(ha);
  const ub = new Uint8Array(hb);
  let diff = 0;
  for (let i = 0; i < ua.length; i += 1) diff |= ua[i] ^ ub[i];
  return diff === 0;
}

async function handleRefresh(request, env) {
  if (!env.ADMIN_TOKEN) {
    return jsonResponse(
      { ok: false, error: "Endpoint wyłączony. Ustaw sekret ADMIN_TOKEN." },
      { status: 503, cacheControl: "no-store" }
    );
  }
  const auth = request.headers.get("Authorization") || "";
  const prefix = "Bearer ";
  const provided = auth.startsWith(prefix) ? auth.slice(prefix.length) : "";
  const allowed = provided ? await timingSafeEqual(provided, env.ADMIN_TOKEN) : false;
  if (!allowed) {
    return jsonResponse({ ok: false, error: "Brak dostępu." }, { status: 401, cacheControl: "no-store" });
  }
  const result = await refreshFromRemote(env);
  const { data: _data, ...summary } = result;
  return jsonResponse(summary, { status: result.ok ? 200 : 502, cacheControl: "no-store" });
}

async function handleApi(request, env) {
  const url = new URL(request.url);
  const path = url.pathname.replace(/\/+$/, "") || "/";

  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: corsHeaders() });
  }

  if (path === "/api/events" || path === "/api/events.json") {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return jsonResponse({ error: "Metoda niedozwolona." }, { status: 405, headers: { Allow: "GET, HEAD, OPTIONS" } });
    }
    return handleEvents(request, env);
  }

  if (path === "/api/health") {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return jsonResponse({ error: "Metoda niedozwolona." }, { status: 405, headers: { Allow: "GET, HEAD, OPTIONS" } });
    }
    return handleHealth(env);
  }

  if (path === "/api/refresh") {
    if (request.method !== "POST") {
      return jsonResponse({ error: "Metoda niedozwolona." }, { status: 405, headers: { Allow: "POST, OPTIONS" } });
    }
    return handleRefresh(request, env);
  }

  return jsonResponse({ error: "Nie znaleziono zasobu API." }, { status: 404 });
}

async function handleStatic(request, env) {
  const response = await env.ASSETS.fetch(request);
  const headers = new Headers(response.headers);
  for (const [key, value] of Object.entries(SECURITY_HEADERS)) {
    headers.set(key, value);
  }
  if (!headers.has("Cache-Control")) {
    const pathname = new URL(request.url).pathname;
    const isHtml = pathname === "/" || pathname.endsWith(".html") || pathname.endsWith("/");
    headers.set(
      "Cache-Control",
      isHtml ? "public, max-age=0, must-revalidate" : "public, max-age=300, must-revalidate"
    );
  }
  if (new URL(request.url).pathname === "/config.js") {
    headers.set("Cache-Control", "public, max-age=60, must-revalidate");
  }
  return new Response(request.method === "HEAD" ? null : response.body, {
    status: response.status,
    statusText: response.statusText,
    headers
  });
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (url.pathname === "/api" || url.pathname.startsWith("/api/")) {
      return handleApi(request, env);
    }
    try {
      return await handleStatic(request, env);
    } catch (error) {
      console.error("Static asset error", error);
      return new Response("Chwilowy błąd serwera.", {
        status: 500,
        headers: { "Content-Type": "text/plain; charset=utf-8", ...SECURITY_HEADERS }
      });
    }
  },

  async scheduled(event, env, ctx) {
    // Opcjonalne: działa tylko, jeśli konto ma dodany trigger cron w wrangler.jsonc.
    ctx.waitUntil(
      refreshFromRemote(env).then((result) => {
        const { data: _data, ...summary } = result;
        console.log("Cron refresh", JSON.stringify(summary));
      })
    );
  }
};
