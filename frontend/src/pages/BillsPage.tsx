// The uploaded bills of one engagement, by year and customer code.
import { type FormEvent, useState } from "react";

import { type Bill, getEngagement, listBills } from "../api";
import { EngagementHeading } from "../components/EngagementHeading";
import { BUTTON, BUTTON_PLAIN, CARD, ErrorMessage, INPUT, Loading } from "../components/Messages";
import { Pager } from "../components/Pager";
import { YEAR_NAME, formatDate, formatMoney } from "../format";
import { type Route, href } from "../router";
import { useLoad } from "../useLoad";

type View = Extract<Route, { name: "bills" }>;

const NOT_GIVEN = "not given";
const yesNo = (value: boolean | null) => (value === null ? NOT_GIVEN : value ? "Yes" : "No");
const date = (value: string | null) => (value === null ? NOT_GIVEN : formatDate(value));

const STATUS = { current: "Current", non_current: "Non-current" } as const;
const QUALITY = {
  good: "Good",
  significant_increase: "Significant increase in credit risk",
  impaired: "Credit impaired",
} as const;

const AUDIT_COLUMNS: [string, (bill: Bill) => string][] = [
  ["Due date", (b) => date(b.due_date)],
  ["No due date agreed", (b) => yesNo(b.no_due_date_agreed)],
  ["Transaction date", (b) => date(b.transaction_date)],
  ["Current or non-current", (b) => (b.current_status ? STATUS[b.current_status] : NOT_GIVEN)],
  ["Unbilled", (b) => yesNo(b.unbilled)],
  ["Disputed", (b) => yesNo(b.disputed)],
  ["Credit quality", (b) => (b.credit_quality ? QUALITY[b.credit_quality] : NOT_GIVEN)],
  ["Secured", (b) => yesNo(b.secured)],
];

const CELL = "px-3 py-2 align-top";

const NATURE_NAME: Record<string, string> = {
  goods: "Goods",
  services: "Services",
  not_trade: "Not trade",
};

/** What the bill is for: the nature, and the description in the auditor's words. */
function Nature({ bill }: { bill: Bill }) {
  if (!bill.nature && !bill.description) return <span className="text-slate-400">not given</span>;
  return (
    <>
      {bill.nature && (
        <span
          className={`inline-block rounded-full px-2 py-0.5 text-xs font-semibold ${
            bill.nature === "not_trade" ? "bg-red-100 text-red-900" : "bg-green-100 text-green-900"
          }`}
        >
          {NATURE_NAME[bill.nature] ?? bill.nature}
        </span>
      )}
      {bill.description && <span className="block">{bill.description}</span>}
    </>
  );
}

