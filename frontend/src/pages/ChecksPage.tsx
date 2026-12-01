// Whether totals agree. The backend does every comparison; this screen only shows it.
import { useState } from "react";

import { type Check, type CheckResult, type Checks, getChecks, getEngagement, getSettings } from "../api";
import { LoadFailed, NUMBER, TD, TH } from "../components/AgeingParts";
import { DifferenceReasons } from "../components/DifferenceReasons";
import { EngagementHeading } from "../components/EngagementHeading";
import { CARD, Loading } from "../components/Messages";
import { ProvisionalBanner } from "../components/ProvisionalBanner";
import { ToleranceCard } from "../components/ToleranceCard";
import { YEAR_NAME, formatDate, formatMoney } from "../format";
import { useLoad } from "../useLoad";

const RESULT: Record<CheckResult, [string, string]> = {
  passed: ["Passed", "bg-green-100 text-green-900"],
  failed: ["Failed", "bg-red-100 text-red-900"],
  not_checked: ["Not checked", "bg-slate-200 text-slate-800"],
};

/** C5 compares numbers of bills; every other check compares money. */
export function figure(check: Check, value: string | null): string {
  if (value === null) return "—";
  return check.code === "C5" ? value : formatMoney(value);
}

const money = (value: string | null) => (value === null ? "—" : formatMoney(value));

function Year({
  engagementId,
  year,
  onSaved,
}: {
  engagementId: string;
  year: Checks["years"][number];
  onSaved: () => void;
}) {
  const headingId = `checks-${year.kind}`;
  const book = year.book_comparison;
  const rows: [string, string][] = [
    ["Book balance entered", book.book_balance === null ? "not entered" : money(book.book_balance)],
    ["Positive bills", money(book.positive_bills)],
    ["Credit bills", money(book.credit_bills)],
    ["Net of all bills", money(book.net_of_all_bills)],
    ["Positive bills minus book balance", money(book.positive_minus_book)],
    ["Net of all bills minus book balance", money(book.net_minus_book)],
  ];
  return (
    <section aria-labelledby={headingId} className="space-y-3">
      <h2 id={headingId} className="text-lg font-medium">
        {YEAR_NAME[year.kind]}, ended {formatDate(year.reporting_date)} ({year.bills}{" "}
        {year.bills === 1 ? "bill" : "bills"})
      </h2>
      <div className={`${CARD} overflow-x-auto p-0`}>
        <table aria-labelledby={headingId} className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-300">
              <th className={TH}>Check</th>
              <th className={TH}>Result</th>
              <th className={`${TH} text-right`}>Compared with</th>
              <th className={`${TH} text-right`}>Found</th>
              <th className={`${TH} text-right`}>Difference</th>
            </tr>
          </thead>
          <tbody>
            {year.checks.map((check) => (
              <tr key={check.code} className="border-b border-slate-200">
                <th scope="row" className={`${TD} min-w-56 font-normal`}>
                  <span className="font-medium">{check.code}</span> {check.title}
                  {check.allowed_difference !== null && (
                    <span className="block text-slate-600">
                      Allowed difference: {formatMoney(check.allowed_difference)}
                    </span>
                  )}
                  {check.note && <span className="block text-slate-600">{check.note}</span>}
                </th>
                <td className={TD}>
                  <span
                    className={`rounded px-2 py-0.5 font-medium whitespace-nowrap ${RESULT[check.result][1]}`}
                  >
                    {RESULT[check.result][0]}
                  </span>
                </td>
                <td className={NUMBER}>{figure(check, check.expected)}</td>
                <td className={NUMBER}>{figure(check, check.found)}</td>
                <td className={NUMBER}>{figure(check, check.difference)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className={`${CARD} max-w-2xl`}>
        <h3 className="font-medium">Book balance comparison</h3>
        <dl className="mt-2 grid grid-cols-[1fr_auto] gap-x-4 gap-y-1 text-sm">
          {rows.map(([label, value]) => (
            <div key={label} className="contents">
              <dt>{label}</dt>
              <dd className="text-right tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
        <DifferenceReasons engagementId={engagementId} year={year} onSaved={onSaved} />
      </div>
    </section>
  );
}

export function ChecksPage({ id }: { id: string }) {
  // Raised after the allowed difference is saved, so the checks are run again.
  const [version, setVersion] = useState(0);
  const engagement = useLoad(id, () => getEngagement(id));
  const settings = useLoad(id, () => getSettings(id));
  const checks = useLoad(`${id} ${version}`, () => getChecks(id));

  if (engagement.error !== null) {
    return <LoadFailed error={engagement.error} onRetry={engagement.retry} />;
  }
  if (!engagement.data) return <Loading what="the engagement" />;

  return (
    <div className="space-y-5">
      <EngagementHeading engagement={engagement.data} title="Total checks" />
      <ProvisionalBanner what="These checks are test rules." />
      {checks.error !== null && <LoadFailed error={checks.error} onRetry={checks.retry} />}
      {!checks.data && checks.error === null && <Loading what="the checks" />}
      {checks.data && (
        <>
          <p className="text-sm text-slate-600">{checks.data.note}</p>
          {checks.data.years.map((year) => (
            <Year
              key={year.kind}
              engagementId={id}
              year={year}
              onSaved={() => setVersion((n) => n + 1)}
            />
          ))}
        </>
      )}
      {settings.error !== null && <LoadFailed error={settings.error} onRetry={settings.retry} />}
      {settings.data && (
        <ToleranceCard
          engagementId={id}
          settings={settings.data}
          onSaved={() => setVersion((n) => n + 1)}
        />
      )}
    </div>
  );
}
