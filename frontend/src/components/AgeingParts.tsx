// Pieces both ageing screens share.
import type { Cell, Engagement, PeriodKind } from "../api";
import { YEAR_NAME, formatMoney } from "../format";
import { BUTTON, BUTTON_PLAIN, ErrorMessage } from "./Messages";

export const TH = "px-3 py-2.5 align-bottom";
export const TD = "px-3 py-2 align-top";
export const NUMBER = `${TD} text-right whitespace-nowrap tabular-nums`;

/** A dash means no bills are there. Bills that add up to nothing show ₹0.00. */
export function amountText(cell: Cell | undefined): string {
  return cell && cell.bills > 0 ? formatMoney(cell.amount) : "—";
}

export function YearButtons({
  engagement,
  year,
  onChoose,
}: {
  engagement: Engagement;
  year: PeriodKind;
  onChoose: (year: PeriodKind) => void;
}) {
  return (
    <div role="group" aria-label="Year" className="flex gap-2">
      {engagement.periods.map((period) => (
        <button
          key={period.kind}
          type="button"
          aria-pressed={year === period.kind}
          className={year === period.kind ? BUTTON : BUTTON_PLAIN}
          onClick={() => onChoose(period.kind)}
        >
          {YEAR_NAME[period.kind]}
        </button>
      ))}
    </div>
  );
}

export function LoadFailed({ error, onRetry }: { error: unknown; onRetry: () => void }) {
  return (
    <div className="space-y-3">
      <ErrorMessage error={error} />
      <button type="button" className={BUTTON_PLAIN} onClick={onRetry}>
        Try again
      </button>
    </div>
  );
}
