// Customer totals for both years, side by side, with links to the bills behind them. Every
// figure comes from the backend; nothing is added up here.
import { type CustomerAmounts, type PartySummary, getEngagement, getPartySummary } from "../api";
import { EngagementHeading } from "../components/EngagementHeading";
import { BUTTON_PLAIN, ErrorMessage, Loading } from "../components/Messages";
import { Pager } from "../components/Pager";
import { YEAR_NAME, formatDate, formatMoney } from "../format";
import { href } from "../router";
import { useLoad } from "../useLoad";

const CELL = "px-3 py-2 align-top";
const NUMBER = `${CELL} text-right whitespace-nowrap tabular-nums`;
// The year groups are set apart by a darker rule.
const YEAR_EDGE = "border-l-2 border-l-slate-400";
const HEADINGS = ["Bills", "Positive (₹)", "Credits (₹)", "Net total (₹)", "Share (%)"];
/** Figures in the table: the "(₹)" is in the column heading, not on every row. */
const figure = (value: string) => formatMoney(value).replace("₹", "");

/** One strip of four figures above the table, all from the backend. */
function Strip({ summary, page }: { summary: PartySummary; page: number }) {
  const current = summary.years.find((y) => y.kind === "current");
  const prior = summary.years.find((y) => y.kind === "prior");
  // The list is ordered by current-year net total, so the first row on page 1 is the largest.
  const top = page === 1 ? summary.customers[0] : undefined;
  const cells: [string, string][] = [
    ["Current year net total", current ? `${formatMoney(current.totals.net)} | ${current.totals.bills} bills` : "—"],
    ["Previous year net total", prior ? `${formatMoney(prior.totals.net)} | ${prior.totals.bills} bills` : "No previous year"],
    ["Customers", `${summary.total_customers} ${summary.total_customers === 1 ? "customer" : "customers"}`],
    [
      "Largest customer share",
      top?.current.share_percent != null
        ? `${top.current.share_percent}% (${top.party_name ?? top.party_code})`
        : "—",
    ],
  ];
  return (
    <dl className="grid overflow-hidden rounded-md border border-slate-200 bg-white sm:grid-cols-2 xl:grid-cols-4">
      {cells.map(([label, value], index) => (
        <div
          key={label}
          className={`px-4 py-3 ${index > 0 ? "border-t border-slate-200 sm:border-t-0" : ""} ${index % 2 === 1 ? "sm:border-l" : ""} ${index === 2 ? "sm:border-t xl:border-t-0 xl:border-l" : ""} ${index === 3 ? "sm:border-t xl:border-t-0" : ""} border-slate-200`}
        >
          <dt className="text-sm text-slate-600">{label}:</dt>
          <dd className="mt-0.5 text-base font-semibold break-words text-slate-900 tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function Summary({ id, summary }: { id: string; summary: PartySummary }) {
  const kinds = summary.years.map((y) => y.kind);
  return (
    <div className="overflow-x-auto bg-white">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-slate-200">
            <th rowSpan={2} className={`${CELL} align-middle`}>
              Customer code and name
            </th>
            {summary.years.map((year) => (
              <th key={year.kind} colSpan={5} className={`${CELL} ${YEAR_EDGE} text-center`}>
                {YEAR_NAME[year.kind]}, ended {formatDate(year.reporting_date)}
              </th>
            ))}
          </tr>
          <tr className="border-b border-slate-300">
            {kinds.flatMap((kind) =>
              HEADINGS.map((name, index) => (
                <th
                  key={`${kind}-${name}`}
                  className={`${CELL} text-right ${index === 0 ? YEAR_EDGE : ""}`}
                >
                  {name}
                </th>
              )),
            )}
          </tr>
        </thead>
        <tbody>
          {summary.customers.map((customer) => (
            <tr key={customer.party_code} className="border-b border-slate-200">
              <th scope="row" className={`${CELL} font-normal`}>
                <span className="font-medium">{customer.party_code}</span>
                {customer.party_name && <span className="block">{customer.party_name}</span>}
                {!customer.in_customer_list && (
                  <span className="block text-amber-800">not in customer list</span>
                )}
              </th>
              {kinds.flatMap((kind) => {
                const figures: CustomerAmounts | null =
                  kind === "current" ? customer.current : customer.prior;
                if (!figures) return [];
                const link = href({
                  name: "bills",
                  id,
                  year: kind,
                  customer: customer.party_code,
                  page: 1,
                });
                return [
                  <td key={`${kind}-bills`} className={`${NUMBER} ${YEAR_EDGE}`}>
                    {figures.bills > 0 ? (
                      <a
                        href={link}
                        className="underline"
                        aria-label={`${figures.bills} ${figures.bills === 1 ? "bill" : "bills"} of ${customer.party_code}, ${YEAR_NAME[kind].toLowerCase()}`}
                      >
                        {figures.bills}
                      </a>
                    ) : (
                      0
                    )}
                  </td>,
                  <td key={`${kind}-positive`} className={NUMBER}>
                    {figure(figures.positive)}
                  </td>,
                  <td key={`${kind}-credit`} className={NUMBER}>
                    {figure(figures.credit)}
                  </td>,
                  <td key={`${kind}-net`} className={`${NUMBER} font-medium`}>
                    {figure(figures.net)}
                  </td>,
                  <td key={`${kind}-share`} className={NUMBER}>
                    {figures.share_percent === null ? "no share" : `${figures.share_percent}%`}
                  </td>,
                ];
              })}
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" className={CELL}>
              All customers
            </th>
            {summary.years.flatMap((year) => [
              <td key={`${year.kind}-bills`} className={`${NUMBER} ${YEAR_EDGE}`}>
                {year.totals.bills}
              </td>,
              <td key={`${year.kind}-positive`} className={NUMBER}>
                {figure(year.totals.positive)}
              </td>,
              <td key={`${year.kind}-credit`} className={NUMBER}>
                {figure(year.totals.credit)}
              </td>,
              <td key={`${year.kind}-net`} className={NUMBER}>
                {figure(year.totals.net)}
              </td>,
              <td key={`${year.kind}-share`} className={NUMBER} />,
            ])}
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

export function CustomersPage({ id, page }: { id: string; page: number }) {
  const engagement = useLoad(id, () => getEngagement(id));
  const summary = useLoad(`${id} ${page}`, () => getPartySummary(id, page));
  const error = engagement.error ?? summary.error;

  if (error !== null) {
    return (
      <div className="space-y-3">
        <a href={href({ name: "engagement", id })} className="text-sm underline">
          ← Back to engagement
        </a>
        <ErrorMessage error={error} />
        <button
          type="button"
          className={BUTTON_PLAIN}
          onClick={() => {
            engagement.retry();
            summary.retry();
          }}
        >
          Try again
        </button>
      </div>
    );
  }
  if (!engagement.data || !summary.data) return <Loading what="the customer summary" />;

  return (
    <div className="space-y-4">
      <EngagementHeading engagement={engagement.data} title="Customer summary" />
      <p className="text-sm text-slate-600">
        Share is a customer's positive net total as a part of all positive customer net totals. A
        zero or negative net total has no share. Rounded shares may not add up to exactly 100%.
        Select a bill count to see those bills. Largest current-year net total comes first.
      </p>
      {summary.data.total_customers === 0 ? (
        <p>No bills are uploaded for this engagement yet.</p>
      ) : (
        <>
          <Strip summary={summary.data} page={page} />
          <Summary id={id} summary={summary.data} />
          <p className="rounded-md border border-slate-200 bg-white px-4 py-2.5 text-sm text-slate-600">
            The "All customers" row covers every customer, including those on other pages.
          </p>
          <Pager
            page={page}
            total={summary.data.total_customers}
            what="customers"
            linkTo={(next) => href({ name: "customers", id, page: next })}
          />
        </>
      )}
    </div>
  );
}
