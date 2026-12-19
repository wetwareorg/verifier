const UPSTREAM = "https://wetwarehq--verifier-stage0-serve.us-east.modal.run";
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
const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, HEAD, POST, OPTIONS",
  "Access-Control-Allow-Headers":
    "content-type, accept, authorization, mcp-protocol-version, mcp-session-id, payment-signature, x-payment, x-stripe-checkout-session",
  "Access-Control-Expose-Headers": "mcp-session-id, payment-required, payment-response",
};

function isReadOnlyPath(pathname) {
  return (
    pathname === "/checks/openapi.json" ||
    pathname === "/checks/bot.txt" ||
    pathname === "/checks/.well-known/x402" ||
    JOB_PATH.test(pathname)
  );
}

function isAllowed(method, pathname) {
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

export default {
  async fetch(request) {
    const url = new URL(request.url);
    const { method } = request;
    const { pathname } = url;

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

    if (!isAllowed(method, pathname)) {
      return new Response(method === "HEAD" ? null : '{"error":"not_found"}', {
        status: 404,
        headers: {
          "Content-Type": "application/json",
          "Cache-Control": "no-store",
        },
      });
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
