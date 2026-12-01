// The flags raised on the bills, and the auditor's responses to them.
import { type OtherFlag, type PeriodKind, getEngagement, listFlags } from "../api";
import { LoadFailed } from "../components/AgeingParts";
import { EngagementHeading } from "../components/EngagementHeading";
import { FlagCard } from "../components/FlagCard";
import { CARD, INPUT, Loading } from "../components/Messages";
import { Pager } from "../components/Pager";
import { ProvisionalBanner } from "../components/ProvisionalBanner";
import { YEAR_NAME, formatMoney } from "../format";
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
  ["E09", "Book-to-bill mismatch"],
  ["E10", "Unexplained confirmation difference"],
];

/** Exceptions that are not about one bill. They are cleared where they arise. */
function OtherFlags({ id, flags }: { id: string; flags: OtherFlag[] }) {
  if (flags.length === 0) return null;
  return (
    <section aria-labelledby="other-flags" className="space-y-3">
      <h2 id="other-flags" className="text-lg font-medium">
        Other exceptions (not about one bill)
      </h2>
      <ul className="space-y-3">
        {flags.map((flag) => (
          <li key={`${flag.code} ${flag.period} ${flag.party_code}`} className={CARD}>
            <p className="font-medium">
              {flag.code} {flag.title}
              {flag.party_code ? `: ${flag.party_code}` : ""}
            </p>
            <p>{flag.message}</p>
            <p className="text-sm text-slate-600">
              {YEAR_NAME[flag.period]} · difference {formatMoney(flag.difference)} ·{" "}
              <a
                className="underline"
                href={href(
                  flag.code === "E09"
                    ? { name: "checks", id }
                    : { name: "confirmations", id, show: "needs_work", page: 1 },
                )}
              >
                {flag.code === "E09" ? "open total checks" : "open confirmations"}
              </a>
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}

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
        sign-in.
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
          <OtherFlags id={view.id} flags={flags.data.other_exceptions ?? []} />
          {flags.data.total === 0 && (flags.data.other_exceptions ?? []).length === 0 && (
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
