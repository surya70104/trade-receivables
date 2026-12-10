// Screen 1: the engagements, and a form to create one.
import { type FormEvent, useCallback, useEffect, useState } from "react";

import {
  AUDIT_TYPE_NAME,
  type AuditType,
  type Engagement,
  createEngagementWithData,
  listEngagements,
} from "../api";
import { BUTTON, BUTTON_PLAIN, ErrorMessage, INPUT, Loading } from "../components/Messages";
import { type AuditSection, getSections } from "../sectionsApi";
import { formatDate } from "../format";
import { href } from "../router";
import { useAction } from "../useAction";

const EMPTY = {
  reference: "",
  client_name: "",
  client_address: "",
  audit_type: "",
  current: "",
  prior: "",
  current_balance: "",
  prior_balance: "",
};

// These styles belong to this screen only.
const FIELD = INPUT.replace("mt-1 ", "mt-1.5 ");
const GROUP = "rounded-md border border-slate-200 px-4 pt-2 pb-4";
const LEGEND = "px-1.5 text-sm font-semibold text-slate-900";
const FILTER =
  "rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-navy-700 focus:outline-none focus:ring-2 focus:ring-navy-700/20";

const pad = (n: number) => String(n).padStart(2, "0");
const toText = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
/** The same day a year earlier. 29 February becomes 28 February. */
export function oneYearBefore(text: string): string | undefined {
  const [year, month, day] = text.split("-").map(Number);
  if (!year || !month || !day) return undefined;
  const earlier = new Date(year - 1, month - 1, day);
  if (earlier.getMonth() !== month - 1) earlier.setDate(0);
  return toText(earlier);
}

function CreateForm({ onClose }: { onClose: () => void }) {
  const [values, setValues] = useState(EMPTY);
  const { run, busy, error } = useAction();

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    await run(async () => {
      const made = await createEngagementWithData({
        reference: values.reference,
        client_name: values.client_name,
        client_address: values.client_address,
        audit_type: values.audit_type as AuditType | "",
        current_reporting_date: values.current,
        prior_reporting_date: values.prior || null,
        current_book_balance: values.current_balance,
        prior_book_balance: values.prior_balance,
        // The bills file is uploaded inside the engagement.
        file: null,
      });
      setValues(EMPTY);
      window.location.hash = href({ name: "engagement", id: made.id });
    });
  };

  const field = (
    key: keyof typeof EMPTY,
    label: string,
    type: "text" | "date",
    required: boolean,
    hint?: string,
    max?: string,
    money?: boolean,
  ) => (
    <div>
      <label htmlFor={key} className="block text-sm font-medium text-slate-800">
        {label}
      </label>
      <div className="relative">
        {money && (
          <span aria-hidden="true" className="pointer-events-none absolute top-1/2 left-2.5 mt-0.5 -translate-y-1/2 text-sm text-slate-500">
            ₹
          </span>
        )}
        <input
          id={key}
          type={type}
          className={`${FIELD} ${money ? "pl-6" : ""}`}
          required={required}
          max={max}
          maxLength={type === "text" ? 200 : undefined}
          inputMode={money ? "decimal" : undefined}
          autoComplete="off"
          value={values[key]}
          onChange={(e) => setValues({ ...values, [key]: e.target.value })}
        />
      </div>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );

  return (
    <section className="overflow-hidden rounded-md border border-slate-300 bg-white shadow-xl" aria-labelledby="create-heading">
      <div className="flex items-center justify-between gap-3 bg-navy-900 px-5 py-3">
        <h2 id="create-heading" className="text-lg text-white">
          New Engagement
        </h2>
        <button
          type="button"
          aria-label="Close"
          className="grid size-8 place-items-center rounded-sm text-xl leading-none text-white hover:bg-white/15"
          onClick={onClose}
        >
          ×
        </button>
      </div>
      <p className="border-b border-slate-200 bg-slate-50 px-5 py-2.5 text-sm text-slate-600">
        Create a new audit engagement to record working papers for trade receivables.
      </p>
      <form onSubmit={(e) => void submit(e)}>
        <div className="space-y-5 px-5 py-5">
          <fieldset className={GROUP}>
            <legend className={LEGEND}>Client &amp; Reference Details</legend>
            <div className="grid gap-4 sm:grid-cols-2">
              {field("reference", "Engagement reference", "text", true)}
              {field("client_name", "Client name", "text", true)}
              <div className="sm:col-span-2">
                <label htmlFor="client_address" className="block text-sm font-medium text-slate-800">
                  Client address
                </label>
                <textarea
                  id="client_address"
                  className={FIELD}
                  rows={2}
                  required
                  maxLength={500}
                  value={values.client_address}
                  onChange={(e) => setValues({ ...values, client_address: e.target.value })}
                />
              </div>
            </div>
          </fieldset>
          <fieldset className={GROUP}>
            <legend className={LEGEND}>Audit Classification</legend>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="audit_type" className="block text-sm font-medium text-slate-800">
                  Type of audit
                </label>
                <select
                  id="audit_type"
                  className={FIELD}
                  required
                  value={values.audit_type}
                  onChange={(e) => setValues({ ...values, audit_type: e.target.value })}
                >
                  <option value="">Choose…</option>
                  {(Object.keys(AUDIT_TYPE_NAME) as AuditType[]).map((key) => (
                    <option key={key} value={key}>
                      {AUDIT_TYPE_NAME[key]}
                    </option>
                  ))}
                </select>
              </div>
              <div aria-hidden="true" className="hidden sm:block" />
              {field("current", "Current year-end", "date", true, undefined, toText(new Date()))}
              {field(
                "prior",
                "Previous year-end (optional)",
                "date",
                false,
                "At least one year before the current year-end.",
                oneYearBefore(values.current) ?? toText(new Date()),
              )}
            </div>
          </fieldset>
          <fieldset className={GROUP}>
            <legend className={LEGEND}>Financial Position (Balances)</legend>
            <div className="grid gap-4 sm:grid-cols-2">
              {field(
                "current_balance",
                "Current year book balance in ₹ (optional)",
                "text",
                false,
                "Numbers only, up to 2 decimals. Saved with the name typed at the top.",
                undefined,
                true,
              )}
              {field("prior_balance", "Previous year book balance in ₹ (optional)", "text", false, undefined, undefined, true)}
            </div>
          </fieldset>
          <ErrorMessage error={error} />
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-5 py-3">
          <p className="text-xs text-slate-600">Saved with the preparer name typed at the top.</p>
          <div className="flex gap-2">
            <button type="button" className={BUTTON_PLAIN} onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className={BUTTON} disabled={busy}>
              {busy ? "Creating…" : "Create Engagement"}
            </button>
          </div>
        </div>
      </form>
    </section>
  );
}