function BillTable({ bills, audit }: { bills: Bill[]; audit: boolean }) {
  return (
    <div className={`${CARD} overflow-x-auto p-0`}>
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-slate-300">
            <th className={CELL}>Customer</th>
            <th className={CELL}>What for</th>
            <th className={CELL}>Ledger</th>
            <th className={CELL}>Bill number</th>
            <th className={CELL}>Bill date</th>
            <th className={`${CELL} text-right`}>Amount</th>
            {audit &&
              AUDIT_COLUMNS.map(([name]) => (
                <th key={name} className={CELL}>
                  {name}
                </th>
              ))}
          </tr>
        </thead>
        <tbody>
          {bills.map((bill) => (
            <tr key={bill.id} className="border-b border-slate-200">
              <td className={CELL}>
                <span className="font-medium">{bill.party_code}</span>
                {bill.party_name && <span className="block">{bill.party_name}</span>}
                {!bill.in_customer_list && (
                  <span className="block text-amber-800">not in customer list</span>
                )}
              </td>
              <td className={CELL}>
                <Nature bill={bill} />
              </td>
              <td className={CELL}>{bill.ledger ?? "blank"}</td>
              <td className={CELL}>{bill.bill_number ?? "blank"}</td>
              <td className={`${CELL} whitespace-nowrap`}>
                {bill.bill_date ? formatDate(bill.bill_date) : "blank"}
              </td>
              <td className={`${CELL} text-right whitespace-nowrap tabular-nums`}>
                {formatMoney(bill.amount)}
              </td>
              {audit &&
                AUDIT_COLUMNS.map(([name, read]) => (
                  <td key={name} className={CELL}>
                    {read(bill)}
                  </td>
                ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function BillsPage({ view }: { view: View }) {
  const [typed, setTyped] = useState(view.customer ?? "");
  const [audit, setAudit] = useState(false);
  const engagement = useLoad(view.id, () => getEngagement(view.id));
  const years = engagement.data?.periods.map((p) => p.kind) ?? [];
  const hasYear = years.includes(view.year);
  const bills = useLoad(
    JSON.stringify([view.id, view.year, view.customer, view.page, hasYear]),
    () =>
      hasYear
        ? listBills(view.id, view.year, view.customer, view.page)
        : new Promise<never>(() => {}),
  );

  const go = (changes: Partial<View>) => {
    window.location.hash = href({ ...view, page: 1, ...changes });
  };

  const filter = (event: FormEvent) => {
    event.preventDefault();
    go({ customer: typed.trim() || null });
  };

  if (!engagement.data) {
    return engagement.error ? (
      <div className="space-y-3">
        <ErrorMessage error={engagement.error} />
        <button type="button" className={BUTTON_PLAIN} onClick={engagement.retry}>
          Try again
        </button>
      </div>
    ) : (
      <Loading what="the engagement" />
    );
  }

  return (
    <div className="space-y-4">
      <EngagementHeading engagement={engagement.data} title="Bills" />
      <div role="group" aria-label="Year" className="flex gap-2">
        {engagement.data.periods.map((period) => (
          <button
            key={period.kind}
            type="button"
            aria-pressed={view.year === period.kind}
            className={view.year === period.kind ? BUTTON : BUTTON_PLAIN}
            onClick={() => go({ year: period.kind })}
          >
            {YEAR_NAME[period.kind]}
          </button>
        ))}
      </div>
      <form onSubmit={filter} className="flex flex-wrap items-end gap-2">
        <div>
          <label htmlFor="customer-code" className="block text-sm">
            Customer code (exact; capitals matter)
          </label>
          <input
            id="customer-code"
            className={INPUT}
            maxLength={200}
            autoComplete="off"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
          />
        </div>
        <button type="submit" className={BUTTON}>
          Filter
        </button>
        {view.customer && (
          <button
            type="button"
            className={BUTTON_PLAIN}
            onClick={() => {
              setTyped("");
              go({ customer: null });
            }}
          >
            Show all customers
          </button>
        )}
      </form>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={audit} onChange={(e) => setAudit(e.target.checked)} />
        Show audit columns
      </label>

      {!hasYear && <p>This engagement has no previous year.</p>}
      {bills.error !== null && (
        <div className="space-y-3">
          <ErrorMessage error={bills.error} />
          <button type="button" className={BUTTON_PLAIN} onClick={bills.retry}>
            Try again
          </button>
        </div>
      )}
      {hasYear && !bills.data && bills.error === null && <Loading what="bills" />}
      {bills.data && (
        <>
          {view.customer && <p className="text-sm">Showing customer code {view.customer} only.</p>}
          {bills.data.total === 0 ? (
            <p className="text-slate-600">
              {view.customer
                ? "No bills for this customer code in this year."
                : "No bills are saved for this year."}
            </p>
          ) : (
            bills.data.bills.length > 0 && <BillTable bills={bills.data.bills} audit={audit} />
          )}
          <Pager
            page={view.page}
            total={bills.data.total}
            what="bills"
            linkTo={(page) => href({ ...view, page })}
          />
        </>
      )}
    </div>
  );
}
