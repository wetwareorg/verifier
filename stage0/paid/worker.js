function escapeHtml(value) {
  return value.replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (request.method !== "GET" || url.pathname !== "/checks/paid") {
      return new Response("Not found", { status: 404 });
    }

    const candidate = url.searchParams.get("session_id") ?? "";
    const sessionId = /^cs_(test|live)_[A-Za-z0-9]+$/.test(candidate)
      ? escapeHtml(candidate)
      : "missing or invalid session id";
    const html = `<!doctype html><html lang="en"><meta charset="utf-8"><title></title><body><main><p>Session ID: ${sessionId}</p><p>Retry the same <code>POST /checks</code> body with <code>X-Stripe-Checkout-Session: &lt;id&gt;</code> to get your <code>202</code> and job <code>Location</code>.</p><p>The redirect is a hint, not the receipt: payment is checked server-side against Stripe on that retry, and a missing redirect is not a missing payment.</p></main></body></html>`;
    return new Response(html, {
      status: 200,
      headers: {
        "Content-Type": "text/html; charset=utf-8",
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
      },
    });
  },
};
