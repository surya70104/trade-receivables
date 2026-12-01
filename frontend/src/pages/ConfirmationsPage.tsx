// SA 505 confirmation tracking for the current year's customers. Nothing is sent from here.
import { useState } from "react";

import { type ConfirmationPage, type ConfirmationShow, getEngagement, listConfirmations } from "../api";
import { LoadFailed } from "../components/AgeingParts";
import { ConfirmationCard } from "../components/ConfirmationCard";
import { EngagementHeading } from "../components/EngagementHeading";
import { CARD, INPUT, Loading, Success } from "../components/Messages";
import { Pager } from "../components/Pager";
import { ProvisionalBanner } from "../components/ProvisionalBanner";
import { formatDate, formatMoney } from "../format";
import { type Route, href } from "../router";
import { useLoad } from "../useLoad";

type View = Extract<Route, { name: "confirmations" }>;

function Summary({ page }: { page: ConfirmationPage }) {
  const { summary } = page;
  return (
    <section aria-label="Confirmation summary" className={`${CARD} space-y-1 text-sm`}>
      <p>
        Balances at {formatDate(page.reporting_date)} · customers: {summary.customers} · chosen:{" "}
        {summary.chosen} · chosen and still needing work: {summary.needs_work}
      </p>
      <p>
        Chosen customers make up {formatMoney(summary.chosen_positive_net)} of{" "}
        {formatMoney(summary.positive_net_total)} in positive customer balances
        {summary.chosen_percent === null ? "" : ` (${summary.chosen_percent}%)`}. Chosen does not
        mean confirmed.
      </p>
    </section>
  );
}

export function ConfirmationsPage({ view }: { view: View }) {
  const engagement = useLoad(view.id, () => getEngagement(view.id));
  const key = JSON.stringify([view.id, view.show, view.page]);
  const loaded = useLoad(key, () => listConfirmations(view.id, view.show, view.page));
  // After a save the list is read again without clearing the screen. Both are tied to the
  // view they belong to, so neither can appear under another filter or page.
  const [fresh, setFresh] = useState<{ key: string; data: ConfirmationPage } | null>(null);
  const [message, setMessage] = useState<{ key: string; text: string } | null>(null);

  if (engagement.error !== null) {
    return <LoadFailed error={engagement.error} onRetry={engagement.retry} />;
  }
  if (!engagement.data) return <Loading what="the engagement" />;

  const data = loaded.data ? (fresh?.key === key ? fresh.data : loaded.data) : null;

  const saved = async (text: string) => {
    setMessage({ key, text });
    try {
      setFresh({ key, data: await listConfirmations(view.id, view.show, view.page) });
    } catch {
      // Never leave out-of-date figures up: load from the start, which shows any error.
      setFresh(null);
      loaded.retry();
    }
  };

  return (
    <div className="space-y-4">
      <EngagementHeading engagement={engagement.data} title="Confirmations (SA 505)" />
      <ProvisionalBanner what="The statuses and steps are test choices based on SA 505." />
      <p className="text-sm text-slate-600">
        This screen records what you did. It does not send anything. It records positive requests (a
        reply in every case) and negative requests (a reply only if the customer disagrees). It changes no amount,
        ageing, flag or check. Entries cannot be edited or deleted. No name is recorded, because
        there is no sign-in.
      </p>
      <div className="max-w-xs">
        <label htmlFor="confirmation-show" className="block text-sm">
          Show
        </label>
        <select
          id="confirmation-show"
          className={INPUT}
          value={view.show}
          onChange={(e) => {
            setFresh(null);
            setMessage(null);
            window.location.hash = href({
              ...view,
              page: 1,
              show: e.target.value as ConfirmationShow,
            });
          }}
        >
          <option value="all">All customers</option>
          <option value="selected">Chosen customers</option>
          <option value="needs_work">Chosen, still needing work</option>
        </select>
      </div>
      {loaded.error !== null && <LoadFailed error={loaded.error} onRetry={loaded.retry} />}
      {!data && loaded.error === null && <Loading what="confirmations" />}
      {message?.key === key && <Success>{message.text}</Success>}
      {data && (
        <>
          <Summary page={data} />
          {data.total === 0 && (
            <p>
              {data.summary.customers === 0
                ? "There are no current-year bills yet."
                : "No customers for this choice."}
            </p>
          )}
          <div className="space-y-3">
            {data.customers.map((customer) => (
              <ConfirmationCard
                key={`${key} ${customer.party_code}`}
                engagementId={view.id}
                customer={customer}
                onSaved={saved}
              />
            ))}
          </div>
          <Pager
            page={view.page}
            total={data.total}
            what="customers"
            linkTo={(page) => href({ ...view, page })}
          />
        </>
      )}
    </div>
  );
}
