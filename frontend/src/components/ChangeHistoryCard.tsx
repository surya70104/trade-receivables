// Earlier book balances and settings. Read only when asked for.
import { useEffect, useState } from "react";

import { type ChangeHistory, getChangeHistory } from "../api";
import { YEAR_NAME, formatMoney } from "../format";
import { formatTime } from "./FlagCard";
import { BUTTON_PLAIN, PANEL, ErrorMessage, Loading } from "./Messages";

const when = (recordedAt: string | null, by?: string | null) => {
  const time =
    recordedAt === null ? "saved before history began, time not recorded" : formatTime(recordedAt);
  return `${time}, ${by ? `by ${by}` : "name not recorded"}`;
};

function Lists({ history }: { history: ChangeHistory }) {
  if (history.book_balances.length === 0 && history.settings.length === 0) {
    return (
      <p className="text-sm">
        No change is recorded yet. A value saved earlier is listed once it is changed.
      </p>
    );
  }
  return (
    <>
      <p className="text-sm text-slate-600">
        Newest first. Names are typed by the person working and are not checked, because there is no sign-in.
      </p>
      {history.book_balances.length > 0 && (
        <ul aria-label="Book balance history" className="list-disc pl-5 text-sm">
          {history.book_balances.map((row, index) => (
            <li key={history.book_balances.length - index}>
              {YEAR_NAME[row.period]} book balance {formatMoney(row.amount)}: {when(row.recorded_at, row.recorded_by)}
            </li>
          ))}
        </ul>
      )}
      {history.settings.length > 0 && (
        <ul aria-label="Settings history" className="list-disc pl-5 text-sm">
          {history.settings.map((row, index) => (
            <li key={history.settings.length - index}>
              Day ranges {row.operational_day_limits?.join(", ") ?? "standard"}; allowed difference{" "}
              {row.book_tolerance === null ? "standard" : formatMoney(row.book_tolerance)}:{" "}
              {when(row.recorded_at, row.recorded_by)}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

/** `version` changes when something on the screen is saved, so an open list is read again. */
export function ChangeHistoryCard({
  engagementId,
  version,
}: {
  engagementId: string;
  version: string;
}) {
  const [open, setOpen] = useState(false);
  const [history, setHistory] = useState<ChangeHistory | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    if (!open) return;
    let wanted = true;
    setHistory(null);
    setError(null);
    getChangeHistory(engagementId).then(
      (found) => wanted && setHistory(found),
      (failure: unknown) => wanted && setError(failure),
    );
    return () => {
      wanted = false;
    };
  }, [engagementId, version, open]);

  return (
    <section className={`${PANEL} space-y-2`} aria-labelledby="history-heading">
      <h2 id="history-heading" className="text-lg font-medium">
        Change history
      </h2>
      <button
        type="button"
        className={BUTTON_PLAIN}
        aria-expanded={open}
        onClick={() => setOpen((was) => !was)}
      >
        {open ? "Hide change history" : "Show change history"}
      </button>
      {open && (
        <>
          <ErrorMessage error={error} />
          {!history && error === null && <Loading what="the history" />}
          {history && <Lists history={history} />}
        </>
      )}
    </section>
  );
}
