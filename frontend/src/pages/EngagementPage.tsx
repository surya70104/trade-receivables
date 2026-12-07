// Screen 2: one engagement, laid out in its three phases: planning, execution and completion.
import { useCallback, useEffect, useState } from "react";

import { AUDIT_TYPE_NAME, type Engagement, getEngagement } from "../api";
import { BookBalanceCard } from "../components/BookBalanceCard";
import { ChangeHistoryCard } from "../components/ChangeHistoryCard";
import { BUTTON_PLAIN, ErrorMessage, Loading } from "../components/Messages";
import { UploadCard } from "../components/UploadCard";
import { BackLink } from "../components/EngagementHeading";
import { YEAR_NAME, formatDate } from "../format";
import { href } from "../router";
import { type AuditSection, SECTION_KEYS, type SectionKey, type ShownStatus, getSections, statusOf } from "../sectionsApi";
import { StatusPill } from "./SectionPage";

const ICON: Record<string, string> = {
  "View bills": "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z M14 3v5h5 M9 13h6 M9 17h6",
  "Customer summary": "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M22 21v-2a4 4 0 0 0-3-3.9 M16 3.1a4 4 0 0 1 0 7.8",
  "Operational ageing": "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M12 6v6l4 2",
  "Schedule III ageing": "M8 2v4 M16 2v4 M3 10h18 M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z",
  "Exceptions": "M12 9v4 M12 17h.01 M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z",
  "Total checks": "M9 12l2 2 4-4 M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20",
  "Confirmations": "M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z M22 6l-10 7L2 6",
  "Procedure cards": "M9 2h6a1 1 0 0 1 1 1v2a1 1 0 0 1-1 1H9a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1z M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2",
  "Loss allowance and related parties": "M19 5 5 19 M6.5 9a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z M17.5 20a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
  "Working paper": "M4 19.5A2.5 2.5 0 0 1 6.5 17H20 M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z",
  "Download shared bill data": "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4 M7 10l5 5 5-5 M12 15V3",
};
Object.assign(ICON, {
  "Engagement acceptance": "M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z M9 12l2 2 4-4",
  "Engagement letter": "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z M14 3v5h5 M8 17c1.5-2 3-2 4 0s2.5 2 4 0",
  "Understanding the entity": "M3 21h18 M5 21V7l7-4 7 4v14 M9 9h.01 M15 9h.01 M9 13h.01 M15 13h.01 M10 21v-4h4v4",
  "Materiality": "M12 3v18 M5 7h14 M5 7l-3 6a3 3 0 0 0 6 0z M19 7l-3 6a3 3 0 0 0 6 0z M8 21h8",
  "Risks and planned response": "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M12 18a6 6 0 1 0 0-12 6 6 0 0 0 0 12 M12 14a2 2 0 1 0 0-4 2 2 0 0 0 0 4",
  "Receipts after the year-end": "M2 6h20v12H2z M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6 M6 12h.01 M18 12h.01",
  "Management representation": "M12 20h9 M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z",
});

type Phase = "planning" | "execution" | "completion";

const TONE: Record<Phase, string> = {
  planning: "bg-amber-50 text-amber-700 ring-amber-600/20 group-hover:bg-amber-100",
  execution: "bg-green-50 text-green-700 ring-green-700/20 group-hover:bg-green-100",
  completion: "bg-slate-900 text-amber-200 ring-slate-950/30 group-hover:bg-green-900",
};

const ACCENT: Record<Phase, string> = {
  planning: "from-amber-400",
  execution: "from-green-600",
  completion: "from-slate-800",
};

interface Tile {
  title: string;
  about: string;
  href: string;
  download?: boolean;
  status?: ShownStatus;
}

const ABOUT: Record<SectionKey, string> = {
  acceptance: "Independence, integrity and the decision to accept.",
  engagement_letter: "The agreed terms, sent and signed.",
  understanding: "The business and its sales-to-cash process.",
  materiality: "Materiality, performance materiality and the reasons.",
  risk_response: "Risk for each assertion, and the planned work.",
  subsequent_receipts: "Money received from customers after the year-end.",
  representation: "Written representations from management.",
};

function sectionTiles(id: string, sections: AuditSection[] | null, phase: "planning" | "completion"): Tile[] {
  const keys = SECTION_KEYS.filter((k) => (phase === "planning" ? k !== "subsequent_receipts" && k !== "representation" : k === "subsequent_receipts" || k === "representation"));
  return keys.map((key) => {
    const found = sections?.find((s) => s.key === key);
    return {
      title: found?.title ?? TITLE[key],
      about: ABOUT[key],
      href: href({ name: "section", id, key }),
      status: found ? statusOf(found) : undefined,
    };
  });
}

const TITLE: Record<SectionKey, string> = {
  acceptance: "Engagement acceptance",
  engagement_letter: "Engagement letter",
  understanding: "Understanding the entity",
  materiality: "Materiality",
  risk_response: "Risks and planned response",
  subsequent_receipts: "Receipts after the year-end",
  representation: "Management representation",
};

