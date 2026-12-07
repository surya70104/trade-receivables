// One planning or completion section: the questions, the answers, its status and every saved
// version. The backend checks each answer; this screen only helps fill them in.
import { type ReactNode, useEffect, useMemo, useState } from "react";

import { type Engagement, getEngagement } from "../api";
import { useActor } from "../actor";
import { EngagementHeading } from "../components/EngagementHeading";
import { BUTTON, BUTTON_PLAIN, ErrorMessage, INPUT, Loading } from "../components/Messages";
import { formatDate, formatMoney } from "../format";
import { href } from "../router";
import {
  type Answer,
  type Answers,
  type AuditSection,
  type RiskAnswer,
  type SectionField,
  type SectionKey,
  type SectionList,
  STATUS_NAME,
  type ShownStatus,
  getSections,
  isAnswered,
  isNeeded,
  isShown,
  saveSection,
  statusOf,
} from "../sectionsApi";
import { useAction } from "../useAction";

const PHASE_NAME = { planning: "Planning", completion: "Completion" } as const;

const STATUS_LOOK: Record<ShownStatus, string> = {
  done: "bg-green-100 text-green-800 ring-green-600/20",
  in_progress: "bg-amber-100 text-amber-800 ring-amber-600/20",
  not_started: "bg-slate-100 text-slate-600 ring-slate-500/20",
};

const RISK_LOOK: Record<string, string> = {
  low: "border-green-600 bg-green-600 text-white",
  medium: "border-amber-500 bg-amber-500 text-white",
  high: "border-red-600 bg-red-600 text-white",
};

