// Operational ageing from the bill date: customer totals, then ageing totals, then each
// customer by age. Every figure comes from the backend.
import { Fragment, useState } from "react";

import {
  type OperationalAgeing,
  getEngagement,
  getOperationalAgeing,
  getSettings,
} from "../api";
import { LoadFailed, NUMBER, TD, TH, YearButtons, amountText } from "../components/AgeingParts";
import { DayRangesCard } from "../components/DayRangesCard";
import { EngagementHeading } from "../components/EngagementHeading";
import { CARD, Loading } from "../components/Messages";
import { Pager } from "../components/Pager";
import { ProvisionalBanner } from "../components/ProvisionalBanner";
import { YEAR_NAME, formatDate, formatMoney } from "../format";
import { type Route, href } from "../router";
import { useLoad } from "../useLoad";

type View = Extract<Route, { name: "operational-ageing" }>;
type Year = OperationalAgeing["years"][number];

function CustomerName({ customer }: { customer: Year["customers"][number] }) {
  return (
    <>
      <span className="font-medium">{customer.party_code}</span>
      {customer.party_name && <span className="block">{customer.party_name}</span>}
      {!customer.in_customer_list && (
        <span className="block text-amber-800">not in customer list</span>
      )}
    </>
  );
}

function CustomerTotals({ view, year }: { view: View; year: Year }) {
  return (
    <section aria-labelledby="customer-totals" className="space-y-2">
      <h2 id="customer-totals" className="text-lg font-medium">
        Customer totals
      </h2>
      <div className={`${CARD} overflow-x-auto p-0`}>
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-300">
              <th className={TH}>Customer</th>
              <th className={`${TH} text-right`}>Bills</th>
              <th className={`${TH} text-right`}>Net total</th>
            </tr>
          </thead>
          <tbody>
            {year.customers.map((customer) => (
              <tr key={customer.party_code} className="border-b border-slate-200">
                <th scope="row" className={`${TD} font-normal`}>
                  <CustomerName customer={customer} />
                </th>
                <td className={NUMBER}>
                  <a
                    className="underline"
                    aria-label={`See bills of ${customer.party_code}`}
                    href={href({
                      name: "bills",
                      id: view.id,
                      year: year.kind,
                      customer: customer.party_code,
                      page: 1,
                    })}
                  >
                    {customer.total.bills}
                  </a>
                </td>
                <td className={`${NUMBER} font-medium`}>{formatMoney(customer.total.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Pager
        page={view.page}
        total={year.total_customers}
        what="customers"
        linkTo={(page) => href({ ...view, page })}
      />
    </section>
  );
}

function AgeTotals({ ageing }: { ageing: OperationalAgeing }) {
  // Both years side by side, whichever year the rest of the page shows.
  const { years } = ageing;
  return (
    <section aria-labelledby="age-totals" className="space-y-2">
      <h2 id="age-totals" className="text-lg font-medium">
        Ageing totals, all customers
      </h2>
      <div className={`${CARD} max-w-4xl overflow-x-auto p-0`}>
        <table aria-labelledby="age-totals" className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-300">
              <th className={TH}>Age from bill date</th>
              {years.map((y) => (
                <Fragment key={y.kind}>
                  <th className={`${TH} text-right`}>{YEAR_NAME[y.kind]}: bills</th>
                  <th className={`${TH} text-right`}>{YEAR_NAME[y.kind]}: amount</th>
                </Fragment>
              ))}
            </tr>
          </thead>
          <tbody>
            {ageing.columns.map((column) => (
              <tr key={column.key} className="border-b border-slate-200">
                <th scope="row" className={`${TD} font-normal`}>
                  {column.label}
                </th>
                {years.map((y) => (
                  <Fragment key={y.kind}>
                    <td className={NUMBER}>{y.totals[column.key]?.bills ?? 0}</td>
                    <td className={NUMBER}>{amountText(y.totals[column.key])}</td>
                  </Fragment>
                ))}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="bg-slate-100 font-medium">
              <th scope="row" className={TD}>
                Total
              </th>
              {years.map((y) => (
                <Fragment key={y.kind}>
                  <td className={NUMBER}>{y.total.bills}</td>
                  <td className={NUMBER}>{formatMoney(y.total.amount)}</td>
                </Fragment>
              ))}
            </tr>
          </tfoot>
        </table>
      </div>
    </section>
  );
}

function ByCustomer({ ageing, year }: { ageing: OperationalAgeing; year: Year }) {
  return (
    <section aria-labelledby="by-customer" className="space-y-2">
      <h2 id="by-customer" className="text-lg font-medium">
        Each customer by age
      </h2>
      <p className="text-sm text-slate-600">
        The customers on this page. A dash means no bills. Scroll sideways to see every column.
      </p>
      <div className={`${CARD} overflow-x-auto p-0`}>
        <table aria-labelledby="by-customer" className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-300">
              <th className={TH}>Customer</th>
              {ageing.columns.map((column) => (
                <th key={column.key} className={`${TH} text-right`}>
                  {column.label}
                </th>
              ))}
              <th className={`${TH} text-right`}>Net total</th>
            </tr>
          </thead>
          <tbody>
            {year.customers.map((customer) => (
              <tr key={customer.party_code} className="border-b border-slate-200">
                <th scope="row" className={`${TD} font-normal`}>
                  <CustomerName customer={customer} />
                </th>
                {ageing.columns.map((column) => (
                  <td key={column.key} className={NUMBER}>
                    {amountText(customer.cells[column.key])}
                  </td>
                ))}
                <td className={`${NUMBER} font-medium`}>{formatMoney(customer.total.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export function OperationalAgeingPage({ view }: { view: View }) {
  // Raised after the day ranges are saved, so every figure is fetched again.
  const [version, setVersion] = useState(0);
  const engagement = useLoad(view.id, () => getEngagement(view.id));
  const settings = useLoad(view.id, () => getSettings(view.id));
  const ageing = useLoad(`${view.id} ${view.page} ${version}`, () =>
    getOperationalAgeing(view.id, view.page),
  );

  if (engagement.error !== null) {
    return <LoadFailed error={engagement.error} onRetry={engagement.retry} />;
  }
  if (!engagement.data) return <Loading what="the engagement" />;

  const year = ageing.data?.years.find((y) => y.kind === view.year);
  const hasYear = engagement.data.periods.some((p) => p.kind === view.year);

  return (
    <div className="space-y-5">
      <EngagementHeading engagement={engagement.data} title="Operational ageing" />
      <ProvisionalBanner what="These age ranges are test rules. This is not the Schedule III ageing." />
      <YearButtons
        engagement={engagement.data}
        year={view.year}
        onChoose={(chosen) => {
          window.location.hash = href({ ...view, year: chosen, page: 1 });
        }}
      />
      {!hasYear && <p>This engagement has no previous year.</p>}
      {ageing.error !== null && <LoadFailed error={ageing.error} onRetry={ageing.retry} />}
      {!ageing.data && ageing.error === null && <Loading what="the ageing" />}
      {ageing.data && year && (
        <>
          <p className="text-sm text-slate-600">
            {YEAR_NAME[year.kind]}: age counted from the bill date to{" "}
            {formatDate(year.reporting_date)}. Credits are included as negative amounts.
          </p>
          {year.total.bills === 0 ? (
            <p>No bills are saved for this year.</p>
          ) : (
            <>
              <CustomerTotals view={view} year={year} />
              <AgeTotals ageing={ageing.data} />
              <ByCustomer ageing={ageing.data} year={year} />
            </>
          )}
        </>
      )}
      {settings.error !== null && <LoadFailed error={settings.error} onRetry={settings.retry} />}
      {settings.data && (
        <DayRangesCard
          engagementId={view.id}
          settings={settings.data}
          onSaved={() => setVersion((n) => n + 1)}
        />
      )}
    </div>
  );
}
