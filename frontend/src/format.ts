// How money and dates are shown. Both arrive from the backend as text and are formatted as
// text: money is never turned into a JavaScript number, which could change its paise.

const MONEY = /^(-?)(\d+)(?:\.(\d{1,2}))?$/;

/** "-1234567.5" becomes "-₹12,34,567.50", with Indian digit grouping. */
export function formatMoney(value: string): string {
  const found = MONEY.exec(value);
  if (!found) return value; // never alter something that is not plain money
  const [, sign = "", whole = "", paise = ""] = found;
  const last = whole.slice(-3);
  const rest = whole.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ",");
  const grouped = rest ? `${rest},${last}` : last;
  return `${sign}₹${grouped}.${paise.padEnd(2, "0")}`;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2026-03-31" becomes "31 Mar 2026". No time zone is involved, so the day cannot shift. */
export function formatDate(value: string): string {
  const found = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  const month = found ? MONTHS[Number(found[2]) - 1] : undefined;
  if (!found || !month) return value;
  return `${Number(found[3])} ${month} ${found[1]}`;
}

export const YEAR_NAME = { current: "Current year", prior: "Previous year" } as const;
