// Screen 1: the engagements, and a form to create one.
import { type FormEvent, useCallback, useEffect, useState } from "react";

import { type Engagement, createEngagement, listEngagements } from "../api";
import { BUTTON, BUTTON_PLAIN, CARD, ErrorMessage, INPUT, Loading } from "../components/Messages";
import { formatDate } from "../format";
import { href } from "../router";
import { useAction } from "../useAction";

const EMPTY = { reference: "", client_name: "", current: "", prior: "" };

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
      <label htmlFor={key} className="block text-sm">
        {label}
      </label>
      <input
        id={key}
        type={type}
        className={INPUT}
        required={required}
        maxLength={type === "text" ? 200 : undefined}
        autoComplete="off"
        value={values[key]}
        onChange={(e) => setValues({ ...values, [key]: e.target.value })}
      />
    </div>
  );

  return (
    <section className={CARD} aria-labelledby="create-heading">
      <h2 id="create-heading" className="text-lg font-medium">
        New engagement
      </h2>
      <form onSubmit={(e) => void submit(e)} className="mt-3 grid gap-3 sm:grid-cols-2">
        {field("reference", "Engagement reference", "text", true)}
        {field("client_name", "Client name", "text", true)}
        {field("current", "Current year-end", "date", true)}
        {field("prior", "Previous year-end (optional)", "date", false)}
        <div className="space-y-3 sm:col-span-2">
          <button type="submit" className={BUTTON} disabled={busy}>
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
      <section aria-labelledby="list-heading">
        <h1 id="list-heading" className="text-2xl font-semibold">
          Engagements
        </h1>
        <div className="mt-3 space-y-3">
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
            <p className="text-slate-600">No engagements yet. Create the first one below.</p>
          )}
          {engagements && engagements.length > 0 && (
            <ul className="space-y-2">
              {engagements.map((e) => {
                const current = e.periods.find((p) => p.kind === "current");
                return (
                  <li key={e.id}>
                    <a
                      href={href({ name: "engagement", id: e.id })}
                      className={`${CARD} flex flex-wrap items-baseline gap-x-3 hover:border-slate-400`}
                    >
                      <strong>{e.reference}</strong>
                      <span>{e.client_name}</span>
                      {current && (
                        <span className="text-sm text-slate-600">
                          Year ended {formatDate(current.reporting_date)}
                        </span>
                      )}
                    </a>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </section>
      <CreateForm />
    </div>
  );
}
