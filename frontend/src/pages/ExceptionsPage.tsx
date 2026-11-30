// The flags raised on the bills, and the auditor's responses to them.
import { type PeriodKind, getEngagement, listFlags } from "../api";
import { LoadFailed } from "../components/AgeingParts";
import { EngagementHeading } from "../components/EngagementHeading";
import { FlagCard } from "../components/FlagCard";
import { INPUT, Loading } from "../components/Messages";
import { Pager } from "../components/Pager";
import { ProvisionalBanner } from "../components/ProvisionalBanner";
import { YEAR_NAME } from "../format";
import { type Route, href } from "../router";
import { useLoad } from "../useLoad";

type View = Extract<Route, { name: "exceptions" }>;

export const FLAG_TYPES: [string, string][] = [
  ["E01", "Undated"],
  ["E02", "Unclassified customer"],
  ["E03", "Credit balance"],
  ["E04", "Duplicate bill number"],
  ["E05", "Date problem"],
  ["E06", "Over 3 years old by bill date"],
  ["E07", "Audit field missing or conflicting"],
  ["E08", "No due date"],
];

export function ExceptionsPage({ view }: { view: View }) {
  const engagement = useLoad(view.id, () => getEngagement(view.id));
  const key = JSON.stringify([view.id, view.year, view.code, view.page]);
  const flags = useLoad(key, () => listFlags(view.id, view.year, view.code, view.page));

  if (engagement.error !== null) {
    return <LoadFailed error={engagement.error} onRetry={engagement.retry} />;
  }
  if (!engagement.data) return <Loading what="the engagement" />;

  const go = (changes: Partial<View>) => {
    window.location.hash = href({ ...view, page: 1, ...changes });
  };

  return (
    <div className="space-y-4">
      <EngagementHeading engagement={engagement.data} title="Exceptions" />
      <ProvisionalBanner what="These flags are test rules. A flag does not by itself mean there is an error." />
      <p className="text-sm text-slate-600">
        A response records your note. It does not remove the flag or change any amount, check or
        Schedule III result. Earlier responses are kept. No name is recorded, because there is no
        sign-in yet.
      </p>
      <div className="flex flex-wrap gap-4">
        <div>
          <label htmlFor="flag-year" className="block text-sm">
            Year
          </label>
          <select
            id="flag-year"
            className={INPUT}
            value={view.year ?? ""}
            onChange={(e) => go({ year: (e.target.value || null) as PeriodKind | null })}
          >
            <option value="">All years</option>
            {engagement.data.periods.map((p) => (
              <option key={p.kind} value={p.kind}>
                {YEAR_NAME[p.kind]}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="flag-type" className="block text-sm">
            Type of flag
          </label>
          <select
            id="flag-type"
            className={INPUT}
            value={view.code ?? ""}
            onChange={(e) => go({ code: e.target.value || null })}
          >
            <option value="">All types</option>
            {FLAG_TYPES.map(([code, title]) => (
              <option key={code} value={code}>
                {code} {title}
                {flags.data ? ` (${flags.data.counts[code] ?? 0})` : ""}
              </option>
            ))}
          </select>
        </div>
      </div>
      {flags.error !== null && <LoadFailed error={flags.error} onRetry={flags.retry} />}
      {!flags.data && flags.error === null && <Loading what="exceptions" />}
      {flags.data && (
        <>
          {flags.data.total === 0 && (
            <p>
              No flags for this choice. This does not show that the data is correct or complete.
            </p>
          )}
          <div className="space-y-3">
            {flags.data.exceptions.map((flag) => (
              <FlagCard
                key={`${key} ${flag.bill_id} ${flag.code}`}
                engagementId={view.id}
                flag={flag}
              />
            ))}
          </div>
          <Pager
            page={view.page}
            total={flags.data.total}
            what="flags"
            linkTo={(page) => href({ ...view, page })}
          />
        </>
      )}
    </div>
  );
}
