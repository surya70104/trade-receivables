// Screen 2: one engagement. An index of its steps in the order of the work, with the
// client data (book balances and the bills file) at step 2.1.
import { useCallback, useEffect, useState } from "react";

import { AUDIT_TYPE_NAME, type Engagement, getEngagement } from "../api";
import { BookBalanceCard } from "../components/BookBalanceCard";
import { ChangeHistoryCard } from "../components/ChangeHistoryCard";
import { BUTTON_PLAIN, ErrorMessage, Loading } from "../components/Messages";
import { UploadCard } from "../components/UploadCard";
import { PHASES, type Phase, type Step, StatusMark, steps } from "../components/WorkflowNav";
import { YEAR_NAME, formatDate } from "../format";
import { type AuditSection, STATUS_NAME, type ShownStatus, getSections, statusOf } from "../sectionsApi";

function StepRow({ step, status }: { step: Step; status?: ShownStatus }) {
  return (
    <li>
      <a
        aria-label={step.title}
        href={step.href}
        download={step.download}
        className="group grid grid-cols-[3rem_minmax(0,1fr)_auto] items-center gap-x-3 px-4 py-2.5 hover:bg-slate-50"
      >
        <span className="text-sm text-slate-400 tabular-nums">{step.number}</span>
        <span className="min-w-0">
          <span className="block font-medium text-slate-900 group-hover:text-green-800 group-hover:underline">
            {step.title}
          </span>
          <span className="block text-sm text-slate-500">{step.about}</span>
        </span>
        <span className="flex items-center gap-2 text-sm text-slate-600">
          {status && (
            <>
              <StatusMark status={status} />
              <span aria-hidden="true" className="hidden w-20 sm:inline">
                {STATUS_NAME[status]}
              </span>
            </>
          )}
          {step.download && <span className="text-xs text-slate-500">Download</span>}
        </span>
      </a>
    </li>
  );
}

function PhaseHeading({
  id,
  phase,
  done,
  total,
}: {
  id: string;
  phase: (typeof PHASES)[number];
  done?: number;
  total?: number;
}) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
      <div>
        <h2 id={id} className="text-lg text-slate-900">
          {phase.number}. {phase.title}
        </h2>
        <p className="text-sm text-slate-500">{phase.about}</p>
      </div>
      {total !== undefined && done !== undefined && (
        <p className="text-sm text-slate-600">
          {done} of {total} sections done
        </p>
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

  const all = steps(id);
  const statusOfKey = (step: Step) => {
    const found = step.section && sections?.find((s) => s.key === step.section);
    return found ? statusOf(found) : undefined;
  };
  const doneIn = (phase: Phase) =>
    sections ? sections.filter((s) => s.phase === phase && s.current?.status === "done").length : undefined;
  const totalIn = (phase: Phase) => (sections ? sections.filter((s) => s.phase === phase).length : undefined);
  const [planning, execution, completion] = PHASES;

  return (
    <div className="max-w-5xl space-y-8">
      {error !== null && (
        <div className="space-y-3">
          <ErrorMessage error={error} />
          <button type="button" className={BUTTON_PLAIN} onClick={() => void load()}>
            Try again
          </button>
        </div>
      )}
      {error === null && engagement === null && <Loading what="the engagement" />}
      {engagement && planning && execution && completion && (
        <>
          <header className="border-b border-slate-200 pb-4">
            <p className="text-xs text-slate-500">Engagement overview</p>
            <h1 className="mt-1 text-2xl break-words text-slate-900">{engagement.client_name}</h1>
            <dl className="mt-3 grid gap-x-8 gap-y-1 text-sm sm:grid-cols-[auto_1fr]">
              <dt className="text-slate-500">Reference</dt>
              <dd className="text-slate-900">
                {engagement.reference}
                {engagement.audit_type && ` · ${AUDIT_TYPE_NAME[engagement.audit_type]}`}
              </dd>
              {engagement.client_address && (
                <>
                  <dt className="text-slate-500">Address</dt>
                  <dd className="text-slate-900">{engagement.client_address}</dd>
                </>
              )}
              <dt className="text-slate-500">Years</dt>
              <dd className="text-slate-900">
                {engagement.periods
                  .map((period) => `${YEAR_NAME[period.kind]}: ended ${formatDate(period.reporting_date)}`)
                  .join("; ")}
              </dd>
            </dl>
          </header>
          {engagement.locked && (
            <p role="status" className="rounded-md border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
              <strong>Approved and locked.</strong> Nothing here can be changed until the paper is
              unlocked on the working paper screen.
            </p>
          )}
          <section aria-labelledby="phase-planning" className="space-y-3">
            <PhaseHeading id="phase-planning" phase={planning} done={doneIn("planning")} total={totalIn("planning")} />
            <ul className="divide-y divide-slate-200 rounded-md border border-slate-200 bg-white">
              {all.planning.map((step) => (
                <StepRow key={step.number} step={step} status={statusOfKey(step)} />
              ))}
            </ul>
          </section>
          <section aria-labelledby="phase-execution" className="space-y-3">
            <PhaseHeading id="phase-execution" phase={execution} />
            <div className="rounded-md border border-slate-200 bg-white">
              <div className="space-y-4 border-b border-slate-200 px-4 py-4">
                <div className="grid grid-cols-[3rem_minmax(0,1fr)] gap-x-3">
                  <span className="text-sm text-slate-400 tabular-nums">2.1</span>
                  <div>
                    <h3 className="font-medium text-slate-900">Client data</h3>
                    <p className="text-sm text-slate-500">
                      Type the book balance for each year, then upload the bills file.
                    </p>
                  </div>
                </div>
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
              </div>
              <nav aria-label="Saved data">
                <ul className="divide-y divide-slate-200">
                  {all.execution
                    .filter((step) => step.number !== "2.1")
                    .map((step) => (
                      <StepRow key={step.number} step={step} />
                    ))}
                </ul>
              </nav>
            </div>
          </section>
          <section aria-labelledby="phase-completion" className="space-y-3">
            <PhaseHeading id="phase-completion" phase={completion} done={doneIn("completion")} total={totalIn("completion")} />
            <ul className="divide-y divide-slate-200 rounded-md border border-slate-200 bg-white">
              {all.completion.map((step) => (
                <StepRow key={step.number} step={step} status={statusOfKey(step)} />
              ))}
            </ul>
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
