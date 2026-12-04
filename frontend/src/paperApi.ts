// Calls for procedure cards, evidence and the working paper. Money stays text.
import { ApiError, engagementPath, json, request, unreadable } from "./api";

export type Outcome = "no_exception" | "exception" | "not_completed";

export interface ProcedureInput {
  title: string;
  objective: string;
  work_done: string;
  finding: string;
  outcome: Outcome;
  done_by: string;
  test_date: string;
  evidence_examined: string;
  standard: string;
  withdrawn: boolean;
}

export interface ProcedureVersion
  extends Omit<ProcedureInput, "test_date" | "evidence_examined" | "standard"> {
  // Absent or empty on versions saved before it was asked.
  standard?: string | null;
  // Empty only on versions saved before these were recorded.
  test_date: string | null;
  evidence_examined: string | null;
  saved_at: string;
}

export interface Evidence {
  id: string;
  file_name: string;
  size: number;
  sha256: string;
  added_by: string;
  added_at: string;
}

export interface Procedure {
  id: string;
  number: number;
  current: ProcedureVersion;
  history: ProcedureVersion[];
  evidence: Evidence[];
}

export interface PaperText {
  body: string;
  source: "auditor" | "ai";
  model: string | null;
  saved_by: string;
}

export interface Signature {
  id: number;
  action:
    | "prepared"
    | "approved"
    | "returned"
    | "quality_approved"
    | "quality_returned"
    | "unlocked";
  name: string;
  identity: string;
  note: string;
  // On a review: what the reviewer reviewed.
  reviewed?: string | null;
  content_hash: string;
  prepared_id: number | null;
  signed_at: string;
}

export type PaperState =
  | "draft"
  | "signed"
  | "approved"
  | "returned"
  | "quality_approved"
  | "quality_returned"
  | "unlocked"
  | "changed_since_signed"
  | "changed_since_approved";

type Year = "current" | "prior";

/** Only the parts of the paper this screen shows. The PDF prints all of it. */
export interface PaperContent {
  sections: string[];
  // Absent from a copy signed before the planning and completion sections existed.
  phases?: { planning: PaperPhaseSection[]; completion: PaperPhaseSection[] };
  header: {
    client_name: string;
    reference: string;
    // Absent from a copy signed before they existed.
    client_address?: string | null;
    audit_type?: string | null;
    periods: { kind: Year; reporting_date: string; book_balance: string | null }[];
  };
  accounting_framework: PaperText | null;
  report_date: PaperText | null;
  // Absent from a copy signed before it existed.
  ageing_method?: string[];
  review_attention?: string[];
  significant_matters?: PaperText | null;
  materiality?: PaperText | null;
  performance_materiality?: PaperText | null;
  risk_assessment?: PaperText | null;
  sa705_impact?: PaperText | null;
  discussions?: PaperText | null;
  inconsistencies?: PaperText | null;
  scope: PaperText | null;
  objective: { objective: string; standards: string[] };
  tie_out: { years: { kind: Year; checks: { result: string }[] }[] };
  procedures: Procedure[];
  automatic_procedures: {
    title: string;
    standard?: string;
    performed: string;
    results: string[];
  }[];
  ageing: {
    citation: string;
    statutory: {
      years: {
        kind: Year;
        total_in_tables: { bills: number; amount: string };
        disclosure_status: string;
      }[];
    };
    top_customers: {
      party_code: string;
      party_name: string | null;
      current: { net: string; share_percent: string | null };
    }[];
    over_three_years: unknown[];
  };
  confirmations: { note: string; summary: { customers: number; chosen: number; needs_work: number } };
  exceptions: { items: { response: unknown }[]; other: unknown[] };
  register: Partial<Record<Year, unknown[]>>;
  conclusion: PaperText | null;
  not_decided: string;
  open_items: string[];
}

export type ReviewTextKind =
  | "significant_matters"
  | "discussions"
  | "inconsistencies"
  | "risk_assessment"
  | "sa705_impact";
export type AmountKind = "materiality" | "performance_materiality";

export interface AiState {
  // "local": the AI on this computer.
  provider?: "local" | "claude";
  available: boolean;
  model: string;
  reason: string | null;
}