const executionTiles = (id: string): Tile[] => [
  { title: "Total checks", about: "Whether bill totals agree to the book balance.", href: href({ name: "checks", id }) },
  { title: "View bills", about: "Every uploaded bill, by year and customer.", href: href({ name: "bills", id, year: "current", customer: null, page: 1 }) },
  { title: "Customer summary", about: "Each customer's total bills in one list.", href: href({ name: "customers", id, page: 1 }) },
  { title: "Operational ageing", about: "How old the bills are, from the bill date.", href: href({ name: "operational-ageing", id, year: "current", page: 1 }) },
  { title: "Schedule III ageing", about: "The balance sheet ageing tables, from the due date.", href: href({ name: "schedule-iii", id, year: "current" }) },
  { title: "Exceptions", about: "Bills with problems, and your response to each.", href: href({ name: "exceptions", id, year: null, code: null, page: 1 }) },
  { title: "Confirmations", about: "Balance confirmations sent to customers, and replies.", href: href({ name: "confirmations", id, show: "all", page: 1 }) },
  { title: "Loss allowance and related parties", about: "Type the loss allowance, related parties and director interest.", href: href({ name: "disclosures", id }) },
  { title: "Procedure cards", about: "Each audit test done, with its standard and evidence.", href: href({ name: "procedures", id }) },
];

const closingTiles = (id: string): Tile[] => [
  { title: "Working paper", about: "The full paper: conclusion, sign-off and the PDF.", href: href({ name: "paper", id }) },
  { title: "Download shared bill data", about: "A read-only copy of all bills, with a fingerprint.", href: `/api/engagements/${id}/shared-bill-data`, download: true },
];

/** Tiles in the order the work is done. `first` is the step number of the first tile. */
function TileGrid({ tiles, phase, first = 1 }: { tiles: Tile[]; phase: Phase; first?: number }) {
  const phaseNumber = { planning: 1, execution: 2, completion: 3 }[phase];
  // Planning has five sections: one row on a wide screen.
  const columns = phase === "planning" ? "xl:grid-cols-5" : "2xl:grid-cols-4";
  return (
    <div className={`grid gap-3 sm:grid-cols-2 lg:grid-cols-3 ${columns}`}>
      {tiles.map((tile, index) => (
        <a
          key={tile.title}
          aria-label={tile.title}
          className="group relative flex items-start gap-3.5 overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm hover:-translate-y-0.5 hover:border-slate-300 hover:shadow-lg"
          href={tile.href}
          download={tile.download}
        >
          <span
            aria-hidden="true"
            className={`absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r ${ACCENT[phase]} to-transparent opacity-0 transition-opacity group-hover:opacity-100`}
          />
          <span aria-hidden="true" className={`grid size-11 shrink-0 place-items-center rounded-xl ring-1 ring-inset transition-colors ${TONE[phase]}`}>
            <svg viewBox="0 0 24 24" className="size-6" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
              <path d={ICON[tile.title] ?? ""} />
            </svg>
          </span>
          <span className="min-w-0 flex-1">
            <span className="block text-[0.7rem] font-semibold tracking-wider text-slate-500 tabular-nums">
              Step {phaseNumber}.{first + index}
            </span>
            <strong className="block text-[0.95rem] leading-snug font-semibold text-slate-900 group-hover:text-green-900">{tile.title}</strong>
            {tile.status && (
              <span className="mt-1 block">
                <StatusPill status={tile.status} />
              </span>
            )}
            <span className="mt-0.5 block text-sm text-slate-600">{tile.about}</span>
          </span>
        </a>
      ))}
    </div>
  );
}

function PhaseHeading({
  id,
  number,
  title,
  about,
  done,
  total,
}: {
  id: string;
  number: number;
  title: string;
  about: string;
  done?: number;
  total?: number;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-300/70 pb-3">
      <div className="flex items-center gap-4">
        <span
          aria-hidden="true"
          className="font-display text-5xl leading-none font-semibold text-amber-500/80 tabular-nums"
        >
          {String(number).padStart(2, "0")}
        </span>
        <div>
          <h2 id={id} className="text-2xl tracking-tight text-slate-900">{title}</h2>
          <p className="max-w-2xl text-sm text-slate-600">{about}</p>
        </div>
      </div>
      {total !== undefined && done !== undefined && (
        <div className="flex items-center gap-3 text-sm text-slate-600">
          <span>
            {done} of {total} sections done
          </span>
          <span className="h-2 w-36 overflow-hidden rounded-full bg-slate-200 ring-1 ring-slate-300/50 ring-inset" aria-hidden="true">
            <span className="block h-full rounded-full bg-gradient-to-r from-green-700 to-green-500 transition-[width] duration-500" style={{ width: `${total ? (done / total) * 100 : 0}%` }} />
          </span>
        </div>
      )}
    </div>
  );
}

