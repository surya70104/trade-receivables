// Changing the day ranges of the operational ageing.
import { type FormEvent, useState } from "react";

import { ApiError, type Settings, saveDayLimits } from "../api";
import { useAction } from "../useAction";
import { BUTTON, BUTTON_PLAIN, CARD, ErrorMessage, INPUT, Success } from "./Messages";

/** "30, 60, 90" becomes [30, 60, 90]; anything else is not guessed at. */
export function readDayLimits(text: string): number[] | null {
  const parts = text.split(",").map((part) => part.trim());
  return parts.every((part) => /^\d{1,4}$/.test(part)) ? parts.map(Number) : null;
}

export function DayRangesCard({
  engagementId,
  settings,
  onSaved,
}: {
  engagementId: string;
  settings: Settings;
  onSaved: () => void;
}) {
  const [text, setText] = useState(settings.operational_day_limits.join(", "));
  const [saved, setSaved] = useState(false);
  const { run, busy, error } = useAction();

  const send = async (limits: number[] | null) => {
    setSaved(false);
    const ok = await run(async () => {
      if (limits !== null && limits.length === 0) {
        throw new ApiError("Type whole numbers of days separated by commas.", null);
      }
      // The standard allowed difference is left unsaved, so it never becomes the
      // engagement's own value by accident.
      const own = settings.book_tolerance_is_standard ? null : settings.book_tolerance;
      const result = await saveDayLimits(engagementId, limits, own);
      setText(result.operational_day_limits.join(", "));
    });
    if (ok) {
      setSaved(true);
      onSaved();
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void send(readDayLimits(text) ?? []);
  };

  return (
    <section className={CARD} aria-labelledby="ranges-heading">
      <h2 id="ranges-heading" className="text-lg font-medium">
        Day ranges
      </h2>
      <p className="mt-1 text-sm text-slate-600">
        Give the last day of each range, increasing, up to 729. The 2-year and 3-year limits that
        follow are fixed. This changes the operational ageing only, for this engagement.
      </p>
      <form onSubmit={submit} className="mt-3 space-y-3">
        <div>
          <label htmlFor="day-limits" className="block text-sm">
            Last day of each range
          </label>
          <input
            id="day-limits"
            className={`${INPUT} max-w-md`}
            autoComplete="off"
            value={text}
            onChange={(e) => {
              setText(e.target.value);
              setSaved(false);
            }}
          />
        </div>
        <div className="flex flex-wrap gap-2">
          <button type="submit" className={BUTTON} disabled={busy}>
            {busy ? "Saving…" : "Save day ranges"}
          </button>
          <button
            type="button"
            className={BUTTON_PLAIN}
            disabled={busy}
            onClick={() => void send(null)}
          >
            Use standard ranges
          </button>
        </div>
        <ErrorMessage error={error} />
        {saved && <Success>Day ranges saved.</Success>}
      </form>
    </section>
  );
}