export function StatusPill({ status }: { status: ShownStatus }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${STATUS_LOOK[status]}`}
    >
      <span aria-hidden="true" className="size-1.5 rounded-full bg-current" />
      {STATUS_NAME[status]}
    </span>
  );
}

function when(stamp: string): string {
  const moment = new Date(stamp);
  return Number.isNaN(moment.getTime())
    ? stamp
    : moment.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

/** Benchmark × percentage, worked out in paise with whole numbers so nothing is rounded away. */
export function suggestedMateriality(amount: string, percent: string): string | null {
  const money = /^(\d{1,16})(?:\.(\d{1,2}))?$/.exec(amount.trim());
  const share = /^(\d{1,3})(?:\.(\d{1,2}))?$/.exec(percent.trim());
  if (!money || !share) return null;
  const paise = BigInt(money[1] ?? "0") * 100n + BigInt((money[2] ?? "").padEnd(2, "0"));
  const hundredths = BigInt(share[1] ?? "0") * 100n + BigInt((share[2] ?? "").padEnd(2, "0"));
  if (hundredths === 0n || hundredths > 10000n) return null;
  const result = (paise * hundredths) / 10000n;
  const whole = result / 100n;
  const rest = (result % 100n).toString().padStart(2, "0");
  return `${whole}.${rest}`;
}

function Label({
  field,
  needed,
  missing,
  htmlFor,
}: {
  field: SectionField;
  needed: boolean;
  missing: boolean;
  htmlFor?: string;
}) {
  const tag = missing ? (
    <span className="ml-2 text-xs font-semibold text-red-700">Answer needed</span>
  ) : needed ? null : (
    <span className="ml-2 text-xs font-normal text-slate-400">Optional</span>
  );
  return htmlFor ? (
    <label htmlFor={htmlFor} className="block text-sm font-medium text-slate-800">
      {field.label}
      {tag}
    </label>
  ) : (
    <span className="block text-sm font-medium text-slate-800">
      {field.label}
      {tag}
    </span>
  );
}

function Segments({
  name,
  options,
  value,
  onChange,
  disabled,
}: {
  name: string;
  options: [string, string][];
  value: string;
  onChange: (value: string) => void;
  disabled: boolean;
}) {
  return (
    <div role="radiogroup" aria-label={name} className="mt-1.5 inline-flex flex-wrap gap-2">
      {options.map(([key, label]) => {
        const chosen = value === key;
        return (
          <button
            key={key}
            type="button"
            role="radio"
            aria-checked={chosen}
            disabled={disabled}
            onClick={() => onChange(chosen ? "" : key)}
            className={`cursor-pointer rounded-lg border px-3.5 py-1.5 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${
              chosen
                ? "border-green-800 bg-green-800 text-white shadow-sm"
                : "border-slate-300 bg-white text-slate-700 hover:border-slate-400 hover:bg-slate-50"
            }`}
          >
            {label}
          </button>
        );
      })}
    </div>
  );
}

function FieldInput({
  field,
  value,
  onChange,
  disabled,
}: {
  field: SectionField;
  value: Answer | undefined;
  onChange: (value: Answer) => void;
  disabled: boolean;
}) {
  const id = `field-${field.key}`;
  const text = typeof value === "string" ? value : "";
  if (field.kind === "yes_no") {
    return (
      <Segments
        name={field.label}
        options={[
          ["yes", "Yes"],
          ["no", "No"],
        ]}
        value={text}
        onChange={onChange}
        disabled={disabled}
      />
    );
  }
  if (field.kind === "choice" && field.options.length <= 3) {
    return <Segments name={field.label} options={field.options} value={text} onChange={onChange} disabled={disabled} />;
  }
  if (field.kind === "choice") {
    return (
      <select id={id} className={`${INPUT} max-w-sm`} value={text} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose…</option>
        {field.options.map(([key, label]) => (
          <option key={key} value={key}>
            {label}
          </option>
        ))}
      </select>
    );
  }
  if (field.kind === "long") {
    return (
      <textarea
        id={id}
        className={INPUT}
        rows={3}
        maxLength={5000}
        value={text}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
      />
    );
  }
  if (field.kind === "amount" || field.kind === "percent") {
    const money = field.kind === "amount";
    return (
      <div className="relative mt-1 max-w-xs">
        {money && (
          <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 left-3 grid place-items-center text-sm text-slate-500">
            ₹
          </span>
        )}
        <input
          id={id}
          className={`${INPUT} mt-0 tabular-nums ${money ? "pl-7" : "pr-8"}`}
          inputMode="decimal"
          autoComplete="off"
          maxLength={20}
          value={text}
          disabled={disabled}
          onChange={(e) => onChange(e.target.value)}
        />
        {!money && (
          <span aria-hidden="true" className="pointer-events-none absolute inset-y-0 right-3 grid place-items-center text-sm text-slate-500">
            %
          </span>
        )}
      </div>
    );
  }
  return (
    <input
      id={id}
      type={field.kind === "date" ? "date" : "text"}
      inputMode={field.kind === "number" ? "numeric" : undefined}
      className={`${INPUT} ${field.kind === "text" ? "max-w-xl" : "max-w-xs"}`}
      autoComplete="off"
      maxLength={field.kind === "number" ? 7 : 200}
      value={text}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value)}
    />
  );
}

function Checklist({
  fields,
  answers,
  onChange,
  disabled,
  missing,
}: {
  fields: SectionField[];
  missing: Set<string>;
  answers: Answers;
  onChange: (key: string, value: Answer) => void;
  disabled: boolean;
}) {
  return (
    <fieldset className="rounded-lg border border-slate-200">
      <legend className="sr-only">Checklist</legend>
      <ul className="divide-y divide-slate-200">
        {fields.map((field) => (
          <li key={field.key}>
            <label className="flex cursor-pointer items-start gap-3 px-4 py-3 text-sm hover:bg-slate-50">
              <input
                type="checkbox"
                className="mt-0.5 size-4 accent-green-700"
                checked={answers[field.key] === true}
                disabled={disabled}
                onChange={(e) => onChange(field.key, e.target.checked)}
              />
              <span className="text-slate-800">{field.label}</span>
              {missing.has(field.key) && (
                <span className="ml-auto shrink-0 text-xs font-semibold text-red-700">Answer needed</span>
              )}
            </label>
          </li>
        ))}
      </ul>
    </fieldset>
  );
}

function RiskMatrix({
  fields,
  answers,
  onChange,
  disabled,
  missing,
}: {
  fields: SectionField[];
  missing: Set<string>;
  answers: Answers;
  onChange: (key: string, value: Answer | ((old: Answer | undefined) => Answer)) => void;
  disabled: boolean;
}) {
  return (
    <div className="overflow-hidden rounded-lg border border-slate-200">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-50 text-xs tracking-wide text-slate-500 uppercase">
          <tr>
            <th scope="col" className="w-1/4 px-4 py-2.5 font-medium">Assertion</th>
            <th scope="col" className="w-56 px-4 py-2.5 font-medium">Risk of material misstatement</th>
            <th scope="col" className="px-4 py-2.5 font-medium">Planned audit response</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200">
          {fields.map((field) => {
            const risk = (answers[field.key] as RiskAnswer | undefined) ?? { level: "", response: "" };
            // Merged with the newest answer, so a level and a response changed together both stay.
            const set = (change: Partial<RiskAnswer>) =>
              onChange(field.key, (old) => ({ level: "", response: "", ...(old as RiskAnswer | undefined), ...change }));
            return (
              <tr key={field.key} className="align-top">
                <th scope="row" className="px-4 py-3 font-medium text-slate-800">
                  {field.label}
                  <span className="mt-0.5 block text-xs font-normal text-slate-500">{field.help}</span>
                  {missing.has(field.key) && (
                    <span className="mt-1 block text-xs font-semibold text-red-700">Level and response needed</span>
                  )}
                </th>
                <td className="px-4 py-3">
                  <div role="radiogroup" aria-label={`${field.label} risk`} className="inline-flex overflow-hidden rounded-lg border border-slate-300">
                    {(["low", "medium", "high"] as const).map((level) => {
                      const chosen = risk.level === level;
                      return (
                        <button
                          key={level}
                          type="button"
                          role="radio"
                          aria-checked={chosen}
                          disabled={disabled}
                          onClick={() => set({ level: chosen ? "" : level })}
                          className={`cursor-pointer border-l border-slate-300 px-3 py-1.5 text-xs font-semibold capitalize first:border-l-0 disabled:cursor-not-allowed ${
                            chosen ? RISK_LOOK[level] : "bg-white text-slate-600 hover:bg-slate-50"
                          }`}
                        >
                          {level}
                        </button>
                      );
                    })}
                  </div>
                </td>
                <td className="px-4 py-3">
                  <textarea
                    aria-label={`${field.label} planned response`}
                    className={`${INPUT} mt-0`}
                    rows={2}
                    maxLength={5000}
                    value={risk.response}
                    disabled={disabled}
                    onChange={(e) => set({ response: e.target.value })}
                  />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** Fields in order, with neighbouring ticks shown as one checklist and risks as one matrix. */
function groups(fields: SectionField[]): SectionField[][] {
  const found: SectionField[][] = [];
  for (const field of fields) {
    const last = found[found.length - 1];
    const joins = (kind: string) => field.kind === kind && last?.[0]?.kind === kind;
    if (last && (joins("tick") || joins("risk"))) last.push(field);
    else found.push([field]);
  }
  return found;
}

function Form({
  engagement,
  section,
  onSaved,
}: {
  engagement: Engagement;
  section: AuditSection;
  onSaved: (list: SectionList) => void;
}) {
  const saved = useMemo(
    () => section.current?.answers ?? section.starting_answers ?? {},
    [section],
  );
  const [answers, setAnswers] = useState<Answers>(saved);
  const [message, setMessage] = useState<string | null>(null);
  // Set by a "mark done" attempt, so unanswered questions are pointed out.
  const [checked, setChecked] = useState(false);
  const action = useAction();
  const actor = useActor();
  const locked = engagement.locked === true;
  useEffect(() => setAnswers(saved), [saved]);

  const shown = section.fields.filter((f) => isShown(f, answers));
  const needed = shown.filter((f) => isNeeded(f, answers));
  const answered = needed.filter((f) => isAnswered(f, answers[f.key]));
  const changed = JSON.stringify(answers) !== JSON.stringify(saved);
  const missing = new Set(checked ? needed.filter((f) => !isAnswered(f, answers[f.key])).map((f) => f.key) : []);
  const set = (key: string, value: Answer | ((old: Answer | undefined) => Answer)) => {
    setMessage(null);
    setAnswers((old) => ({ ...old, [key]: typeof value === "function" ? value(old[key]) : value }));
  };

  const save = (status: "in_progress" | "done") =>
    void action.run(async () => {
      setChecked(status === "done");
      // Answers to questions that are now hidden are not sent.
      const sent: Answers = {};
      for (const field of shown) {
        const value = answers[field.key];
        if (value !== undefined) sent[field.key] = value;
      }
      onSaved(await saveSection(engagement.id, section.key, sent, status));
      setMessage(status === "done" ? "Saved and marked done." : "Saved as in progress.");
    });

  const suggestion =
    section.key === "materiality"
      ? suggestedMateriality(String(answers.benchmark_amount ?? ""), String(answers.percentage ?? ""))
      : null;
  const percent = needed.length ? Math.round((answered.length / needed.length) * 100) : 100;

  return (
    <form className="space-y-6" onSubmit={(e) => e.preventDefault()}>
      <div className="rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-6 py-4">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Questions</h2>
            <p className="text-sm text-slate-500">
              {answered.length} of {needed.length} required answers given
            </p>
          </div>
          <div className="h-2 w-48 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
            <div className="h-full rounded-full bg-green-600 transition-all" style={{ width: `${percent}%` }} />
          </div>
        </div>
        <div className="divide-y divide-slate-100">
          {groups(shown).map((group) => {
            const first = group[0];
            if (!first) return null;
            if (first.kind === "tick" || first.kind === "risk") {
              return (
                <div key={first.key} className="space-y-2 px-6 py-5">
                  <span className="block text-sm font-medium text-slate-800">
                    {first.kind === "tick" ? "Confirm each of the following" : "Risk assessment by assertion"}
                  </span>
                  {first.kind === "tick" ? (
                    <Checklist fields={group} answers={answers} onChange={set} disabled={locked} missing={missing} />
                  ) : (
                    <RiskMatrix fields={group} answers={answers} onChange={set} disabled={locked} missing={missing} />
                  )}
                </div>
              );
            }
            const needs = isNeeded(first, answers);
            const plainLabel = first.kind === "yes_no" || (first.kind === "choice" && first.options.length <= 3);
            return (
              <div key={first.key} className="grid gap-1 px-6 py-5 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] lg:gap-8">
                <div>
                  <Label
                    field={first}
                    needed={needs}
                    missing={missing.has(first.key)}
                    htmlFor={plainLabel ? undefined : `field-${first.key}`}
                  />
                  {first.help && <p className="mt-0.5 text-xs text-slate-500">{first.help}</p>}
                </div>
                <div>
                  <FieldInput field={first} value={answers[first.key]} onChange={(v) => set(first.key, v)} disabled={locked} />
                  {first.key === "percentage" && suggestion && (
                    <p className="mt-1.5 text-xs text-slate-500">
                      Benchmark × percentage = {formatMoney(suggestion)}. Shown for reference; type
                      the materiality you decide below.
                    </p>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
      <div className="sticky bottom-0 -mx-1 flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white/95 px-6 py-4 shadow-lg backdrop-blur">
        <button type="button" className={BUTTON_PLAIN} disabled={action.busy || locked} onClick={() => save("in_progress")}>
          Save as in progress
        </button>
        <button type="button" className={BUTTON} disabled={action.busy || locked} onClick={() => save("done")}>
          Save and mark done
        </button>
        {changed && !action.busy && <span className="text-sm text-amber-700">Unsaved changes</span>}
        {message && !changed && (
          <span role="status" className="text-sm font-medium text-green-700">
            ✓ {message}
          </span>
        )}
        <span className="ml-auto text-sm text-slate-500">
          {locked
            ? "The paper is approved and locked."
            : actor
              ? `Saving as ${actor}`
              : "Type your name at the top before saving."}
        </span>
        {action.error !== null && (
          <div className="basis-full">
            <ErrorMessage error={action.error} />
          </div>
        )}
      </div>
    </form>
  );
}

function SideCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <h2 className="text-xs font-semibold tracking-wide text-slate-500 uppercase">{title}</h2>
      <div className="mt-3">{children}</div>
    </section>
  );
}

export function SectionPage({ id, sectionKey }: { id: string; sectionKey: SectionKey }) {
  const [engagement, setEngagement] = useState<Engagement | null>(null);
  const [list, setList] = useState<SectionList | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let wanted = true;
    setError(null);
    Promise.all([getEngagement(id), getSections(id)]).then(
      ([found, sections]) => {
        if (!wanted) return;
        setEngagement(found);
        setList(sections);
      },
      (e: unknown) => wanted && setError(e),
    );
    return () => {
      wanted = false;
    };
  }, [id, attempt]);

  if (error !== null) {
    return (
      <div className="space-y-3">
        <ErrorMessage error={error} />
        <button type="button" className={BUTTON_PLAIN} onClick={() => setAttempt((n) => n + 1)}>
          Try again
        </button>
      </div>
    );
  }
  if (!engagement || !list) return <Loading what="the section" />;
  const section = list.sections.find((s) => s.key === sectionKey);
  if (!section) return <p>There is no such section.</p>;
  const inPhase = list.sections.filter((s) => s.phase === section.phase);
  const step = inPhase.indexOf(section) + 1;
  const status = statusOf(section);

  return (
    <div className="space-y-6">
      <EngagementHeading engagement={engagement} title={section.title} />
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
        <span className="font-medium text-slate-700">
          {PHASE_NAME[section.phase]} · Step {step} of {inPhase.length}
        </span>
        <span className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-xs text-slate-700">{section.standard}</span>
        <StatusPill status={status} />
      </div>
      <p className="max-w-4xl text-slate-600">{section.purpose}</p>
      <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <Form key={section.key} engagement={engagement} section={section} onSaved={setList} />
        <aside className="space-y-4 xl:sticky xl:top-4">
          <SideCard title="Sections">
            <nav aria-label="Planning and completion sections">
              {(["planning", "completion"] as const).map((phase) => (
                <div key={phase} className="mb-3 last:mb-0">
                  <p className="mb-1 text-xs font-medium text-slate-400">{PHASE_NAME[phase]}</p>
                  <ul className="space-y-0.5">
                    {list.sections
                      .filter((s) => s.phase === phase)
                      .map((s) => (
                        <li key={s.key}>
                          <a
                            href={href({ name: "section", id, key: s.key })}
                            aria-current={s.key === section.key ? "page" : undefined}
                            className={`flex items-center justify-between gap-2 rounded-md px-2 py-1.5 text-sm ${
                              s.key === section.key ? "bg-green-800 text-white shadow-sm" : "text-slate-700 hover:bg-slate-100"
                            }`}
                          >
                            <span className="truncate">{s.title}</span>
                            <span
                              aria-label={STATUS_NAME[statusOf(s)]}
                              className={`size-2 shrink-0 rounded-full ${
                                statusOf(s) === "done" ? "bg-green-500" : statusOf(s) === "in_progress" ? "bg-amber-400" : "bg-slate-300"
                              }`}
                            />
                          </a>
                        </li>
                      ))}
                  </ul>
                </div>
              ))}
            </nav>
          </SideCard>
          <SideCard title="Version history">
            {section.history.length === 0 ? (
              <p className="text-sm text-slate-500">Not saved yet.</p>
            ) : (
              <ol className="space-y-3">
                {section.history.slice(0, 8).map((version, index) => (
                  <li key={index} className="text-sm">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-slate-800">{version.recorded_by}</span>
                      <StatusPill status={version.status} />
                    </div>
                    <span className="text-xs text-slate-500">{when(version.recorded_at)}</span>
                  </li>
                ))}
                {section.history.length > 8 && (
                  <li className="text-xs text-slate-500">
                    {section.history.length - 8} earlier versions are kept.
                  </li>
                )}
              </ol>
            )}
            <p className="mt-3 text-xs text-slate-400">Every save is kept. Names are typed and not checked.</p>
          </SideCard>
          <p className="px-1 text-xs text-slate-400">
            {list.note} Year-end {formatDate(engagement.periods.find((p) => p.kind === "current")?.reporting_date ?? "")}.
          </p>
        </aside>
      </div>
    </div>
  );
}