export interface Paper {
  state: PaperState;
  content: PaperContent;
  content_hash: string;
  blockers: string[];
  signatures: Signature[];
  ai: AiState;
}

export interface AiPreview {
  ai: AiState;
  instructions: string;
  data: Record<string, unknown>;
}

const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null;

function paper(body: unknown): Paper {
  if (!isObject(body) || !isObject(body.content) || !Array.isArray(body.signatures)) {
    throw unreadable();
  }
  return body as unknown as Paper;
}

function procedure(body: unknown): Procedure {
  if (!isObject(body) || !Array.isArray(body.history) || !Array.isArray(body.evidence)) {
    throw unreadable();
  }
  return body as unknown as Procedure;
}

export async function listProcedures(id: string): Promise<Procedure[]> {
  const body = await request(`${engagementPath(id)}/procedures`);
  if (!isObject(body) || !Array.isArray(body.procedures)) throw unreadable();
  return body.procedures as Procedure[];
}

/** A new card when `cardId` is null, otherwise a new version of that card. */
export async function saveProcedure(
  id: string,
  cardId: string | null,
  data: ProcedureInput,
): Promise<Procedure> {
  const base = `${engagementPath(id)}/procedures`;
  const path = cardId ? `${base}/${encodeURIComponent(cardId)}/versions` : base;
  return procedure(await request(path, json("POST", data)));
}

export const MAX_EVIDENCE_BYTES = 5 * 1024 * 1024;

export async function addEvidence(
  id: string,
  cardId: string,
  file: File,
  addedBy: string,
): Promise<Procedure> {
  if (file.size > MAX_EVIDENCE_BYTES) throw new ApiError("The file is larger than 5 MB.", null);
  const form = new FormData();
  form.append("file", file);
  form.append("added_by", addedBy);
  const path = `${engagementPath(id)}/procedures/${encodeURIComponent(cardId)}/evidence`;
  return procedure(await request(path, { method: "POST", body: form }));
}

export const evidenceUrl = (id: string, fileId: string) =>
  `${engagementPath(id)}/evidence/${encodeURIComponent(fileId)}`;

export const pdfUrl = (id: string, version: "current" | "signed") =>
  `${engagementPath(id)}/paper/pdf?version=${version}`;

export async function getPaper(id: string): Promise<Paper> {
  return paper(await request(`${engagementPath(id)}/paper`));
}

async function post(id: string, path: string, data: unknown): Promise<Paper> {
  return paper(await request(`${engagementPath(id)}/paper/${path}`, json("POST", data)));
}

export const savePaperText = (
  id: string,
  kind:
    | "scope"
    | "conclusion"
    | "accounting_framework"
    | "report_date"
    | AmountKind
    | ReviewTextKind,
  body: string,
  savedBy: string,
) => post(id, "texts", { kind, body, saved_by: savedBy });

export const requestAiDraft = (id: string, requestedBy: string) =>
  post(id, "ai-draft", { requested_by: requestedBy, confirm_send: true });

export const signPaper = (
  id: string,
  data: {
    name: string;
    content_hash: string;
    confirm: boolean;
    acknowledge_open_items: boolean;
    evaluation: string;
  },
) => post(id, "sign", data);

export const qualityReview = (
  id: string,
  data: {
    approved_id: number;
    name: string;
    decision: "approved" | "returned";
    note: string;
    reviewed: string;
    confirm: boolean;
  },
) => post(id, "quality-review", data);

export const unlockPaper = (
  id: string,
  data: { name: string; reason: string; confirm: boolean },
) => post(id, "unlock", data);

export const reviewPaper = (
  id: string,
  data: {
    prepared_id: number;
    name: string;
    decision: "approved" | "returned";
    note: string;
    reviewed: string;
    confirm: boolean;
  },
) => post(id, "review", data);

export async function getAiPreview(id: string): Promise<AiPreview> {
  const body = await request(`${engagementPath(id)}/paper/ai-preview`);
  if (!isObject(body) || !isObject(body.data)) throw unreadable();
  return body as unknown as AiPreview;
}

export interface PaperPhaseSection {
  key: string;
  title: string;
  standard: string;
  status: "done" | "in_progress" | "not_started";
  recorded_by: string | null;
  recorded_at: string | null;
  lines: [string, string][];
}
