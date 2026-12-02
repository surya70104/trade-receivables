// One year: its end date and the receivables balance from the accounts.
import { type FormEvent, useState } from "react";

import { type Engagement, type Period, setBookBalance } from "../api";
import { requireActor } from "../actor";
import { YEAR_NAME, formatDate, formatMoney } from "../format";
import { useAction } from "../useAction";
import { BUTTON, BUTTON_PLAIN, PANEL, ErrorMessage, INPUT, Success } from "./Messages";

export function BookBalanceCard({
  engagementId,
  period,
  onSaved,
}: {
  engagementId: string;
  period: Period;
  onSaved: (engagement: Engagement) => void;
}) {
  const [amount, setAmount] = useState(period.book_balance ?? "");
  const [saved, setSaved] = useState(false);
  // The amount being asked about, until the auditor confirms it.
  const [asking, setAsking] = useState<string | null>(null);
  const { run, busy, error } = useAction();
  const fieldId = `balance-${period.kind}`;

  const save = async (typed: string) => {
    setSaved(false);
    const ok = await run(async () => {
      // Sent exactly as typed; the backend refuses anything it cannot read exactly.
      onSaved(await setBookBalance(engagementId, period.kind, typed));
    });
    setSaved(ok);
    setAsking(null);
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const typed = amount.trim();
    // Ask first, so a slip of the finger is not saved. Anything odd goes straight to the
    // backend, which says what is wrong with it.
    if (/^-?\d+(\.\d{1,2})?$/.test(typed)) {
      try {
        requireActor();
      } catch {
        await save(typed);
        return;
      }
      setSaved(false);
      setAsking(typed);
      return;
    }
    await save(typed);
  };

  return (
    <section className={PANEL} aria-label={YEAR_NAME[period.kind]}>
      <h3 className="font-medium">{YEAR_NAME[period.kind]}</h3>
      <p className="text-sm text-slate-600">Year ended {formatDate(period.reporting_date)}</p>
      <p className="mt-3 text-sm text-slate-600">Book balance</p>
      <p className="text-3xl font-semibold tracking-tight">
        {period.book_balance === null ? (
          <span className="text-xl text-amber-700">not entered</span>
        ) : (
          formatMoney(period.book_balance)
        )}
      </p>
      {saved && period.book_balance !== null && <Success>Book balance saved.</Success>}
      {period.book_balance === null && (
      <form onSubmit={(e) => void submit(e)} className="mt-2 space-y-2">
        <label htmlFor={fieldId} className="block text-sm">
          {YEAR_NAME[period.kind]} book balance in ₹
        </label>
        <input
          id={fieldId}
          className={INPUT}
          inputMode="decimal"
          autoComplete="off"
          placeholder="Example: 150000.00"
          value={amount}
          onChange={(e) => {
            setAmount(e.target.value);
            setSaved(false);
            setAsking(null);
          }}
          required
        />
        <p className="text-xs text-slate-500">
          Numbers only, up to 2 decimals. No commas or ₹ sign.
        </p>
        {asking === null ? (
          <button type="submit" className={BUTTON} disabled={busy}>
            {busy ? "Saving…" : "Save balance"}
          </button>
        ) : (
          <div role="alertdialog" aria-label="Confirm the book balance" className="space-y-2">
            <p className="text-sm font-medium">
              Are you sure the {YEAR_NAME[period.kind].toLowerCase()} book balance is{" "}
              {formatMoney(asking)}?
            </p>
            <div className="flex gap-2">
              <button type="button" className={BUTTON} disabled={busy} onClick={() => void save(asking)}>
                Yes, save
              </button>
              <button type="button" className={BUTTON_PLAIN} disabled={busy} onClick={() => setAsking(null)}>
                No, go back
              </button>
            </div>
          </div>
        )}
        <ErrorMessage error={error} />
      </form>
      )}
    </section>
  );
}
