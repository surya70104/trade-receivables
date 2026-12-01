// The provisional Schedule III Division II ageing tables. Every figure comes from the backend.
import {
  type AgeColumn,
  type Cell,
  type StatutoryAgeing,
  type StatutoryTable,
  getEngagement,
  getStatutoryAgeing,
} from "../api";
import { LoadFailed, NUMBER, TD, TH, YearButtons, amountText } from "../components/AgeingParts";
import { EngagementHeading } from "../components/EngagementHeading";
import { CARD, Loading } from "../components/Messages";
import { ProvisionalBanner } from "../components/ProvisionalBanner";
import { YEAR_NAME, formatDate, formatMoney } from "../format";
import { type Route, href } from "../router";
import { useLoad } from "../useLoad";

type View = Extract<Route, { name: "schedule-iii" }>;

const billCount = (count: number) => `${count} ${count === 1 ? "bill" : "bills"}`;

const SUB_CLASSES: [string, string][] = [
  ["good_secured", "Considered good, secured"],
  ["good_unsecured", "Considered good, unsecured"],
  ["good_security_not_given", "Considered good, security not given"],
  ["significant_increase", "Significant increase in credit risk"],
  ["impaired", "Credit impaired"],
  ["quality_not_given", "Credit quality not given"],
];

const DIRECTOR: [string, string][] = [
  ["yes", "Due from directors or director-linked parties"],
  ["no", "Not director-linked"],
  ["not_given", "Not given"],
];

