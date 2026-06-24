import { vi } from "vitest";

type Handler = (url: string, init?: RequestInit) => unknown | Promise<unknown>;

interface Route {
  method: string;
  test: (url: string) => boolean;
  handler: Handler;
}

/**
 * Tiny deterministic fetch router for tests. Avoids a network layer dependency
 * while letting tests register per-endpoint JSON or error responses.
 */
export class FetchMock {
  private routes: Route[] = [];

  on(method: string, match: string | RegExp, handler: Handler) {
    this.routes.push({
      method: method.toUpperCase(),
      test: (url) =>
        typeof match === "string" ? url.includes(match) : match.test(url),
      handler,
    });
    return this;
  }

  json(method: string, match: string | RegExp, body: unknown, status = 200) {
    return this.on(method, match, () =>
      new Response(JSON.stringify(body), {
        status,
        headers: { "content-type": "application/json" },
      }),
    );
  }

  error(method: string, match: string | RegExp, status = 500, detail = "boom") {
    return this.on(method, match, () =>
      new Response(JSON.stringify({ detail }), {
        status,
        headers: { "content-type": "application/json" },
      }),
    );
  }

  install() {
    const impl = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === "string" ? input : input.toString();
      const method = (init?.method ?? "GET").toUpperCase();
      const route = this.routes.find((r) => r.method === method && r.test(url));
      if (!route) {
        return new Response(JSON.stringify({ detail: "not found" }), {
          status: 404,
          headers: { "content-type": "application/json" },
        });
      }
      const out = await route.handler(url, init);
      return out instanceof Response
        ? out
        : new Response(JSON.stringify(out), {
            status: 200,
            headers: { "content-type": "application/json" },
          });
    });
    vi.stubGlobal("fetch", impl);
    return impl;
  }
}