export function EngagementPage({ id }: { id: string }) {
  const [engagement, setEngagement] = useState<Engagement | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [sections, setSections] = useState<AuditSection[] | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setEngagement(await getEngagement(id));
    } catch (e) {
      setError(e);
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    let wanted = true;
    // The statuses are a help; the screen works without them.
    getSections(id).then(
      (list) => wanted && setSections(list.sections),
      () => undefined,
    );
    return () => {
      wanted = false;
    };
  }, [id]);

  return (
    <div className="space-y-8">
      <BackLink to="#/">All engagements</BackLink>
      {error !== null && (
        <div className="space-y-3">
          <ErrorMessage error={error} />
          <button type="button" className={BUTTON_PLAIN} onClick={() => void load()}>
            Try again
          </button>
        </div>
      )}
      {error === null && engagement === null && <Loading what="the engagement" />}
      {engagement && (
        <>
          <header className="ledger-band animate-rise flex flex-wrap items-center gap-5 rounded-3xl p-6 shadow-lg sm:p-8">
            <span
              aria-hidden="true"
              className="seal grid size-16 shrink-0 place-items-center rounded-2xl text-3xl font-bold uppercase sm:size-20 sm:text-4xl"
            >
              {engagement.client_name.charAt(0)}
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-[0.7rem] font-semibold tracking-[0.2em] text-amber-300/90 uppercase">Engagement file</p>
              <h1 className="text-3xl tracking-tight break-words text-white sm:text-4xl">{engagement.client_name}</h1>
              <p className="mt-1 text-slate-300">
                Engagement {engagement.reference}
                {engagement.audit_type && ` · ${AUDIT_TYPE_NAME[engagement.audit_type]}`}
              </p>
              {engagement.client_address && (
                <p className="mt-0.5 text-sm text-slate-400">{engagement.client_address}</p>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              {engagement.periods.map((period) => (
                <span key={period.kind} className="rounded-full border border-white/15 bg-white/10 px-3 py-1 text-sm text-slate-100 backdrop-blur">
                  {YEAR_NAME[period.kind]}: ended {formatDate(period.reporting_date)}
                </span>
              ))}
            </div>
          </header>
          {engagement.locked && (
            <p role="status" className="rounded-xl border border-amber-300 border-l-4 border-l-amber-500 bg-amber-50 px-4 py-3 text-sm text-amber-900">
              <strong>Approved and locked.</strong> Nothing here can be changed until the paper is
              unlocked on the working paper screen.
            </p>
          )}
          <section aria-labelledby="phase-planning" className="space-y-4">
            <PhaseHeading
              id="phase-planning"
              number={1}
              title="Planning"
              about="Accept the engagement, agree the terms, understand the client, set materiality and plan the work."
              done={sections?.filter((s) => s.phase === "planning" && s.current?.status === "done").length}
              total={sections ? sections.filter((s) => s.phase === "planning").length : undefined}
            />
            <TileGrid tiles={sectionTiles(engagement.id, sections, "planning")} phase="planning" />
          </section>
          <section aria-labelledby="phase-execution" className="space-y-4">
            <PhaseHeading
              id="phase-execution"
              number={2}
              title="Execution"
              about="Enter the book balances and upload the bills, then test them: totals, ageing, exceptions, confirmations, disclosures and procedures."
            />
            <h3 className="flex items-center gap-3 pt-2 text-xs font-bold tracking-[0.18em] text-slate-500 uppercase">
              Step 2.1 · Client data: book balances and bills
              <span aria-hidden="true" className="h-px flex-1 bg-slate-300/70" />
            </h3>
            <div className="grid gap-4 sm:grid-cols-2">
              {engagement.periods.map((period) => (
                <BookBalanceCard
                  key={period.kind}
                  engagementId={engagement.id}
                  period={period}
                  onSaved={setEngagement}
                />
              ))}
            </div>
            <UploadCard engagementId={engagement.id} uploadedFileName={engagement.uploaded_file_name ?? null} />
            <h3 className="flex items-center gap-3 pt-2 text-xs font-bold tracking-[0.18em] text-slate-500 uppercase">
              Testing
              <span aria-hidden="true" className="h-px flex-1 bg-slate-300/70" />
            </h3>
            <nav aria-label="Saved data">
              <TileGrid tiles={executionTiles(engagement.id)} phase="execution" first={2} />
            </nav>
          </section>
          <section aria-labelledby="phase-completion" className="space-y-4">
            <PhaseHeading
              id="phase-completion"
              number={3}
              title="Completion and conclusion"
              about="Final evidence, written representations, the working paper and sign-off."
              done={sections?.filter((s) => s.phase === "completion" && s.current?.status === "done").length}
              total={sections ? sections.filter((s) => s.phase === "completion").length : undefined}
            />
            <TileGrid tiles={[...sectionTiles(engagement.id, sections, "completion"), ...closingTiles(engagement.id)]} phase="completion" />
          </section>
          <ChangeHistoryCard
            engagementId={engagement.id}
            version={engagement.periods.map((p) => p.book_balance ?? "").join("|")}
          />
        </>
      )}
    </div>
  );
}