function AgeTable({ table, columns }: { table: StatutoryTable; columns: AgeColumn[] }) {
  const headingId = `table-${table.key}`;
  return (
    <section aria-labelledby={headingId} className="space-y-2">
      <h2 id={headingId} className="text-lg font-medium">
        {table.label}
      </h2>
      {table.total.bills === 0 ? (
        <p className="text-sm text-slate-600">No bills in this table.</p>
      ) : (
        <div className={`${CARD} overflow-x-auto p-0`}>
          <table aria-labelledby={headingId} className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-300">
                <th className={TH}>Particulars</th>
                {columns.map((column) => (
                  <th key={column.key} className={`${TH} text-right`}>
                    {column.label}
                  </th>
                ))}
                <th className={`${TH} text-right`}>Total</th>
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row) => (
                <tr key={row.key} className="border-b border-slate-200">
                  <th scope="row" className={`${TD} min-w-48 font-normal`}>
                    {row.label}
                  </th>
                  {columns.map((column) => (
                    <td key={column.key} className={NUMBER}>
                      {amountText(row.cells[column.key])}
                    </td>
                  ))}
                  <td className={`${NUMBER} font-medium`}>{amountText(row.total)}</td>
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="bg-slate-100 font-medium">
                <th scope="row" className={TD}>
                  Total
                </th>
                {columns.map((column) => (
                  <td key={column.key} className={NUMBER}>
                    {amountText(table.column_totals[column.key])}
                  </td>
                ))}
                <td className={NUMBER}>{formatMoney(table.total.amount)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      )}
    </section>
  );
}

function Breakdown({
  id,
  title,
  names,
  cells,
}: {
  id: string;
  title: string;
  names: [string, string][];
  cells: Record<string, Cell>;
}) {
  return (
    <section aria-labelledby={id} className={`${CARD} overflow-x-auto`}>
      <h2 id={id} className="font-medium">
        {title}
      </h2>
      <table aria-labelledby={id} className="mt-2 w-full text-left text-sm">
        <tbody>
          {names.map(([key, label]) => (
            <tr key={key} className="border-b border-slate-200">
              <th scope="row" className="py-1 pr-3 font-normal">
                {label}
              </th>
              <td className="py-1 text-right whitespace-nowrap tabular-nums">
                {amountText(cells[key])}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

/** Each table's age totals for both years. The figures are the backend's, unchanged. */
function SideBySide({ ageing }: { ageing: StatutoryAgeing }) {
  const { years, columns } = ageing;
  const tables = years[0]?.tables ?? [];
  return (
    <section aria-labelledby="side-by-side" className="space-y-2">
      <h2 id="side-by-side" className="text-lg font-medium">
        Both years side by side
      </h2>
      <div className="grid gap-4 lg:grid-cols-3">
        {tables.map((table, index) => (
          <div key={table.key} className={`${CARD} overflow-x-auto`}>
            <table aria-label={`${table.label}, both years`} className="w-full text-left text-sm">
              <caption className="pb-1 text-left font-medium">{table.label}</caption>
              <thead>
                <tr className="border-b border-slate-300">
                  <th className="py-1 pr-2">Age</th>
                  {years.map((y) => (
                    <th key={y.kind} className="py-1 pl-2 text-right">
                      {YEAR_NAME[y.kind]}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {[...columns, { key: "total", label: "Total" }].map((column) => (
                  <tr key={column.key} className="border-b border-slate-200">
                    <th scope="row" className="py-1 pr-2 font-normal">
                      {column.label}
                    </th>
                    {years.map((y) => (
                      <td key={y.kind} className="py-1 pl-2 text-right whitespace-nowrap tabular-nums">
                        {amountText(
                          column.key === "total"
                            ? y.tables[index]?.total
                            : y.tables[index]?.column_totals[column.key],
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
      </div>
    </section>
  );
}

export function StatutoryAgeingPage({ view }: { view: View }) {
  const engagement = useLoad(view.id, () => getEngagement(view.id));
  const ageing = useLoad(view.id, () => getStatutoryAgeing(view.id));

  if (engagement.error !== null) {
    return <LoadFailed error={engagement.error} onRetry={engagement.retry} />;
  }
  if (!engagement.data) return <Loading what="the engagement" />;

  const year = ageing.data?.years.find((y) => y.kind === view.year);
  const hasYear = engagement.data.periods.some((p) => p.kind === view.year);
  const hasBills = year
    ? year.total_in_tables.bills + year.credit_balances_outside_tables.bills > 0
    : false;

  return (
    <div className="space-y-5">
      <EngagementHeading engagement={engagement.data} title="Schedule III ageing" />
      <ProvisionalBanner what="Not ready for a real audit. Loss allowance and related disclosures are not calculated." />
      <YearButtons
        engagement={engagement.data}
        year={view.year}
        onChoose={(chosen) => {
          window.location.hash = href({ ...view, year: chosen });
        }}
      />
      {!hasYear && <p>This engagement has no previous year.</p>}
      {ageing.error !== null && <LoadFailed error={ageing.error} onRetry={ageing.retry} />}
      {!ageing.data && ageing.error === null && <Loading what="the ageing" />}
      {ageing.data &&
        ageing.data.years.length > 1 &&
        ageing.data.years.some(
          (y) => y.total_in_tables.bills + y.credit_balances_outside_tables.bills > 0,
        ) && <SideBySide ageing={ageing.data} />}
      {ageing.data && year && !hasBills && <p>No bills are saved for this year.</p>}
      {ageing.data && year && hasBills && (
        <>
          <p className="text-sm text-slate-600">
            {YEAR_NAME[year.kind]}, ended {formatDate(year.reporting_date)}. Amounts are assumed to
            be before any loss allowance. Age runs from the due date, or from the transaction date
            when no due date was agreed. A dash means no bills. Scroll sideways to see every
            column.
          </p>
          <div
            role="status"
            className={`rounded border p-3 ${
              year.information_complete
                ? "border-slate-300 bg-white"
                : "border-red-300 bg-red-50 text-red-900"
            }`}
          >
            <p className="font-medium">{year.disclosure_status}</p>
            {year.missing_information.length > 0 && (
              <ul className="mt-1 list-disc pl-5 text-sm">
                {year.missing_information.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            )}
          </div>
          {year.tables.map((table) => (
            <AgeTable key={table.key} table={table} columns={ageing.data?.columns ?? []} />
          ))}
          {year.bill_date_comparison && (
            <section aria-labelledby="comparison" className={`${CARD} max-w-3xl overflow-x-auto`}>
              <h2 id="comparison" className="font-medium">
                Comparison only: counted from the bill date
              </h2>
              <p className="mt-1 text-sm text-amber-900">
                Not for disclosure. Schedule III counts from the due date, or the transaction date
                where none was agreed; the tables above do that. This shows the same bills counted
                from the bill date.
              </p>
              <table aria-labelledby="comparison" className="mt-2 w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-300">
                    <th className={TH}>Age group</th>
                    <th className={`${TH} text-right`}>For disclosure</th>
                    <th className={`${TH} text-right`}>From bill date (comparison)</th>
                  </tr>
                </thead>
                <tbody>
                  {year.bill_date_comparison.map((row) => (
                    <tr key={row.key} className="border-b border-slate-200">
                      <th scope="row" className={`${TD} font-normal`}>
                        {row.label}
                      </th>
                      <td className={NUMBER}>{amountText(row.for_disclosure)}</td>
                      <td className={NUMBER}>{amountText(row.from_bill_date)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
          <section aria-labelledby="outside" className={`${CARD} max-w-2xl`}>
            <h2 id="outside" className="font-medium">
              How the tables relate to all bills
            </h2>
            <dl className="mt-2 grid grid-cols-[1fr_auto] gap-x-4 gap-y-1 text-sm">
              <dt>Total in the tables ({billCount(year.total_in_tables.bills)})</dt>
              <dd className="text-right tabular-nums">
                {formatMoney(year.total_in_tables.amount)}
              </dd>
              <dt>
                Credit balances, kept outside the tables for review (
                {billCount(year.credit_balances_outside_tables.bills)})
              </dt>
              <dd className="text-right tabular-nums">
                {formatMoney(year.credit_balances_outside_tables.amount)}
              </dd>
              <dt className="font-medium">Net of all bills</dt>
              <dd className="text-right font-medium tabular-nums">
                {formatMoney(year.net_of_all_bills)}
              </dd>
            </dl>
          </section>
          <div className="grid gap-4 md:grid-cols-2">
            <Breakdown
              id="sub-classes"
              title="Sub-classification of the amounts in the tables"
              names={SUB_CLASSES}
              cells={year.sub_classification}
            />
            <Breakdown
              id="director"
              title="Director-related amounts in the tables"
              names={DIRECTOR}
              cells={year.director_related}
            />
          </div>
        </>
      )}
    </div>
  );
}
