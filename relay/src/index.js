// Usage relay: accepts anonymous review-bench events and forwards a cleaned copy to an OTLP backend
// (for example Grafana Cloud). The backend token stays here as a secret, never in the public package.
// The client IP is not forwarded or stored.

import { MAX_BYTES, sanitize } from "./sanitize.js";

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (!env.OTLP_AUTH || !env.OTLP_ENDPOINT || !env.OTLP_ENDPOINT.startsWith("https://")) {
      return new Response("relay not configured", { status: 503 });
    }
    if (request.method !== "POST" || url.pathname !== "/v1/logs") {
      return new Response("not found", { status: 404 });
    }
    if (Number(request.headers.get("content-length") || 0) > MAX_BYTES) {
      return new Response("too large", { status: 413 });
    }
    const text = await request.text();
    if (text.length > MAX_BYTES) return new Response("too large", { status: 413 });

    let body;
    try {
      body = JSON.parse(text);
    } catch {
      return new Response("bad json", { status: 400 });
    }
    const clean = sanitize(body, String(BigInt(Date.now()) * 1000000n));
    if (!clean) return new Response("not a review-bench event", { status: 400 });

    if (env.LIMITER) {
      const { success } = await env.LIMITER.limit({ key: clean.installId });
      if (!success) return new Response("slow down", { status: 429 });
    }

    const upstream = await fetch(env.OTLP_ENDPOINT.replace(/\/$/, "") + "/v1/logs", {
      method: "POST",
      headers: { "Content-Type": "application/json", Authorization: env.OTLP_AUTH },
      body: JSON.stringify(clean.payload),
    });
    // The upstream status code (only the number) helps the maintainer debug setup, e.g. 401 = wrong OTLP_AUTH.
    return new Response(null, { status: upstream.ok ? 204 : 502, headers: { "X-Upstream-Status": String(upstream.status) } });
  },
};
