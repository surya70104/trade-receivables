// The steps of an engagement in the order the work is done, and the step list shown
// beside every screen inside an engagement.
import { useEffect, useState } from "react";

import { type Engagement, getEngagement } from "../api";
import { formatDate } from "../format";
import { type Route, href } from "../router";
import {
  type AuditSection,
  SECTIONS_SAVED,
  STATUS_NAME,
  type SectionKey,
  type ShownStatus,
  getSections,
  statusOf,
} from "../sectionsApi";

export type Phase = "planning" | "execution" | "completion";

export interface Step {
  number: string;
  title: string;
  about: string;
  href: string;
  /** The screen this step opens, to mark it as the current one. */
  route?: Route["name"];
  section?: SectionKey;
  download?: boolean;
  /** Shown on the overview only, not in the step list. */
  overviewOnly?: boolean;
}

export const PHASES: { key: Phase; number: number; title: string; about: string }[] = [
  {
    key: "planning",
    number: 1,
    title: "Planning",
    about: "Accept the engagement, agree the terms, understand the client, set materiality and plan the work.",
  },
  {
    key: "execution",
    number: 2,
    title: "Execution",
    about: "Enter the book balances and upload the bills, then test them.",
  },
  {
    key: "completion",
    number: 3,
    title: "Completion",
    about: "Final evidence, written representations, the working paper and sign-off.",
  },
];

export function steps(id: string): Record<Phase, Step[]> {
  const section = (number: string, key: SectionKey, title: string, about: string): Step => ({
    number,
    title,
    about,
    href: href({ name: "section", id, key }),
    route: "section",
    section: key,
  });
  return {
    planning: [
      section("1.1", "acceptance", "Engagement acceptance", "Independence, integrity and the decision to accept."),
      section("1.2", "engagement_letter", "Engagement letter", "The agreed terms, sent and signed."),
      section("1.3", "understanding", "Understanding the entity", "The business and its sales-to-cash process."),
      section("1.4", "materiality", "Materiality", "Materiality, performance materiality and the reasons."),
      section("1.5", "risk_response", "Risks and planned response", "Risk for each assertion, and the planned work."),
    ],
    execution: [
      { number: "2.1", title: "Client data", about: "Book balances and the bills file.", href: href({ name: "engagement", id }) },
      { number: "2.2", title: "Total checks", about: "Whether bill totals agree to the book balance.", href: href({ name: "checks", id }), route: "checks" },
      { number: "2.3", title: "View bills", about: "Every uploaded bill, by year and customer.", href: href({ name: "bills", id, year: "current", customer: null, page: 1 }), route: "bills" },
      { number: "2.4", title: "Customer summary", about: "Each customer's total bills in one list.", href: href({ name: "customers", id, page: 1 }), route: "customers" },
      { number: "2.5", title: "Operational ageing", about: "How old the bills are, from the bill date.", href: href({ name: "operational-ageing", id, year: "current", page: 1 }), route: "operational-ageing" },
      { number: "2.6", title: "Schedule III ageing", about: "The balance sheet ageing tables, from the due date.", href: href({ name: "schedule-iii", id, year: "current" }), route: "schedule-iii" },
      { number: "2.7", title: "Exceptions", about: "Bills with problems, and your response to each.", href: href({ name: "exceptions", id, year: null, code: null, page: 1 }), route: "exceptions" },
      { number: "2.8", title: "Confirmations", about: "Balance confirmations sent to customers, and replies.", href: href({ name: "confirmations", id, show: "all", page: 1 }), route: "confirmations" },
      { number: "2.9", title: "Loss allowance and related parties", about: "The loss allowance, related parties and director interest.", href: href({ name: "disclosures", id }), route: "disclosures" },
      { number: "2.10", title: "Procedure cards", about: "Each audit test done, with its standard and evidence.", href: href({ name: "procedures", id }), route: "procedures" },
    ],
    completion: [
      section("3.1", "subsequent_receipts", "Receipts after the year-end", "Money received from customers after the year-end."),
      section("3.2", "representation", "Management representation", "Written representations from management."),
      { number: "3.3", title: "Working paper", about: "Conclusion, sign-off and the PDF.", href: href({ name: "paper", id }), route: "paper" },
      {
        number: "3.4",
        title: "Download shared bill data",
        about: "A read-only copy of all bills, with a fingerprint.",
        href: `/api/engagements/${id}/shared-bill-data`,
        download: true,
        overviewOnly: true,
      },
    ],
  };
}

