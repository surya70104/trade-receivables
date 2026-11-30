// Customer totals for both years, side by side, with links to the bills behind them. Every
// figure comes from the backend; nothing is added up here.
import { type CustomerAmounts, type PartySummary, getEngagement, getPartySummary } from "../api";
import { EngagementHeading } from "../components/EngagementHeading";
import { BUTTON_PLAIN, CARD, ErrorMessage, Loading } from "../components/Messages";
import { Pager } from "../components/Pager";
import { ProvisionalBanner } from "../components/ProvisionalBanner";
import { YEAR_NAME, formatDate, formatMoney } from "../format";
import { href } from "../router";
import { useLoad } from "../useLoad";

const CELL = "px-3 py-2 align-top";
const NUMBER = `${CELL} text-right whitespace-nowrap tabular-nums`;
const YEAR_EDGE = "border-l border-slate-300";
const HEADINGS = ["Bills", "Positive", "Credits", "Net total", "Share"];

function Summary({ id, summary }: { id: string; summary: PartySummary }) {
  const kinds = summary.years.map((y) => y.kind);
  return (
    <div className={`${CARD} overflow-x-auto p-0`}>
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-slate-200">
            <th rowSpan={2} className={CELL}>
              Customer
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
                    {formatMoney(figures.positive)}
                  </td>,
                  <td key={`${kind}-credit`} className={NUMBER}>
                    {formatMoney(figures.credit)}
                  </td>,
                  <td key={`${kind}-net`} className={`${NUMBER} font-medium`}>
                    {formatMoney(figures.net)}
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
          <tr className="bg-slate-100 font-medium">
            <th scope="row" className={CELL}>
              All customers
            </th>
            {summary.years.flatMap((year) => [
              <td key={`${year.kind}-bills`} className={`${NUMBER} ${YEAR_EDGE}`}>
                {year.totals.bills}
              </td>,
              <td key={`${year.kind}-positive`} className={NUMBER}>
                {formatMoney(year.totals.positive)}
              </td>,
              <td key={`${year.kind}-credit`} className={NUMBER}>
                {formatMoney(year.totals.credit)}
              </td>,
              <td key={`${year.kind}-net`} className={NUMBER}>
                {formatMoney(year.totals.net)}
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
      <ProvisionalBanner what="The share rule is a test rule." />
      <p className="text-sm text-slate-600">
        Share is a customer's positive net total as a part of all positive customer net totals. A
        zero or negative net total has no share. Rounded shares may not add up to exactly 100%.
        Select a bill count to see those bills. Largest current-year net total comes first.
      </p>
      {summary.data.total_customers === 0 ? (
        <p>No bills are uploaded for this engagement yet.</p>
      ) : (
        <>
          <Summary id={id} summary={summary.data} />
          <p className="text-sm text-slate-600">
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