type Tab = "all" | "statutory" | "in_progress" | "not_started";

/** How far an engagement's planning and completion sections have got. */
function progressOf(sections: AuditSection[] | undefined): "not_started" | "in_progress" | "done" | null {
  if (!sections) return null;
  if (sections.every((s) => s.current === null)) return "not_started";
  if (sections.every((s) => s.current?.status === "done")) return "done";
  return "in_progress";
}

const COLUMNS = "md:grid-cols-[minmax(0,2fr)_minmax(0,1.3fr)_minmax(0,1.3fr)_10rem_11rem]";

export function EngagementsPage() {
  const [creating, setCreating] = useState(false);
  const [engagements, setEngagements] = useState<Engagement[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [progress, setProgress] = useState<Record<string, AuditSection[]>>({});
  const [tab, setTab] = useState<Tab>("all");
  const [search, setSearch] = useState("");
  const [type, setType] = useState("");
  const [year, setYear] = useState("");

  const load = useCallback(async () => {
    setError(null);
    try {
      const list = await listEngagements();
      setEngagements(list);
      // Section progress feeds the tabs; it is a help, so the list works without it.
      for (const e of list) {
        getSections(e.id).then(
          (found) => setProgress((p) => ({ ...p, [e.id]: found.sections })),
          () => undefined,
        );
      }
    } catch (e) {
      setError(e);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const yearEndOf = (e: Engagement) => e.periods.find((p) => p.kind === "current")?.reporting_date ?? "";
  const inTab = (e: Engagement, t: Tab) =>
    t === "all" ||
    (t === "statutory" && e.audit_type === "statutory") ||
    (t !== "statutory" && progressOf(progress[e.id]) === t);
  const typed = search.trim().toLowerCase();
  const shown = (engagements ?? []).filter(
    (e) =>
      inTab(e, tab) &&
      (!typed || e.client_name.toLowerCase().includes(typed) || e.reference.toLowerCase().includes(typed)) &&
      (!type || e.audit_type === type) &&
      (!year || yearEndOf(e).startsWith(year)),
  );
  const years = [...new Set((engagements ?? []).map((e) => yearEndOf(e).slice(0, 4)).filter(Boolean))].sort().reverse();
  const tabs: { key: Tab; label: string }[] = [
    { key: "all", label: "All Engagements" },
    { key: "statutory", label: "Statutory Audit" },
    { key: "in_progress", label: "In Progress" },
    { key: "not_started", label: "Not Started" },
  ];

  return (
    <div className="-mx-4 -my-6 sm:-mx-8">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-200 bg-white px-4 py-5 sm:px-8">
        <div>
          <h1 id="list-heading" className="text-2xl text-slate-900">
            Engagements
          </h1>
          <p className="mt-0.5 text-sm text-slate-600">
            Open a client engagement to work on trade receivables working papers.
            {engagements ? ` ${engagements.length} ${engagements.length === 1 ? "record" : "records"} found.` : ""}
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" className={BUTTON} onClick={() => setCreating(true)}>
            Create engagement
          </button>
          <button type="button" className={BUTTON_PLAIN} onClick={() => void load()}>
            Reload
          </button>
        </div>
      </header>
      <section aria-labelledby="list-heading" className="space-y-4 px-4 py-5 sm:px-8">
        <div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-200">
          <div role="tablist" aria-label="Show engagements" className="flex flex-wrap">
            {tabs.map((t) => {
              const count = (engagements ?? []).filter((e) => inTab(e, t.key)).length;
              return (
                <button
                  key={t.key}
                  type="button"
                  role="tab"
                  aria-selected={tab === t.key}
                  onClick={() => setTab(t.key)}
                  className={`-mb-px border-b-2 px-3 py-2 text-sm ${
                    tab === t.key ? "border-navy-900 font-semibold text-navy-900" : "border-transparent text-slate-600 hover:text-slate-900"
                  }`}
                >
                  {t.label} ({count})
                </button>
              );
            })}
          </div>
          <div className="flex flex-wrap items-center gap-2 pb-2">
            <label className="sr-only" htmlFor="engagement-search">
              Search by client name or reference
            </label>
            <input
              id="engagement-search"
              type="search"
              className={`${FILTER} w-72`}
              placeholder="Search by client name, reference…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <label className="sr-only" htmlFor="engagement-type">
              Filter by type of audit
            </label>
            <select id="engagement-type" className={FILTER} value={type} onChange={(e) => setType(e.target.value)}>
              <option value="">Type of audit: All</option>
              {(Object.keys(AUDIT_TYPE_NAME) as AuditType[]).map((key) => (
                <option key={key} value={key}>
                  {AUDIT_TYPE_NAME[key]}
                </option>
              ))}
            </select>
            <label className="sr-only" htmlFor="engagement-year">
              Filter by year-end
            </label>
            <select id="engagement-year" className={FILTER} value={year} onChange={(e) => setYear(e.target.value)}>
              <option value="">Year-end: All</option>
              {years.map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>
          </div>
        </div>
        {error !== null && (
          <>
            <ErrorMessage error={error} />
            <button type="button" className={BUTTON_PLAIN} onClick={() => void load()}>
              Try again
            </button>
          </>
        )}
        {error === null && engagements === null && <Loading what="engagements" />}
        {engagements?.length === 0 && (
          <p className="rounded-md border border-dashed border-slate-300 bg-white p-10 text-center text-slate-600">
            No engagements yet. Press Create engagement to add the first one.
          </p>
        )}
        {engagements && engagements.length > 0 && (
          <div className="rounded-md border border-slate-200 bg-white">
            <div
              aria-hidden="true"
              className={`hidden gap-4 border-b border-slate-200 bg-headrow px-4 py-2.5 text-xs font-semibold tracking-wide text-slate-800 uppercase md:grid ${COLUMNS}`}
            >
              <span>Client name</span>
              <span>Reference no.</span>
              <span>Type of audit</span>
              <span className="text-right">Financial year-end</span>
              <span className="text-right">Status / Action</span>
            </div>
            {shown.length === 0 ? (
              <p className="px-4 py-6 text-sm text-slate-600">No engagement matches these filters.</p>
            ) : (
              <ul className="divide-y divide-slate-200">
                {shown.map((e) => {
                  const current = e.periods.find((p) => p.kind === "current");
                  return (
                    <li key={e.id}>
                      <a
                        href={href({ name: "engagement", id: e.id })}
                        className={`group grid gap-x-4 gap-y-0.5 px-4 py-3 text-sm hover:bg-slate-50 md:items-center ${COLUMNS}`}
                      >
                        <span className="break-words text-slate-900">{e.client_name}</span>
                        <span className="break-words text-slate-700">{e.reference}</span>
                        <span className="text-slate-700">{e.audit_type ? AUDIT_TYPE_NAME[e.audit_type] : "Not given"}</span>
                        <span className="text-slate-700 tabular-nums md:text-right">
                          {current && (
                            <>
                              <span className="sr-only">Year ended </span>
                              {formatDate(current.reporting_date)}
                            </>
                          )}
                        </span>
                        <span className="font-semibold text-navy-900 group-hover:underline md:text-right">
                          Open Engagement →
                        </span>
                      </a>
                    </li>
                  );
                })}
              </ul>
            )}
            <p className="border-t border-slate-200 bg-slate-50 px-4 py-2.5 text-sm text-slate-600">
              Showing {shown.length} of {engagements.length} records
            </p>
          </div>
        )}
      </section>
      {creating && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="create-heading"
          className="fixed inset-0 z-20 flex items-start justify-center overflow-y-auto bg-slate-900/45 p-4"
        >
          <div className="my-8 w-full max-w-3xl">
            <CreateForm onClose={() => setCreating(false)} />
          </div>
        </div>
      )}
    </div>
  );
}
