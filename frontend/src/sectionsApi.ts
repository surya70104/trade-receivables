// Planning and completion sections (DEC-45). The backend holds the questions, checks every
// answer and keeps every saved version.
import { engagementPath, json, request } from "./api";
import { requireActor } from "./actor";

export type SectionKey =
  | "acceptance"
  | "engagement_letter"
  | "understanding"
  | "materiality"
  | "risk_response"
  | "subsequent_receipts"
  | "representation";

export const SECTION_KEYS: SectionKey[] = [
  "acceptance",
  "engagement_letter",
  "understanding",
  "materiality",
  "risk_response",
  "subsequent_receipts",
  "representation",
];

export type FieldKind =
  | "text"
  | "long"
  | "yes_no"
  | "choice"
  | "date"
  | "amount"
  | "percent"
  | "number"
  | "tick"
  | "risk";

export interface RiskAnswer {
  level: string;
  response: string;
}

export type Answer = string | boolean | RiskAnswer;
export type Answers = Record<string, Answer>;
export type SectionStatus = "in_progress" | "done";

export interface SectionField {
  key: string;
  label: string;
  kind: FieldKind;
  required: boolean;
  help: string;
  options: [string, string][];
  required_if: [string, string] | null;
}

export interface SectionVersion {
  status: SectionStatus;
  recorded_by: string;
  recorded_at: string;
}

export interface AuditSection {
  key: SectionKey;
  phase: "planning" | "completion";
  title: string;
  standard: string;
  purpose: string;
  fields: SectionField[];
  current: (SectionVersion & { answers: Answers }) | null;
  history: SectionVersion[];
  starting_answers?: Answers | null;
}

export interface SectionList {
  note: string;
  sections: AuditSection[];
}

export async function getSections(id: string): Promise<SectionList> {
  return (await request(`${engagementPath(id)}/audit-sections`)) as SectionList;
}

export async function saveSection(
  id: string,
  key: SectionKey,
  answers: Answers,
  status: SectionStatus,
): Promise<SectionList> {
  const body = { answers, status, recorded_by: requireActor() };
  const list = (await request(
    `${engagementPath(id)}/audit-sections/${key}`,
    json("POST", body),
  )) as SectionList;
  // The step list beside every screen shows the new status at once.
  window.dispatchEvent(new Event(SECTIONS_SAVED));
  return list;
}

export const SECTIONS_SAVED = "audit-sections-saved";

/** Whether a field must be answered before the section can be marked done. */
export function isNeeded(field: SectionField, answers: Answers): boolean {
  if (field.required) return true;
  const rule = field.required_if;
  return rule !== null && answers[rule[0]] === rule[1];
}

/** Whether a field has an answer that counts. */
export function isAnswered(field: SectionField, value: Answer | undefined): boolean {
  if (value === undefined) return false;
  if (field.kind === "tick") return value === true;
  if (field.kind === "risk") {
    const risk = value as RiskAnswer;
    return risk.level !== "" && risk.response.trim() !== "";
  }
  return typeof value === "string" && value.trim() !== "";
}

/** A field asked only when another answer has a set value is shown only then. */
export function isShown(field: SectionField, answers: Answers): boolean {
  const rule = field.required_if;
  return rule === null || answers[rule[0]] === rule[1];
}

export const STATUS_NAME = {
  done: "Done",
  in_progress: "In progress",
  not_started: "Not started",
} as const;

export type ShownStatus = keyof typeof STATUS_NAME;

export function statusOf(section: AuditSection): ShownStatus {
  return section.current?.status ?? "not_started";
}
