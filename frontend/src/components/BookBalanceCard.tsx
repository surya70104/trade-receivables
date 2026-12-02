// One year: its end date and the receivables balance from the accounts.
import { type FormEvent, useState } from "react";

import { type Engagement, type Period, setBookBalance } from "../api";
import { YEAR_NAME, formatDate, formatMoney } from "../format";
import { useAction } from "../useAction";
import { BUTTON, BUTTON_PLAIN, CARD, ErrorMessage, INPUT, Success } from "./Messages";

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
  // A balance already entered is shown as it is. Changing it is a deliberate step.
  const [changing, setChanging] = useState(false);
  const { run, busy, error } = useAction();
  const fieldId = `balance-${period.kind}`;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaved(false);
    const ok = await run(async () => {
      // Sent exactly as typed; the backend refuses anything it cannot read exactly.
      onSaved(await setBookBalance(engagementId, period.kind, amount.trim()));
    });
    setSaved(ok);
    if (ok) setChanging(false);
  };

  return (
    <section className={CARD} aria-label={YEAR_NAME[period.kind]}>
      <h3 className="font-medium">{YEAR_NAME[period.kind]}</h3>
      <p className="text-sm text-slate-600">Year ended {formatDate(period.reporting_date)}</p>
      <p className="mt-2">
        Book balance:{" "}
        <strong>
          {period.book_balance === null ? "not entered" : formatMoney(period.book_balance)}
        </strong>
      </p>
      {period.book_balance !== null && !changing && (
        <div className="mt-2 space-y-2">
          <button type="button" className={BUTTON_PLAIN} onClick={() => setChanging(true)}>
            Change balance
          </button>
          {saved && <Success>Book balance saved.</Success>}
        </div>
      )}
      {(period.book_balance === null || changing) && (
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
          }}
          required
        />
        <p className="text-xs text-slate-500">
          Numbers only, up to 2 decimals. No commas or ₹ sign.
        </p>
        <button type="submit" className={BUTTON} disabled={busy}>
          {busy ? "Saving…" : "Save balance"}
        </button>
        <ErrorMessage error={error} />
        {saved && <Success>Book balance saved.</Success>}
      </form>
      )}
    </section>
  );
}
