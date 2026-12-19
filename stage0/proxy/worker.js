const ORIGIN = "https://getwetware.xyz";
const UPSTREAM = "https://wetwarehq--verifier-stage0-serve.us-east.modal.run";
const FACILITATOR = "https://facilitator.payai.network";
const PAY_TO_EVM = "0x88A177F34a005B25Cd52D76b1Cc1440E66069F9c";
const PAY_TO_SVM = "CMh6Hc5koFPgoqh9zPqw9svfYKqyU1enyATdNXG4gbj5";
const EVM_NETWORK = "eip155:8453";
const SVM_NETWORK = "solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp";

const FORWARDED = [
  "content-type",
  "accept",
  "x-stripe-checkout-session",
  "payment-signature",
  "x-payment",
  "mcp-protocol-version",
  "mcp-session-id",
];
const JOB_PATH = /^\/checks\/[0-9a-f]{64}$/;
const SECURITY_HEADERS = {
  "X-Content-Type-Options": "nosniff",
  "X-Frame-Options": "DENY",
  "Referrer-Policy": "no-referrer",
  "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
};
const ROOT_CSP =
  "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'";
const CORS_HEADERS = {
  ...SECURITY_HEADERS,
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, HEAD, POST, OPTIONS",
  "Access-Control-Allow-Headers":
    "content-type, accept, authorization, mcp-protocol-version, mcp-session-id, payment-signature, x-payment, x-stripe-checkout-session",
  "Access-Control-Expose-Headers": "mcp-session-id, payment-required, payment-response",
};

function wantsHtml(accept) {
  return !!accept && /text\/html/i.test(accept) && !/application\/json/i.test(accept.split(",")[0] ?? "");
}

