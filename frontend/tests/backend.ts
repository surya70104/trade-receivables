// A made-up backend for screen tests. It records every request.
import { vi } from "vitest";

export const ID = "11111111-1111-4111-8111-111111111111";

export const ENGAGEMENT = {
  id: ID,
  reference: "DEMO-1",
  client_name: "Made-up Client",
  periods: [
    { kind: "current", reporting_date: "2026-03-31", book_balance: null },
    { kind: "prior", reporting_date: "2025-03-31", book_balance: "1234567.50" },
  ],
};

export const answer = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status });

export type Reply = () => Response | Promise<Response>;

/** Routes are "METHOD /path". Any other request fails the test. */
export function backend(routes: Record<string, Reply>) {
  const calls: { key: string; init: RequestInit | undefined }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (path: string, init?: RequestInit) => {
      const key = `${init?.method ?? "GET"} ${path}`;
      calls.push({ key, init });
      const reply = routes[key];
      if (!reply) throw new Error(`unexpected request ${key}`);
      return reply();
    }),
  );
  return {
    calls,
    sent: (key: string) => calls.filter((c) => c.key === key),
  };
}
