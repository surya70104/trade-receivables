// Every call to the backend goes through this file.

export interface Health {
  status: "ok";
  module: string;
  version: string;
  database: "not_configured" | "connected" | "unreachable";
}

function isHealth(value: unknown): value is Health {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return (
    v.status === "ok" &&
    v.module === "trade-receivables" &&
    typeof v.version === "string" &&
    (v.database === "not_configured" || v.database === "connected" || v.database === "unreachable")
  );
}

export async function getHealth(): Promise<Health> {
  const response = await fetch("/api/health");
  if (!response.ok) throw new Error(`The backend answered with status ${response.status}`);
  const body: unknown = await response.json();
  // Guards against another app answering on the backend's port.
  if (!isHealth(body)) throw new Error("The answer did not come from the Trade Receivables backend");
  return body;
}
