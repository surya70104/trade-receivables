// The allowed difference for the book-balance check.
import { type FormEvent, useState } from "react";

import { type Settings, saveTolerance } from "../api";
import { useAction } from "../useAction";
import { BUTTON, BUTTON_PLAIN, CARD, ErrorMessage, INPUT, Success } from "./Messages";

export function ToleranceCard({
  engagementId,
  settings,
  onSaved,
}: {
  engagementId: string;
  settings: Settings;
  onSaved: () => void;
}) {
  const [text, setText] = useState(settings.book_tolerance);
  const [saved, setSaved] = useState(false);
  const { run, busy, error } = useAction();

  const send = async (value: string | null) => {
    setSaved(false);
    const ok = await run(async () => {
      const result = await saveTolerance(engagementId, settings.operational_day_limits, value);
      setText(result.book_tolerance);
    });
    if (ok) {
      setSaved(true);
      onSaved();
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void send(text.trim());
  };

  return (
    <section className={CARD} aria-labelledby="tolerance-heading">
      <h2 id="tolerance-heading" className="text-lg font-medium">
        Allowed book-balance difference
      </h2>
      <p className="mt-1 text-sm text-slate-600">
        Used only by the book-balance check (C3). The other checks allow no difference. The actual
        difference is always shown.
      </p>
      <form onSubmit={submit} className="mt-3 space-y-3">
        <div>
          <label htmlFor="tolerance" className="block text-sm">
            Allowed difference in ₹
          </label>
          <input
            id="tolerance"
            className={`${INPUT} max-w-xs`}
            inputMode="decimal"
            autoComplete="off"
            required
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              setSaved(false);
            }}
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="submit" className={BUTTON} disabled={busy}>
            {busy ? "Saving…" : "Save allowed difference"}
          </button>
          <button
            type="button"
            className={BUTTON_PLAIN}
            disabled={busy}
            onClick={() => void send(null)}
          >
            Use standard ₹1.00
          </button>
        </div>
        <ErrorMessage error={error} />
        {saved && <Success>Allowed difference saved.</Success>}
      </form>
    </section>
  );
}
