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

function isAllowed(method, pathname) {
  if (pathname === "/checks") return method === "GET" || method === "POST";
  if (
    pathname === "/checks/openapi.json" ||
    pathname === "/checks/bot.txt" ||
    pathname === "/checks/.well-known/x402"
  ) {
    return method === "GET";
  }
  if (pathname === "/checks/mcp") return method === "POST" || method === "OPTIONS";
  if (JOB_PATH.test(pathname)) return method === "GET";
  return false;
}

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (!isAllowed(request.method, url.pathname)) {
      return new Response('{"error":"not_found"}', {
        status: 404,
        headers: {
          "Content-Type": "application/json",
          "Cache-Control": "no-store",
        },
      });
    }
    const headers = new Headers();
    for (const name of FORWARDED) {
      const value = request.headers.get(name);
      if (value !== null) headers.set(name, value);
    }
    const init = { method: request.method, headers, redirect: "manual" };
    if (request.method !== "GET" && request.method !== "HEAD" && request.method !== "OPTIONS") {
      init.body = await request.arrayBuffer();
    }
    const upstream = await fetch(UPSTREAM + url.pathname + url.search, init);
    const response = new Response(upstream.body, upstream);
    response.headers.set("Cache-Control", "no-store");
    return response;
  },
};
