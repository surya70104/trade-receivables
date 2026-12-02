// Screen 1: the engagements, and a form to create one.
import { type FormEvent, useCallback, useEffect, useState } from "react";

import {
  type Engagement,
  TEMPLATE_URL,
  createEngagementWithData,
  listEngagements,
} from "../api";
import { BUTTON_PLAIN, ErrorMessage, Loading } from "../components/Messages";
import { formatDate } from "../format";
import { href } from "../router";
import { useAction } from "../useAction";

const EMPTY = {
  reference: "",
  client_name: "",
  current: "",
  prior: "",
  current_balance: "",
  prior_balance: "",
};

// These styles belong to this screen only.
const PANEL = "rounded-xl border border-slate-200 bg-white p-5 shadow-sm";
const FIELD =
  "mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-xs focus:border-green-500 focus:outline-2 focus:outline-green-200";
const CREATE =
  "w-full cursor-pointer rounded-lg bg-green-300 px-4 py-2.5 text-sm font-semibold text-green-950 shadow-sm transition-colors hover:bg-green-400 disabled:cursor-not-allowed disabled:opacity-50";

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
  const [file, setFile] = useState<File | null>(null);
  const { run, busy, error } = useAction();

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    await run(async () => {
      const made = await createEngagementWithData({
        reference: values.reference,
        client_name: values.client_name,
        current_reporting_date: values.current,
        prior_reporting_date: values.prior || null,
        current_book_balance: values.current_balance,
        prior_book_balance: values.prior_balance,
        file,
      });
      setValues(EMPTY);
      setFile(null);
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
      <label htmlFor={key} className="block text-sm font-medium text-slate-700">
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
    <section className={PANEL} aria-labelledby="create-heading">
      <div className="flex items-start justify-between gap-3">
        <h2 id="create-heading" className="text-lg font-semibold">
          New engagement
        </h2>
        <button type="button" className={BUTTON_PLAIN} onClick={onClose}>
          Cancel
        </button>
      </div>
      <form onSubmit={(e) => void submit(e)} className="mt-4 grid gap-4 sm:grid-cols-2">
        {field("reference", "Engagement reference", "text", true)}
        {field("client_name", "Client name", "text", true)}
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
        <div className="sm:col-span-2">
          <label htmlFor="bills-file" className="block text-sm font-medium text-slate-700">
            Filled template, .xlsx (optional)
          </label>
          <div className="mt-1.5 rounded-lg border-2 border-dashed border-slate-300 bg-slate-50 p-4">
            <div className="flex flex-wrap items-center gap-3">
              <input
                id="bills-file"
                type="file"
                accept=".xlsx"
                className="min-w-0 flex-1 cursor-pointer text-sm text-slate-600 file:mr-3 file:cursor-pointer file:rounded-lg file:border-0 file:bg-green-100 file:px-4 file:py-2 file:text-sm file:font-semibold file:text-green-900 hover:file:bg-green-200"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
              <a
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-100"
                href={TEMPLATE_URL}
                download
              >
                Download template
              </a>
            </div>
            <p className="mt-3 text-xs text-slate-500">
              Only an Excel file (.xlsx) made from the template. If any row has an error, nothing
              is created. Fix the file and try again.
            </p>
          </div>
        </div>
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
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 id="list-heading" className="text-3xl font-semibold tracking-tight">
            Engagements
          </h1>
          <p className="mt-1 text-slate-600">Open a client to work on its trade receivables.</p>
        </div>
        <button
          type="button"
          className="cursor-pointer rounded-lg bg-green-300 px-4 py-2.5 text-sm font-semibold text-green-950 shadow-sm transition-colors hover:bg-green-400"
          onClick={() => setCreating(true)}
        >
          Create engagement
        </button>
      </header>
      <div>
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
            <p className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-slate-600">
              No engagements yet. Press Create engagement to add the first one.
            </p>
          )}
          {engagements && engagements.length > 0 && (
            <ul className="space-y-3">
              {engagements.map((e) => {
                const current = e.periods.find((p) => p.kind === "current");
                return (
                  <li key={e.id}>
                    <a
                      href={href({ name: "engagement", id: e.id })}
                      className={`${PANEL} group flex flex-wrap items-center gap-4 transition hover:border-green-400 hover:shadow-md`}
                    >
                      <span
                        aria-hidden="true"
                        className="grid size-11 shrink-0 place-items-center rounded-lg bg-green-100 text-lg font-semibold text-green-800 uppercase"
                      >
                        {e.client_name.charAt(0)}
                      </span>
                      <span className="min-w-40 flex-1 break-words">
                        <strong className="block text-base">{e.client_name}</strong>
                        <span className="block text-sm text-slate-500">{e.reference}</span>
                      </span>
                      {current && (
                        <span className="rounded-full bg-slate-100 px-3 py-1 text-sm text-slate-700">
                          Year ended {formatDate(current.reporting_date)}
                        </span>
                      )}
                      <span
                        aria-hidden="true"
                        className="text-xl text-slate-300 group-hover:text-green-600"
                      >
                        →
                      </span>
                    </a>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>
      {creating && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="create-heading"
          className="fixed inset-0 z-20 flex items-start justify-center overflow-y-auto bg-slate-900/40 p-4"
        >
          <div className="my-8 w-full max-w-2xl">
            <CreateForm onClose={() => setCreating(false)} />
          </div>
        </div>
      )}
    </div>
  );
}
