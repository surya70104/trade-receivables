// Every call to the backend goes through this file. Money stays text in both directions.

import { requireActor } from "./actor";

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
  // Empty on engagements created before these were asked for.
  client_address?: string | null;
  audit_type?: AuditType | null;
  periods: Period[];
  // True while the approved paper is read-only. Only the engagement screen gets it.
  locked?: boolean;
  // The name of the saved bills file. Only the engagement screen gets it.
  uploaded_file_name?: string | null;
}

// Only audits in which trade receivables are examined.
export type AuditType = "statutory" | "tax" | "internal" | "stock";

export const AUDIT_TYPE_NAME: Record<AuditType, string> = {
  statutory: "Statutory audit",
  tax: "Tax audit",
  internal: "Internal audit",
  stock: "Stock and book-debts audit",
};

export interface NewEngagement {
  reference: string;
  client_name: string;
  client_address?: string;
  audit_type?: AuditType | "";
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
  client_address: "Client address",
  audit_type: "Type of audit",
  prior_reporting_date: "Previous year-end",
  amount: "Amount",
  file: "File",
  operational_day_limits: "Day ranges",
  book_tolerance: "Allowed difference",
  note: "Note",
  status: "Response",
  happened_on: "Date",
  party_code: "Customer code",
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

export async function request(path: string, init?: RequestInit): Promise<unknown> {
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

export const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const engagementPath = (id: string) => `/api/engagements/${encodeURIComponent(id)}`;

export async function listEngagements(): Promise<Engagement[]> {
  const body = await request("/api/engagements");
  if (!Array.isArray(body)) throw new ApiError("The backend's answer could not be read.", 200);
  return body as Engagement[];
}

export async function getEngagement(id: string): Promise<Engagement> {
  return (await request(engagementPath(id))) as Engagement;
}

export interface NewEngagementWithData extends NewEngagement {
  current_book_balance: string;
  prior_book_balance: string;
  file: File | null;
}

/** Creates the engagement, its book balances and its bills in one step. If anything is
 * wrong, including one row of the file, nothing is saved. */
export async function createEngagementWithData(
  data: NewEngagementWithData,
): Promise<Engagement> {
  const form = new FormData();
  form.append("reference", data.reference);
  form.append("client_name", data.client_name);
  form.append("current_reporting_date", data.current_reporting_date);
  form.append("client_address", (data.client_address ?? "").trim());
  form.append("audit_type", data.audit_type ?? "");
  if (data.prior_reporting_date) form.append("prior_reporting_date", data.prior_reporting_date);
  form.append("current_book_balance", data.current_book_balance.trim());
  form.append("prior_book_balance", data.prior_book_balance.trim());
  const typed = data.current_book_balance.trim() || data.prior_book_balance.trim();
  form.append("recorded_by", typed ? requireActor() : "unused");
  if (data.file) form.append("file", data.file);
  return (await request("/api/engagements/with-data", { method: "POST", body: form })) as Engagement;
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
  const data = { amount, recorded_by: requireActor() };
  return (await request(path, json("PUT", data))) as Engagement;
}

export interface ChangeHistory {
  // Newest first. A missing time means the value was saved before history began.
  book_balances: {
    period: PeriodKind;
    amount: string;
    recorded_by?: string | null;
    recorded_at: string | null;
  }[];
  settings: {
    operational_day_limits: number[] | null;
    book_tolerance: string | null;
    recorded_by?: string | null;
    recorded_at: string | null;
  }[];
}

export async function getChangeHistory(id: string): Promise<ChangeHistory> {
  return (await request(`${engagementPath(id)}/history`)) as ChangeHistory;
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
  // What the bill is for. Missing on older backends; null means not given.
  nature?: "goods" | "services" | "not_trade" | null;
  description?: string | null;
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

export interface Cell {
  bills: number;
  amount: string;
}

export interface AgeColumn {
  key: string;
  label: string;
}

export interface OperationalAgeing {
  status: string;
  basis: string;
  columns: AgeColumn[];
  years: {
    kind: PeriodKind;
    reporting_date: string;
    totals: Record<string, Cell>;
    total: Cell;
    total_customers: number;
    customers: {
      party_code: string;
      party_name: string | null;
      in_customer_list: boolean;
      cells: Record<string, Cell>;
      total: Cell;
    }[];
  }[];
}

export interface StatutoryTable {
  key: string;
  label: string;
  rows: { key: string; label: string; cells: Record<string, Cell>; total: Cell }[];
  column_totals: Record<string, Cell>;
  total: Cell;
}

export interface StatutoryAgeing {
  status: string;
  basis: string;
  columns: AgeColumn[];
  years: {
    kind: PeriodKind;
    reporting_date: string;
    tables: StatutoryTable[];
    total_in_tables: Cell;
    credit_balances_outside_tables: Cell;
    net_of_all_bills: string;
    sub_classification: Record<string, Cell>;
    director_related: Record<string, Cell>;
    information_complete: boolean;
    disclosure_status: string;
    missing_information: string[];
    // The same bills counted from the bill date: for comparison, not for disclosure.
    bill_date_comparison?: {
      key: string;
      label: string;
      for_disclosure: Cell;
      from_bill_date: Cell;
    }[];
  }[];
}

export interface Settings {
  operational_day_limits: number[];
  book_tolerance: string;
  book_tolerance_is_standard: boolean;
}

async function ageing(path: string): Promise<unknown> {
  const body = await request(path);
  if (!isObject(body) || !Array.isArray(body.columns) || !Array.isArray(body.years)) {
    throw new ApiError("The backend's answer could not be read.", 200);
  }
  return body;
}

export async function getOperationalAgeing(id: string, page: number): Promise<OperationalAgeing> {
  const query = new URLSearchParams(pageQuery(page));
  return (await ageing(`${engagementPath(id)}/operational-ageing?${query}`)) as OperationalAgeing;
}

export async function getStatutoryAgeing(id: string): Promise<StatutoryAgeing> {
  return (await ageing(`${engagementPath(id)}/statutory-ageing`)) as StatutoryAgeing;
}

export async function getSettings(id: string): Promise<Settings> {
  const body = await request(`${engagementPath(id)}/settings`);
  if (!isObject(body) || !Array.isArray(body.operational_day_limits)) {
    throw new ApiError("The backend's answer could not be read.", 200);
  }
  return body as unknown as Settings;
}

/** The backend replaces both settings, so the allowed book difference is always sent back
 * unchanged. Leaving the day limits out puts the standard ranges back. */
export async function saveDayLimits(
  id: string,
  dayLimits: number[] | null,
  bookTolerance: string | null,
): Promise<Settings> {
  const data = {
    ...(dayLimits ? { operational_day_limits: dayLimits } : {}),
    ...(bookTolerance === null ? {} : { book_tolerance: bookTolerance }),
    recorded_by: requireActor(),
  };
  return (await request(`${engagementPath(id)}/settings`, json("PUT", data))) as Settings;
}

export type ResponseStatus = "follow_up" | "reviewed";

export interface SavedResponse {
  status: ResponseStatus;
  note: string;
  created_at: string;
}

export interface ResponseHistory {
  bill_id: string;
  code: string;
  responses: SavedResponse[];
}

export interface Flag {
  code: string;
  title: string;
  message: string;
  period: PeriodKind;
  bill_id: string;
  party_code: string;
  party_name: string | null;
  ledger: string | null;
  bill_number: string | null;
  bill_date: string | null;
  amount: string;
  severity: "attention" | "information";
  response: SavedResponse | null;
  response_count: number;
}

export interface OtherFlag {
  code: string;
  title: string;
  message: string;
  period: PeriodKind;
  party_code: string | null;
  party_name: string | null;
  difference: string;
  explained: boolean;
}

export interface FlagPage {
  counts: Record<string, number>;
  total: number;
  limit: number;
  offset: number;
  exceptions: Flag[];
  other_exceptions: OtherFlag[];
}

export type CheckResult = "passed" | "failed" | "not_checked";

export interface Check {
  code: string;
  title: string;
  result: CheckResult;
  expected: string | null;
  found: string | null;
  difference: string | null;
  allowed_difference: string | null;
  note: string | null;
}

export interface Checks {
  note: string;
  years: {
    kind: PeriodKind;
    reporting_date: string;
    bills: number;
    checks: Check[];
    book_comparison: {
      book_balance: string | null;
      positive_bills: string;
      credit_bills: string;
      net_of_all_bills: string;
      positive_minus_book: string | null;
      net_minus_book: string | null;
      explained: boolean;
      reasons: DifferenceReason[];
    };
  }[];
}

export interface DifferenceReason {
  reason: string;
  recorded_by: string;
  book_amount: string;
  positive_bills: string;
  difference: string;
  recorded_at: string;
  applies: boolean;
}

export async function addDifferenceReason(
  id: string,
  kind: PeriodKind,
  data: { book_amount: string; positive_bills: string; reason: string; recorded_by: string },
): Promise<Checks> {
  const path = `${engagementPath(id)}/periods/${kind}/reconciliation-reasons`;
  const body = await request(path, json("POST", data));
  if (!isObject(body) || !Array.isArray(body.years)) {
    throw new ApiError("The backend's answer could not be read.", 200);
  }
  return body as unknown as Checks;
}

export const unreadable = () => new ApiError("The backend's answer could not be read.", 200);

export async function listFlags(
  id: string,
  year: PeriodKind | null,
  code: string | null,
  page: number,
): Promise<FlagPage> {
  const query = new URLSearchParams(pageQuery(page));
  if (year) query.set("period", year);
  if (code) query.set("code", code);
  const body = await request(`${engagementPath(id)}/exceptions?${query}`);
  if (!isObject(body) || !Array.isArray(body.exceptions) || !isObject(body.counts)) {
    throw unreadable();
  }
  return body as unknown as FlagPage;
}

function history(body: unknown): ResponseHistory {
  if (!isObject(body) || !Array.isArray(body.responses)) throw unreadable();
  return body as unknown as ResponseHistory;
}

export async function addResponse(
  id: string,
  data: { bill_id: string; code: string; status: ResponseStatus; note: string },
): Promise<ResponseHistory> {
  const named = { ...data, recorded_by: requireActor() };
  return history(await request(`${engagementPath(id)}/exception-responses`, json("POST", named)));
}

export async function getResponses(
  id: string,
  billId: string,
  code: string,
): Promise<ResponseHistory> {
  const query = new URLSearchParams({ bill_id: billId, code });
  return history(await request(`${engagementPath(id)}/exception-responses?${query}`));
}

export async function getChecks(id: string): Promise<Checks> {
  const body = await request(`${engagementPath(id)}/checks`);
  if (!isObject(body) || !Array.isArray(body.years)) throw unreadable();
  return body as unknown as Checks;
}

/** The backend replaces both settings, so the day ranges are always sent back unchanged.
 * Leaving the allowed difference out puts the standard 0.00 back. */
export async function saveTolerance(
  id: string,
  dayLimits: number[],
  bookTolerance: string | null,
): Promise<Settings> {
  const data = {
    operational_day_limits: dayLimits,
    ...(bookTolerance === null ? {} : { book_tolerance: bookTolerance }),
    recorded_by: requireActor(),
  };
  return (await request(`${engagementPath(id)}/settings`, json("PUT", data))) as Settings;
}

export type ConfirmationAction =
  | "sent"
  | "follow_up"
  | "reply"
  | "reliability"
  | "no_reply"
  | "investigated"
  | "alternative"
  | "refused"
  | "withdrawn"
  | "undelivered";

export type RequestType = "positive" | "negative";

export type ConfirmationStatus =
  | "selected"
  | "withdrawn"
  | "waiting"
  | "no_response"
  | "check_reply"
  | "agrees"
  | "difference"
  | "difference_explained"
  | "misstatement"
  | "unreliable"
  | "refused"
  | "alternative_done"
  | "alternative_insufficient"
  | "undelivered"
  | "no_disagreement";

export type ConfirmationShow = "all" | "selected" | "needs_work";

export interface NewEntry {
  action: ConfirmationAction;
  happened_on: string;
  note: string;
  outcome?: string;
  amount?: string;
  direct?: boolean;
  reply_necessary?: boolean;
  control_confirmed?: boolean;
  request_type?: RequestType;
  only_substantive?: boolean;
  low_risk_and_controls?: boolean;
  many_small_similar?: boolean;
  low_exception_rate?: boolean;
  no_reason_to_disregard?: boolean;
}

export interface SavedEntry {
  action: ConfirmationAction;
  happened_on: string;
  note: string;
  outcome: string | null;
  amount: string | null;
  direct: boolean | null;
  reply_necessary: boolean | null;
  request_type: RequestType | null;
  only_substantive: boolean | null;
  recorded_at: string;
}

export interface Selection {
  reason: string;
  method: string;
  recorded_at: string;
}

export interface SelectionInput {
  selection_reason: string;
  selection_method: string;
}

export interface Confirmation {
  id: string;
  selection: Selection | null;
  book_amount: string;
  status: ConfirmationStatus;
  needs_work: boolean;
  request_type: RequestType | null;
  reply_necessary: boolean | null;
  replied_amount: string | null;
  difference: string | null;
  alerts: string[];
  allowed_actions: ConfirmationAction[];
  history: SavedEntry[];
}

export interface ConfirmationCustomer {
  party_code: string;
  party_name: string | null;
  in_customer_list: boolean;
  bills: number;
  positive: string;
  credit: string;
  net: string;
  confirmation: Confirmation | null;
}

export interface ConfirmationPage {
  reporting_date: string;
  summary: {
    customers: number;
    chosen: number;
    needs_work: number;
    by_status: Record<string, number>;
    chosen_positive_net: string;
    positive_net_total: string;
    chosen_percent: string | null;
  };
  total: number;
  limit: number;
  offset: number;
  customers: ConfirmationCustomer[];
}

export async function listConfirmations(
  id: string,
  show: ConfirmationShow,
  page: number,
): Promise<ConfirmationPage> {
  const query = new URLSearchParams(pageQuery(page));
  if (show !== "all") query.set("show", show);
  const body = await request(`${engagementPath(id)}/confirmations?${query}`);
  if (!isObject(body) || !Array.isArray(body.customers) || !isObject(body.summary)) {
    throw unreadable();
  }
  return body as unknown as ConfirmationPage;
}

function confirmation(body: unknown): Confirmation {
  if (!isObject(body) || !Array.isArray(body.history)) throw unreadable();
  return body as unknown as Confirmation;
}

export async function chooseCustomer(
  id: string,
  partyCode: string,
  selection: SelectionInput,
): Promise<Confirmation> {
  const path = `${engagementPath(id)}/confirmations`;
  const data = { party_code: partyCode, ...selection, recorded_by: requireActor() };
  return confirmation(await request(path, json("POST", data)));
}

export async function addSelection(
  id: string,
  confirmationId: string,
  selection: SelectionInput,
): Promise<Confirmation> {
  const path = `${engagementPath(id)}/confirmations/${encodeURIComponent(confirmationId)}/selection`;
  const named = { ...selection, recorded_by: requireActor() };
  return confirmation(await request(path, json("POST", named)));
}

export async function recordStep(
  id: string,
  confirmationId: string,
  entry: NewEntry,
): Promise<Confirmation> {
  const path = `${engagementPath(id)}/confirmations/${encodeURIComponent(confirmationId)}/entries`;
  const named = { ...entry, recorded_by: requireActor() };
  return confirmation(await request(path, json("POST", named)));
}