function rootHtml() {
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="color-scheme" content="dark light">
<title>wetware — hardware company · reactor vertical</title>
<meta name="description" content="Wetware is a hardware company building physical probes on the REACTORS vertical. /checks is the deterministic CPU lock and audit membrane (CPU -> GPU -> ASIC/ZK -> ROBOTS, ROCKETS, REACTORS).">
<link rel="canonical" href="${ORIGIN}/">
<link rel="alternate" type="text/markdown" href="${ORIGIN}/llms.txt">
<link rel="alternate" type="application/json" href="${ORIGIN}/.well-known/x402">
<link rel="service-desc" type="application/json" href="${ORIGIN}/.well-known/mcp.json">
<style>
:root{color-scheme:dark light;--bg:#0b0d10;--fg:#e6edf3;--dim:#7d8590;--line:#21262d;--link:#58a6ff;--verb:#3fb950;--code:#11151b}
@media(prefers-color-scheme:light){:root{--bg:#fff;--fg:#111418;--dim:#57606a;--line:#d0d7de;--link:#0969da;--verb:#1a7f37;--code:#f6f8fa}}
*{box-sizing:border-box}
body{margin:0 auto;max-width:94ch;padding:24px 18px 36px;background:var(--bg);color:var(--fg);font:13px/1.55 ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;-webkit-text-size-adjust:100%}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
.top{display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 12px;border-bottom:1px solid var(--line);padding-bottom:8px;margin-bottom:12px}
.dim{color:var(--dim)}.v{color:var(--verb);font-weight:600}
h2{font-size:11.5px;font-weight:600;letter-spacing:.08em;color:var(--dim);margin:18px 0 8px;border-bottom:1px solid var(--line);padding-bottom:4px}
.ep{display:grid;grid-template-columns:5ch 22ch 14ch 1fr;gap:4px 12px;padding:4px 0;align-items:baseline}
.ep.hd{color:var(--dim);font-size:11.5px;padding-top:0}
.chain{display:grid;grid-template-columns:16ch 1fr;gap:4px 12px;padding:3px 0}
pre{margin:0;padding:10px 12px;background:var(--code);border:1px solid var(--line);overflow-x:auto;font:12.5px/1.55 inherit}
.row{display:flex;flex-wrap:wrap;gap:6px 14px}
footer{margin-top:20px;padding-top:10px;border-top:1px solid var(--line);color:var(--dim);font-size:12px;display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px}
@media(max-width:720px){
  .ep.hd{display:none}
  .ep{grid-template-columns:5ch 1fr;gap:2px 8px;padding:8px 0;border-bottom:1px solid var(--line)}
  .ep:last-child{border-bottom:0}
  .ep .meta,.ep .sum{grid-column:1 / -1}
  .ep .meta{color:var(--dim);font-size:12px}
  .chain{grid-template-columns:1fr;gap:2px;padding:6px 0;border-bottom:1px solid var(--line)}
  .chain:last-child{border-bottom:0}
}
</style>
</head>
<body>
<div class="top"><span><strong>WETWARE(1)</strong> <span class="dim">getwetware.xyz</span></span><span class="dim">HARDWARE · REACTORS VERTICAL · CPU LOCK</span></div>
<p style="margin:0 0 4px">hardware company building physical probes (beachhead: reactors) <span class="dim">— /checks is the deterministic cpu lock</span></p>
<h2>COMPUTING CHAIN</h2>
<div class="chain"><span class="v">CPU (LOCK)</span><span>deterministic kernel (<a href="https://github.com/wetwareorg/verifier">wetwareorg/verifier</a>): lean 4.35 + exact-rational ref, delta cache, zero floats</span></div>
<div class="chain"><span class="v">GPU / TPU</span><span>untrusted hypothesis &amp; proof miners: propose specs; cpu kills drift before physical spend</span></div>
<div class="chain"><span class="v">ASIC / FPGA / ZK</span><span>exact-primitive provers: hash, sat/smt, ntt/msm execution proofs over deterministic cpu traces</span></div>
<div class="chain"><span class="v">ROBOTS</span><span>human scale (bounded-workspace contact): quantized kinematics, force &amp; geometry bounds</span></div>
<div class="chain"><span class="v">ROCKETS</span><span>superhuman scale (uncontained high-energy/remote): quantized flight, orbital &amp; telemetry bounds</span></div>
<div class="chain"><span class="v">REACTORS</span><span>subhuman scale (contained-vessel statistical, beachhead vertical): quantized vessel &amp; assay bounds &rarr; M<sub>t+1</sub></span></div>
<h2>ENDPOINTS</h2>
<div class="ep hd"><span>VERB</span><span>PATH</span><span>SETTLEMENT</span><span>SUMMARY</span></div>
<div class="ep"><span class="v">GET</span><a href="${ORIGIN}/checks">/checks</a><span class="meta">free</span><span class="sum">offer, pricing, modes &amp; canonical examples</span></div>
<div class="ep"><span class="v">POST</span><a href="${ORIGIN}/checks">/checks</a><span class="meta">x402 · stripe</span><span class="sum">run gate_action, verify_artifact, confirm_binding</span></div>
<div class="ep"><span class="v">GET</span><span class="dim">/checks/{sha256}</span><span class="meta">free</span><span class="sum">fetch settled verdict receipt &amp; binding digest</span></div>
<div class="ep"><span class="v">POST</span><a href="${ORIGIN}/checks/mcp">/checks/mcp</a><span class="meta">mcp · auth=none</span><span class="sum">streamable http mcp (check_action, verify, bind)</span></div>
<div class="ep"><span class="v">GET</span><a href="${ORIGIN}/checks/openapi.json">/checks/openapi.json</a><span class="meta">free</span><span class="sum">openapi 3.1 schema (<a href="${ORIGIN}/checks/bot.txt">bot.txt</a>)</span></div>
<h2>USAGE</h2>
<pre>curl -s ${ORIGIN}/                          <span class="dim"># json directory</span>
curl -s -H 'Accept: text/plain' ${ORIGIN}/  <span class="dim"># cli help text</span>
curl -s ${ORIGIN}/checks                    <span class="dim"># verifier offer &amp; examples</span>
curl -s ${ORIGIN}/checks/bot.txt            <span class="dim"># agent instructions</span>
curl -s ${ORIGIN}/checks/openapi.json       <span class="dim"># openapi 3.1 contract</span></pre>
<h2>DISCOVERY</h2>
<div class="row"><a href="${ORIGIN}/llms.txt">/llms.txt</a><a href="${ORIGIN}/checks/bot.txt">/checks/bot.txt</a><a href="${ORIGIN}/checks/openapi.json">/checks/openapi.json</a><a href="${ORIGIN}/.well-known/x402">/.well-known/x402</a><a href="${ORIGIN}/.well-known/mcp.json">/.well-known/mcp.json</a><a href="${ORIGIN}/.well-known/agent-card.json">/.well-known/agent-card.json</a><a href="${ORIGIN}/sitemap.xml">/sitemap.xml</a><a href="${ORIGIN}/robots.txt">/robots.txt</a></div>
<footer><span>wetware · sydney</span><span><a href="https://github.com/wetwareorg/verifier">wetwareorg/verifier</a> · <a href="https://x.com/wetwarehq">@wetwarehq</a></span></footer>
</body>
</html>`;
}

function rootText() {
  return `# WETWARE(1) — ${ORIGIN}
# hardware company (beachhead: REACTORS) | /checks is the deterministic CPU lock

## COMPUTING CHAIN
- CPU (LOCK):        wetwareorg/verifier (lean 4.35 + exact-rational ref, delta cache, zero floats)
- GPU / TPU:         untrusted hypothesis & proof miners (cpu kills drift before physical spend)
- ASIC / FPGA / ZK:  exact-primitive provers (hash, sat/smt, ntt/msm execution proofs over cpu traces)
- ROBOTS:            human scale / bounded-workspace contact (quantized kinematics, force, geometry)
- ROCKETS:           superhuman scale / uncontained high-energy & remote (quantized telemetry bounds)
- REACTORS:          subhuman scale / contained-vessel statistical (beachhead vertical -> M_{t+1})

## ENDPOINTS
- GET  ${ORIGIN}/checks               | free          | offer, pricing, modes & canonical examples
- POST ${ORIGIN}/checks               | x402, stripe  | gate_action, verify_artifact, confirm_binding
- GET  ${ORIGIN}/checks/{sha256}      | free          | settled verdict receipt & binding digest
- POST ${ORIGIN}/checks/mcp           | mcp auth=none | streamable http mcp server
- GET  ${ORIGIN}/checks/openapi.json  | free          | openapi 3.1 schema
- GET  ${ORIGIN}/checks/bot.txt       | free          | agent instructions

## USAGE
\`\`\`sh
curl -s ${ORIGIN}/
curl -s ${ORIGIN}/checks
curl -s ${ORIGIN}/checks/bot.txt
curl -s ${ORIGIN}/checks/openapi.json
\`\`\`

## DISCOVERY
${ORIGIN}/llms.txt · ${ORIGIN}/.well-known/x402 · ${ORIGIN}/.well-known/mcp.json · ${ORIGIN}/.well-known/agent-card.json
`;
}

function rootJson() {
  return {
    name: "Wetware",
    origin: ORIGIN,
    company: "hardware",
    vertical: "REACTORS",
    focus: "hardware-reactors-with-cpu-lock",
    axis: ["cpu", "gpu", "asic_zk", "robots", "rockets", "reactors"],
    probe_classes: [
      { id: "ROBOTS", scale: "human", regime: "bounded_workspace_contact" },
      { id: "ROCKETS", scale: "superhuman", regime: "uncontained_high_energy_remote" },
      { id: "REACTORS", scale: "subhuman", regime: "contained_vessel_statistical" },
    ],
    description:
      "Hardware company building physical probes on the REACTORS vertical; /checks is the deterministic CPU lock and audit membrane.",
    services: {
      checks: {
        name: "Wetware Verifier",
        description:
          "Deterministic CPU verifier (Lean 4.35 + exact-rational reference) for gate_action, verify_artifact, and confirm_binding.",
        url: `${ORIGIN}/checks`,
        mcp: `${ORIGIN}/checks/mcp`,
        openapi: `${ORIGIN}/checks/openapi.json`,
        docs: `${ORIGIN}/checks/bot.txt`,
        repository: "https://github.com/wetwareorg/verifier",
      },
    },
    discovery: {
      llms_txt: `${ORIGIN}/llms.txt`,
      x402: `${ORIGIN}/.well-known/x402`,
      mcp: `${ORIGIN}/.well-known/mcp.json`,
      agent_card: `${ORIGIN}/.well-known/agent-card.json`,
      glama: `${ORIGIN}/.well-known/glama.json`,
      sitemap: `${ORIGIN}/sitemap.xml`,
    },
  };
}

function wellKnownX402() {
  return {
    x402Version: 2,
    provider: { name: "Wetware", url: ORIGIN },
    resources: [
      {
        url: `${ORIGIN}/checks`,
        method: "POST",
        type: "http",
        description:
          "Deterministic CPU verifier (gate_action, verify_artifact, confirm_binding). Cached hits and refusals are free.",
        offer: `${ORIGIN}/checks`,
        openapi: `${ORIGIN}/checks/openapi.json`,
        mcp: `${ORIGIN}/checks/mcp`,
        scheme: "exact",
        facilitator: FACILITATOR,
        networks: [
          { network: EVM_NETWORK, asset: "USDC", payTo: PAY_TO_EVM },
          { network: SVM_NETWORK, asset: "USDC", payTo: PAY_TO_SVM },
        ],
      },
    ],
  };
}

function wellKnownMcp() {
  return {
    provider: { name: "Wetware", url: ORIGIN },
    servers: [
      {
        name: "wetware-verifier",
        title: "Wetware Verifier",
        url: `${ORIGIN}/checks/mcp`,
        transport: "streamable-http",
        auth: "none",
        docs: `${ORIGIN}/checks/bot.txt`,
        openapi: `${ORIGIN}/checks/openapi.json`,
      },
    ],
  };
}

function agentCard() {
  return {
    name: "Wetware Verifier",
    description:
      "Deterministic CPU lock and audit membrane for Wetware (hardware company on the REACTORS vertical; CPU -> GPU -> ASIC/ZK -> ROBOTS, ROCKETS, REACTORS).",
    url: `${ORIGIN}/checks`,
    services: [
      {
        id: "verifier",
        name: "Wetware Verifier",
        description: "Deterministic CPU verifier (gate_action, verify_artifact, confirm_binding).",
        url: `${ORIGIN}/checks`,
        openapi: `${ORIGIN}/checks/openapi.json`,
        mcp: `${ORIGIN}/checks/mcp`,
        instructions: `${ORIGIN}/checks/bot.txt`,
        repository: "https://github.com/wetwareorg/verifier",
      },
    ],
  };
}

function llmsTxt() {
  return `# Wetware (${ORIGIN})

> Hardware company building physical probes on the REACTORS vertical. /checks is the deterministic CPU lock and audit membrane (CPU -> GPU -> ASIC/ZK -> ROBOTS, ROCKETS, REACTORS).

## Endpoints
- [Offer & Examples](${ORIGIN}/checks): pricing, modes (\`gate_action\`, \`verify_artifact\`, \`confirm_binding\`), canonical payloads
- [Agent Instructions](${ORIGIN}/checks/bot.txt): step-by-step HTTP & x402 / Stripe settlement flow
- [OpenAPI 3.1](${ORIGIN}/checks/openapi.json): machine-readable API contract
- [Streamable HTTP MCP](${ORIGIN}/checks/mcp): unauthenticated JSON-RPC 2.0 MCP server
- [x402 Discovery](${ORIGIN}/.well-known/x402): payment rails (Base & Solana USDC via PayAI)
- [Source](https://github.com/wetwareorg/verifier): Lean 4.35 kernel, deterministic Python reference, golden vectors
`;
}

function robotsTxt() {
  return `User-agent: *
Content-Signal: search=yes, ai-input=yes
Allow: /
Allow: /checks
Allow: /llms.txt
Allow: /.well-known/

Sitemap: ${ORIGIN}/sitemap.xml
`;
}

function sitemapXml() {
  const urls = [
    `${ORIGIN}/`,
    `${ORIGIN}/llms.txt`,
    `${ORIGIN}/checks`,
    `${ORIGIN}/checks/bot.txt`,
    `${ORIGIN}/checks/openapi.json`,
    `${ORIGIN}/checks/mcp`,
  ];
  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls.map((u) => `  <url><loc>${u}</loc></url>`).join("\n")}
</urlset>
`;
}

function securityTxt() {
  return `Contact: mailto:hellowetware@gmail.com
Canonical: ${ORIGIN}/.well-known/security.txt
Preferred-Languages: en
Expires: 2027-12-19T00:00:00Z
`;
}

function staticResponse(method, body, contentType, extra = {}) {
  return new Response(method === "HEAD" ? null : body, {
    status: 200,
    headers: {
      ...SECURITY_HEADERS,
      "Content-Type": contentType,
      "Cache-Control": "public, max-age=300",
      "Access-Control-Allow-Origin": "*",
      ...extra,
    },
  });
}

function isReadOnlyPath(pathname) {
  return (
    pathname === "/checks/openapi.json" ||
    pathname === "/checks/bot.txt" ||
    pathname === "/checks/.well-known/x402" ||
    JOB_PATH.test(pathname)
  );
}

function isAllowedProxy(method, pathname) {
  if (pathname === "/checks") {
    return method === "GET" || method === "HEAD" || method === "POST" || method === "OPTIONS";
  }
  if (isReadOnlyPath(pathname)) {
    return method === "GET" || method === "HEAD" || method === "OPTIONS";
  }
  if (pathname === "/checks/mcp") {
    return method === "POST" || method === "OPTIONS";
  }
  return false;
}

function isCacheableDiscovery(method, pathname) {
  if (method !== "GET" && method !== "HEAD") return false;
  return (
    pathname === "/checks" ||
    pathname === "/checks/openapi.json" ||
    pathname === "/checks/bot.txt" ||
    pathname === "/checks/.well-known/x402"
  );
}

export default {
  async fetch(request, _env, ctx) {
    const url = new URL(request.url);
    const { method } = request;
    const { pathname } = url;

    if (/%(?:2e|2f|5c)/i.test(request.url) || pathname.includes("..")) {
      return new Response(method === "HEAD" ? null : '{"error":"not_found"}', {
        status: 404,
        headers: { ...SECURITY_HEADERS, "Content-Type": "application/json", "Cache-Control": "no-store" },
      });
    }

    // Root & domain-level discovery routes owned directly by verifier
    if (pathname === "/" && (method === "GET" || method === "HEAD")) {
      const link = [
        `<${ORIGIN}/llms.txt>; rel="describedby"; type="text/markdown"`,
        `<${ORIGIN}/checks/openapi.json>; rel="service-desc"; type="application/openapi+json"`,
        `<${ORIGIN}/.well-known/mcp.json>; rel="service-desc"; type="application/json"`,
        `<${ORIGIN}/.well-known/x402>; rel="payment"; type="application/json"`,
      ].join(", ");
      const accept = request.headers.get("accept");
      if (accept && /text\/markdown/i.test(accept) && !/text\/html/i.test(accept)) {
        return staticResponse(method, rootText(), "text/markdown; charset=utf-8", { Vary: "Accept", Link: link });
      }
      if (accept && /text\/plain/i.test(accept) && !/text\/html/i.test(accept) && !/application\/json/i.test(accept)) {
        return staticResponse(method, rootText(), "text/plain; charset=utf-8", { Vary: "Accept", Link: link });
      }
      if (wantsHtml(accept)) {
        return staticResponse(method, rootHtml(), "text/html; charset=utf-8", {
          Vary: "Accept",
          Link: link,
          "Content-Security-Policy": ROOT_CSP,
        });
      }
      return staticResponse(method, JSON.stringify(rootJson()), "application/json; charset=utf-8", {
        Vary: "Accept",
        Link: link,
      });
    }

    if (method === "GET" || method === "HEAD") {
      if (pathname === "/llms.txt") return staticResponse(method, llmsTxt(), "text/plain; charset=utf-8");
      if (pathname === "/robots.txt") return staticResponse(method, robotsTxt(), "text/plain; charset=utf-8");
      if (pathname === "/sitemap.xml") return staticResponse(method, sitemapXml(), "application/xml; charset=utf-8");
      if (pathname === "/favicon.ico") {
        return new Response(null, { status: 204, headers: { ...SECURITY_HEADERS, "Cache-Control": "public, max-age=86400" } });
      }
      if (pathname === "/.well-known/x402" || pathname === "/.well-known/x402.json") {
        return staticResponse(method, JSON.stringify(wellKnownX402()), "application/json; charset=utf-8");
      }
      if (pathname === "/.well-known/mcp.json") {
        return staticResponse(method, JSON.stringify(wellKnownMcp()), "application/json; charset=utf-8");
      }
      if (pathname === "/.well-known/glama.json") {
        return staticResponse(
          method,
          JSON.stringify({ $schema: "https://glama.ai/mcp/schemas/server.json", maintainers: ["wetwarehq"] }),
          "application/json; charset=utf-8",
          { "Cache-Control": "public, max-age=3600" },
        );
      }
      if (pathname === "/.well-known/agent-card.json") {
        return staticResponse(method, JSON.stringify(agentCard()), "application/json; charset=utf-8");
      }
      if (pathname === "/.well-known/agent.json") {
        return new Response(null, {
          status: 301,
          headers: { ...SECURITY_HEADERS, Location: `${ORIGIN}/.well-known/agent-card.json`, "Cache-Control": "public, max-age=3600" },
        });
      }
      if (pathname === "/.well-known/security.txt") {
        return staticResponse(method, securityTxt(), "text/plain; charset=utf-8", { "Cache-Control": "public, max-age=86400" });
      }
      if (pathname.startsWith("/.well-known/")) {
        return new Response(method === "HEAD" ? null : '{"error":"not_found"}', {
          status: 404,
          headers: { ...SECURITY_HEADERS, "Content-Type": "application/json", "Cache-Control": "public, max-age=3600" },
        });
      }
    }

    if (pathname === "/checks/mcp" && (method === "GET" || method === "HEAD")) {
      return new Response(
        method === "HEAD"
          ? null
          : '{"error":"method_not_allowed","message":"POST JSON-RPC 2.0 to /checks/mcp"}',
        {
          status: 405,
          headers: {
            ...CORS_HEADERS,
            Allow: "POST, OPTIONS",
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
          },
        },
      );
    }

    if (!isAllowedProxy(method, pathname)) {
      return new Response(
        method === "HEAD"
          ? null
          : JSON.stringify({ error: "not_found", service: "wetware-verifier", docs: `${ORIGIN}/checks` }),
        {
          status: 404,
          headers: {
            ...SECURITY_HEADERS,
            "Content-Type": "application/json",
            "Cache-Control": "no-store",
          },
        },
      );
    }

    if (method === "OPTIONS" && pathname !== "/checks/mcp") {
      return new Response(null, {
        status: 204,
        headers: {
          ...CORS_HEADERS,
          "Cache-Control": "no-store",
        },
      });
    }

    const cacheable = isCacheableDiscovery(method, pathname);
    const cache = cacheable && typeof caches !== "undefined" ? caches.default : null;
    const cacheKey = cacheable
      ? new Request(url.origin + pathname + url.search, {
          method: "GET",
          headers: { Accept: request.headers.get("accept") || "*/*" },
        })
      : null;

    if (cache && cacheKey) {
      const hit = await cache.match(cacheKey);
      if (hit) {
        const hitHeaders = new Headers(hit.headers);
        hitHeaders.set("X-Edge-Cache", "HIT");
        if (method === "HEAD") {
          return new Response(null, {
            status: hit.status,
            statusText: hit.statusText,
            headers: hitHeaders,
          });
        }
        return new Response(hit.body, {
          status: hit.status,
          statusText: hit.statusText,
          headers: hitHeaders,
        });
      }
    }

    const headers = new Headers();
    for (const name of FORWARDED) {
      const value = request.headers.get(name);
      if (value !== null) headers.set(name, value);
    }

    // Translate HEAD to GET upstream so liveness probes work even if upstream lacks do_HEAD.
    const upstreamMethod = method === "HEAD" ? "GET" : method;
    const init = { method: upstreamMethod, headers, redirect: "manual" };
    if (upstreamMethod !== "GET" && upstreamMethod !== "HEAD" && upstreamMethod !== "OPTIONS") {
      init.body = await request.arrayBuffer();
    }
    const upstream = await fetch(UPSTREAM + pathname + url.search, init);
    const responseHeaders = new Headers(upstream.headers);
    for (const [k, v] of Object.entries(SECURITY_HEADERS)) responseHeaders.set(k, v);

    if (cacheable && upstream.status === 200) {
      responseHeaders.set("Cache-Control", "public, max-age=300, s-maxage=300");
      responseHeaders.set("Vary", "Accept");
      responseHeaders.set("X-Edge-Cache", "MISS");
      const cacheableRes = new Response(upstream.body, {
        status: upstream.status,
        statusText: upstream.statusText,
        headers: responseHeaders,
      });
      if (cache && cacheKey) {
        const toStore = cacheableRes.clone();
        const putPromise = cache.put(cacheKey, toStore);
        if (ctx && typeof ctx.waitUntil === "function") {
          ctx.waitUntil(putPromise);
        } else {
          await putPromise;
        }
      }
      if (method === "HEAD") {
        await cacheableRes.body?.cancel();
        return new Response(null, {
          status: cacheableRes.status,
          statusText: cacheableRes.statusText,
          headers: responseHeaders,
        });
      }
      return cacheableRes;
    }

    responseHeaders.set("Cache-Control", "no-store");
    if (method === "HEAD") {
      await upstream.body?.cancel();
      return new Response(null, {
        status: upstream.status,
        statusText: upstream.statusText,
        headers: responseHeaders,
      });
    }
    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: responseHeaders,
    });
  },
};
