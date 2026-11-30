// Every call to the backend goes through this file. Money stays text in both directions.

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

export const PAGE_SIZE = 100;

export interface Bill {
  id: string;
  party_code: string;
  party_name: string | null;
  in_customer_list: boolean;
  ledger: string | null;
  bill_number: string | null;
  bill_date: string | null;
  amount: string;
  due_date: string | null;
  no_due_date_agreed: boolean | null;
  transaction_date: string | null;
  current_status: "current" | "non_current" | null;
  unbilled: boolean | null;
  disputed: boolean | null;
  credit_quality: "good" | "significant_increase" | "impaired" | null;
  secured: boolean | null;
}

export interface BillPage {
  total: number;
  limit: number;
  offset: number;
  bills: Bill[];
}

export interface Totals {
  bills: number;
  positive: string;
  credit: string;
  net: string;
}

export interface CustomerAmounts extends Totals {
  share_percent: string | null;
}

export interface PartySummary {
  total_customers: number;
  limit: number;
  offset: number;
  share_rule_status: string;
  years: {
    kind: PeriodKind;
    reporting_date: string;
    totals: Totals & { positive_net_total: string };
  }[];
  customers: {
    party_code: string;
    party_name: string | null;
    in_customer_list: boolean;
    current: CustomerAmounts;
    prior: CustomerAmounts | null;
  }[];
}

const pageQuery = (page: number) => ({
  limit: String(PAGE_SIZE),
  offset: String((page - 1) * PAGE_SIZE),
});

export async function listBills(
  id: string,
  year: PeriodKind,
  customer: string | null,
  page: number,
): Promise<BillPage> {
  const query = new URLSearchParams({ period: year, ...pageQuery(page) });
  if (customer) query.set("party_code", customer);
  const body = await request(`${engagementPath(id)}/bills?${query}`);
  if (!isObject(body) || !Array.isArray(body.bills)) {
    throw new ApiError("The backend's answer could not be read.", 200);
  }
  return body as unknown as BillPage;
}

export async function getPartySummary(id: string, page: number): Promise<PartySummary> {
  const query = new URLSearchParams(pageQuery(page));
  const body = await request(`${engagementPath(id)}/party-summary?${query}`);
  if (!isObject(body) || !Array.isArray(body.customers) || !Array.isArray(body.years)) {
    throw new ApiError("The backend's answer could not be read.", 200);
  }
  return body as unknown as PartySummary;
}