/** A small mark for a section's status; the word is read out by screen readers. */
export function StatusMark({ status }: { status: ShownStatus }) {
  return (
    <span className="inline-flex size-4 shrink-0 items-center justify-center" title={STATUS_NAME[status]}>
      {status === "done" && (
        <svg aria-hidden="true" viewBox="0 0 16 16" className="size-4 text-green-600">
          <circle cx="8" cy="8" r="7" fill="currentColor" />
          <path d="M4.8 8.2 7 10.3l4.2-4.6" fill="none" stroke="white" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )}
      {status === "in_progress" && (
        <svg aria-hidden="true" viewBox="0 0 16 16" className="size-4 text-amber-500">
          <circle cx="8" cy="8" r="6.25" fill="none" stroke="currentColor" strokeWidth="1.5" />
          <path d="M8 1.75a6.25 6.25 0 0 1 0 12.5z" fill="currentColor" />
        </svg>
      )}
      {status === "not_started" && (
        <svg aria-hidden="true" viewBox="0 0 16 16" className="size-4 text-slate-300">
          <circle cx="8" cy="8" r="6.25" fill="none" stroke="currentColor" strokeWidth="1.5" />
        </svg>
      )}
      <span className="sr-only">{STATUS_NAME[status]}</span>
    </span>
  );
}

function current(step: Step, route: Route): boolean {
  if (!step.route || step.route !== route.name) return false;
  return route.name !== "section" || route.key === step.section;
}

/** The step list. It loads the engagement and the section statuses itself; it is a help,
 * so the screen works without it. */
export function WorkflowNav({ route, id }: { route: Route; id: string }) {
  const [engagement, setEngagement] = useState<Engagement | null>(null);
  const [sections, setSections] = useState<AuditSection[] | null>(null);
  const [saved, setSaved] = useState(0);
  // On a small screen the list folds away above the screen; on a wide one it is always shown.
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const again = () => setSaved((n) => n + 1);
    window.addEventListener(SECTIONS_SAVED, again);
    return () => window.removeEventListener(SECTIONS_SAVED, again);
  }, []);

  useEffect(() => {
    let wanted = true;
    getEngagement(id).then(
      (found) => wanted && setEngagement(found),
      () => undefined,
    );
    return () => {
      wanted = false;
    };
  }, [id]);

  const place = route.name === "section" ? `${route.name} ${route.key}` : route.name;
  useEffect(() => {
    let wanted = true;
    getSections(id).then(
      (list) => wanted && setSections(list.sections),
      () => undefined,
    );
    return () => {
      wanted = false;
    };
  }, [id, place, saved]);

  const all = steps(id);
  const yearEnd = engagement?.periods.find((p) => p.kind === "current")?.reporting_date;
  const statusFor = (key: SectionKey) => {
    const found = sections?.find((s) => s.key === key);
    return found ? statusOf(found) : null;
  };

  return (
    <nav aria-label="Engagement steps" className="text-sm">
      <a href="#/" className="inline-block px-4 pt-4 text-xs text-slate-500 hover:text-slate-900 hover:underline">
        ← All engagements
      </a>
      <div className="border-b border-slate-200 px-4 pt-2 pb-3">
        <p className="font-semibold break-words text-slate-900">{engagement?.client_name ?? "…"}</p>
        {engagement && (
          <p className="mt-0.5 text-xs text-slate-500">
            {engagement.reference}
            {yearEnd && ` · Year-end ${formatDate(yearEnd)}`}
          </p>
        )}
        <button
          type="button"
          aria-expanded={open}
          className="mt-2 text-sm font-medium text-green-800 underline lg:hidden"
          onClick={() => setOpen((v) => !v)}
        >
          {open ? "Hide the steps" : "Show the steps"}
        </button>
      </div>
      <div className={`${open ? "" : "hidden"} lg:block`}>
      <ul className="px-2 py-2">
        <li>
          <a
            href={href({ name: "engagement", id })}
            aria-current={route.name === "engagement" ? "page" : undefined}
            className={rowLook(route.name === "engagement")}
          >
            <span className="w-7 shrink-0" aria-hidden="true" />
            <span className="flex-1">Overview</span>
          </a>
        </li>
      </ul>
      {PHASES.map((phase) => (
        <div key={phase.key} className="border-t border-slate-200 px-2 py-2">
          <p className="px-2 pt-1 pb-1.5 text-xs font-semibold text-slate-500">
            {phase.number}. {phase.title}
          </p>
          <ul>
            {all[phase.key]
              .filter((step) => !step.overviewOnly)
              .map((step) => {
                const here = current(step, route);
                const status = step.section ? statusFor(step.section) : null;
                return (
                  <li key={step.number}>
                    <a href={step.href} aria-current={here ? "page" : undefined} className={rowLook(here)}>
                      <span className={`w-7 shrink-0 text-xs tabular-nums ${here ? "text-green-800" : "text-slate-400"}`}>
                        {step.number}
                      </span>
                      <span className="min-w-0 flex-1 leading-snug">{step.title}</span>
                      {status && <StatusMark status={status} />}
                    </a>
                  </li>
                );
              })}
          </ul>
        </div>
      ))}
      </div>
    </nav>
  );
}

function rowLook(here: boolean): string {
  return `flex items-center gap-1 rounded px-2 py-1.5 ${
    here
      ? "bg-green-50 font-semibold text-green-900 shadow-[inset_2px_0_0_var(--color-green-700)]"
      : "text-slate-700 hover:bg-slate-100 hover:text-slate-900"
  }`;
}
