// Every call to the backend goes through this file. Money stays text in both directions.

export interface Health {
  status: "ok";
  module: string;
  version: string;
  database: "not_configured" | "connected" | "unreachable";
}

export type PeriodKind = "current" | "prior";

export interface Period {
  kind: PeriodKind;
  reporting_date: string;
  book_balance: string | null;
}

export interface Engagement {
  id: string;
  reference: string;
  client_name: string;
  periods: Period[];
}

export interface NewEngagement {
  reference: string;
  client_name: string;
  current_reporting_date: string;
  prior_reporting_date: string | null;
}

export interface UploadResult {
  file_name: string;
  bills: number;
  customers: number;
  bills_not_in_customer_list: number;
  undated_bills: number;
  totals: { kind: PeriodKind; bills: number; amount: string }[];
}

export interface FileProblem {
  sheet: string | null;
  row: number | null;
  column: string | null;
  message: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number | null,
    readonly problems: FileProblem[] = [],
    readonly problemCount = 0,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const FIELD_NAMES: Record<string, string> = {
  reference: "Engagement reference",
  client_name: "Client name",
  current_reporting_date: "Current year-end",
  prior_reporting_date: "Previous year-end",
  amount: "Amount",
  file: "File",
};

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

/** Turns the backend's refusal into words. */
function refusal(status: number, body: unknown): ApiError {
  if (isObject(body)) {
    const { detail, problems, problem_count } = body;
    if (typeof detail === "string") {
      const list = Array.isArray(problems) ? (problems as FileProblem[]) : [];
      const count = typeof problem_count === "number" ? problem_count : list.length;
      return new ApiError(detail, status, list, count);
    }
    if (Array.isArray(detail)) {
      const messages = detail.filter(isObject).map((item) => {
        const place = Array.isArray(item.loc) ? String(item.loc[item.loc.length - 1]) : "";
        const text = String(item.msg ?? "is not valid").replace(/^Value error, /, "");
        return FIELD_NAMES[place] ? `${FIELD_NAMES[place]}: ${text}` : text;
      });
      if (messages.length) return new ApiError(messages.join(". "), status);
    }
  }
  return new ApiError(
    `The backend did not answer properly (status ${status}). Check that it is running.`,
    status,
  );
}

async function request(path: string, init?: RequestInit): Promise<unknown> {
  let response: Response;
  try {
    response = await (init ? fetch(path, init) : fetch(path));
  } catch {
    throw new ApiError("Cannot reach the backend. Check that it is running.", null);
  }
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    if (response.ok) {
      throw new ApiError("The backend's answer could not be read.", response.status);
    }
  }
  if (!response.ok) throw refusal(response.status, body);
  return body;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

function isHealth(value: unknown): value is Health {
  return (
    isObject(value) &&
    value.status === "ok" &&
    value.module === "trade-receivables" &&
    typeof value.version === "string" &&
    (value.database === "not_configured" ||
      value.database === "connected" ||
      value.database === "unreachable")
  );
}

export async function getHealth(): Promise<Health> {
  const body = await request("/api/health");
  // Guards against another app answering on the backend's port.
  if (!isHealth(body)) throw new Error("The answer did not come from the Trade Receivables backend");
  return body;
}

const engagementPath = (id: string) => `/api/engagements/${encodeURIComponent(id)}`;

export async function listEngagements(): Promise<Engagement[]> {
  const body = await request("/api/engagements");
  if (!Array.isArray(body)) throw new ApiError("The backend's answer could not be read.", 200);
  return body as Engagement[];
}

export async function getEngagement(id: string): Promise<Engagement> {
  return (await request(engagementPath(id))) as Engagement;
}

export async function createEngagement(data: NewEngagement): Promise<Engagement> {
  return (await request("/api/engagements", json("POST", data))) as Engagement;
}

export async function setBookBalance(
  id: string,
  kind: PeriodKind,
  amount: string,
): Promise<Engagement> {
  const path = `${engagementPath(id)}/periods/${kind}/book-balance`;
  return (await request(path, json("PUT", { amount }))) as Engagement;
}

export const TEMPLATE_URL = "/api/upload-template";

export async function uploadFile(id: string, file: File): Promise<UploadResult> {
  const form = new FormData();
  form.append("file", file);
  return (await request(`${engagementPath(id)}/uploads`, {
    method: "POST",
    body: form,
  })) as UploadResult;
}
