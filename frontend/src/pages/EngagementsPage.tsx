// Screen 1: the engagements, and a form to create one.
import { type FormEvent, useCallback, useEffect, useState } from "react";

import { type Engagement, createEngagement, listEngagements } from "../api";
import { BUTTON_PLAIN, ErrorMessage, Loading } from "../components/Messages";
import { formatDate } from "../format";
import { href } from "../router";
import { useAction } from "../useAction";

const EMPTY = { reference: "", client_name: "", current: "", prior: "" };

// These styles belong to this screen only.
const PANEL = "rounded-xl border border-slate-200 bg-white p-5 shadow-sm";
const FIELD =
  "mt-1.5 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-xs focus:border-indigo-500 focus:outline-2 focus:outline-indigo-200";
const CREATE =
  "w-full cursor-pointer rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50";

function CreateForm() {
  const [values, setValues] = useState(EMPTY);
  const { run, busy, error } = useAction();

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    await run(async () => {
      const made = await createEngagement({
        reference: values.reference,
        client_name: values.client_name,
        current_reporting_date: values.current,
        prior_reporting_date: values.prior || null,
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
        maxLength={type === "text" ? 200 : undefined}
        autoComplete="off"
        value={values[key]}
        onChange={(e) => setValues({ ...values, [key]: e.target.value })}
      />
    </div>
  );

  return (
    <section className={PANEL} aria-labelledby="create-heading">
      <h2 id="create-heading" className="text-lg font-semibold">
        New engagement
      </h2>
      <form onSubmit={(e) => void submit(e)} className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-1">
        {field("reference", "Engagement reference", "text", true)}
        {field("client_name", "Client name", "text", true)}
        {field("current", "Current year-end", "date", true)}
        {field("prior", "Previous year-end (optional)", "date", false)}
        <div className="space-y-3 sm:col-span-2 lg:col-span-1">
          <button type="submit" className={CREATE} disabled={busy}>
            {busy ? "Creating…" : "Create engagement"}
          </button>
          <ErrorMessage error={error} />
        </div>
      </form>
    </section>
  );
}

export function EngagementsPage() {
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
      <header>
        <h1 id="list-heading" className="text-3xl font-semibold tracking-tight">
          Engagements
        </h1>
        <p className="mt-1 text-slate-600">
          Open a client to work on its trade receivables, or create a new engagement.
        </p>
      </header>
      <div className="grid items-start gap-6 lg:grid-cols-[1fr_22rem]">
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
              No engagements yet. Create the first one with the New engagement form.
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
                      className={`${PANEL} group flex flex-wrap items-center gap-4 transition hover:border-indigo-300 hover:shadow-md`}
                    >
                      <span
                        aria-hidden="true"
                        className="grid size-11 shrink-0 place-items-center rounded-lg bg-indigo-50 text-lg font-semibold text-indigo-700 uppercase"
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
                        className="text-xl text-slate-300 group-hover:text-indigo-600"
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
        <CreateForm />
      </div>
    </div>
  );
}
