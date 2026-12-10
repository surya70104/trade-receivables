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
const PANEL = "rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm";
const FIELD = INPUT.replace("mt-1 ", "mt-1.5 ");
const CREATE = `${BUTTON} w-full py-2.5`;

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
  ) => (
    <div>
      <label htmlFor={key} className="block text-sm font-semibold text-slate-700">
        {label}
      </label>
      <input
        id={key}
        type={type}
        className={FIELD}
        required={required}
        max={max}
        maxLength={type === "text" ? 200 : undefined}
        autoComplete="off"
        value={values[key]}
        onChange={(e) => setValues({ ...values, [key]: e.target.value })}
      />
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );

  return (
    <section className={`${PANEL} p-6 shadow-xl`} aria-labelledby="create-heading">
      <div className="flex items-start justify-between gap-3 border-b border-slate-200 pb-4">
        <div>
          <h2 id="create-heading" className="text-xl">
            New engagement
          </h2>
        </div>
        <button type="button" className={BUTTON_PLAIN} onClick={onClose}>
          Cancel
        </button>
      </div>
      <form onSubmit={(e) => void submit(e)} className="mt-4 grid gap-4 sm:grid-cols-2">
        {field("reference", "Engagement reference", "text", true)}
        {field("client_name", "Client name", "text", true)}
        <div className="sm:col-span-2">
          <label htmlFor="client_address" className="block text-sm font-semibold text-slate-700">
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
        <div>
          <label htmlFor="audit_type" className="block text-sm font-semibold text-slate-700">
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
        {field(
          "current_balance",
          "Current year book balance in ₹ (optional)",
          "text",
          false,
          "Numbers only, up to 2 decimals. Saved with the name typed at the top.",
        )}
        {field("prior_balance", "Previous year book balance in ₹ (optional)", "text", false)}
        <div className="space-y-3 sm:col-span-2">
          <button type="submit" className={CREATE} disabled={busy}>
            {busy ? "Creating…" : "Create"}
          </button>
          <ErrorMessage error={error} />
        </div>
      </form>
    </section>
  );
}

export function EngagementsPage() {
  const [creating, setCreating] = useState(false);
  const [engagements, setEngagements] = useState<Engagement[] | null>(null);
  const [error, setError] = useState<unknown>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setEngagements(await listEngagements());
    } catch (e) {
      setError(e);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <h1 id="list-heading" className="text-2xl text-slate-900">
            Engagements
          </h1>
          <p className="mt-0.5 text-sm text-slate-500">
            Open a client to work on its trade receivables.
            {engagements ? ` ${engagements.length} ${engagements.length === 1 ? "engagement" : "engagements"}.` : ""}
          </p>
        </div>
        <button type="button" className={BUTTON} onClick={() => setCreating(true)}>
          Create engagement
        </button>
      </header>
      <section aria-labelledby="list-heading" className="space-y-3">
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
          <div className="overflow-hidden rounded-md border border-slate-200 bg-white">
            <div
              aria-hidden="true"
              className="hidden grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1.2fr)_11rem] gap-4 border-b border-slate-200 bg-slate-50 px-4 py-2 text-xs font-semibold text-slate-600 md:grid"
            >
              <span>Client</span>
              <span>Reference</span>
              <span>Type of audit</span>
              <span>Year-end</span>
            </div>
            <ul className="divide-y divide-slate-200">
              {engagements.map((e) => {
                const current = e.periods.find((p) => p.kind === "current");
                return (
                  <li key={e.id}>
                    <a
                      href={href({ name: "engagement", id: e.id })}
                      className="group grid gap-x-4 gap-y-0.5 px-4 py-2.5 hover:bg-slate-50 md:grid-cols-[minmax(0,2fr)_minmax(0,1fr)_minmax(0,1.2fr)_11rem] md:items-center"
                    >
                      <strong className="font-medium break-words text-slate-900 group-hover:text-green-800 group-hover:underline">
                        {e.client_name}
                      </strong>
                      <span className="text-sm break-words text-slate-600">{e.reference}</span>
                      <span className="text-sm text-slate-600">
                        {e.audit_type ? AUDIT_TYPE_NAME[e.audit_type] : <span className="text-slate-400">Not given</span>}
                      </span>
                      <span className="text-sm text-slate-600 tabular-nums">
                        {current && `Year ended ${formatDate(current.reporting_date)}`}
                      </span>
                    </a>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </section>
      {creating && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="create-heading"
          className="fixed inset-0 z-20 flex items-start justify-center overflow-y-auto bg-slate-950/40 p-4"
        >
          <div className="my-8 w-full max-w-2xl">
            <CreateForm onClose={() => setCreating(false)} />
          </div>
        </div>
      )}
    </div>
  );
}
