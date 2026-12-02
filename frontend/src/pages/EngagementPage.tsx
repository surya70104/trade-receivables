// Screen 2: one engagement. Years, book balances, template and upload.
import { useCallback, useEffect, useState } from "react";

import { type Engagement, getEngagement } from "../api";
import { BookBalanceCard } from "../components/BookBalanceCard";
import { ChangeHistoryCard } from "../components/ChangeHistoryCard";
import { BUTTON_PLAIN, CARD, ErrorMessage, Loading } from "../components/Messages";
import { UploadCard } from "../components/UploadCard";
import { href } from "../router";

export function EngagementPage({ id }: { id: string }) {
  const [engagement, setEngagement] = useState<Engagement | null>(null);
  const [error, setError] = useState<unknown>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setEngagement(await getEngagement(id));
    } catch (e) {
      setError(e);
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <a href="#/" className="text-sm text-slate-600 hover:underline">
        ← All engagements
      </a>
      {error !== null && (
        <div className="space-y-3">
          <ErrorMessage error={error} />
          <button type="button" className={BUTTON_PLAIN} onClick={() => void load()}>
            Try again
          </button>
        </div>
      )}
      {error === null && engagement === null && <Loading what="the engagement" />}
      {engagement && (
        <>
          <header>
            <h1 className="text-2xl font-semibold">{engagement.client_name}</h1>
            <p className="text-slate-600">Engagement {engagement.reference}</p>
          </header>
          {engagement.locked && (
            <p role="status" className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900">
              <strong>Approved and locked.</strong> Nothing here can be changed until the paper is
              unlocked on the working paper screen.
            </p>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            {engagement.periods.map((period) => (
              <BookBalanceCard
                key={period.kind}
                engagementId={engagement.id}
                period={period}
                onSaved={setEngagement}
              />
            ))}
          </div>
          <UploadCard engagementId={engagement.id} uploadedFileName={engagement.uploaded_file_name ?? null} />
          <nav aria-label="Saved data" className={`${CARD} space-y-2`}>
            <h2 className="text-lg font-medium">Saved data</h2>
            <div className="flex flex-wrap gap-3">
              <a
                className={BUTTON_PLAIN}
                href={href({
                  name: "bills",
                  id: engagement.id,
                  year: "current",
                  customer: null,
                  page: 1,
                })}
              >
                View bills
              </a>
              <a
                className={BUTTON_PLAIN}
                href={href({ name: "customers", id: engagement.id, page: 1 })}
              >
                Customer summary
              </a>
              <a
                className={BUTTON_PLAIN}
                href={href({
                  name: "operational-ageing",
                  id: engagement.id,
                  year: "current",
                  page: 1,
                })}
              >
                Operational ageing
              </a>
              <a
                className={BUTTON_PLAIN}
                href={href({ name: "schedule-iii", id: engagement.id, year: "current" })}
              >
                Schedule III ageing
              </a>
              <a
                className={BUTTON_PLAIN}
                href={href({
                  name: "exceptions",
                  id: engagement.id,
                  year: null,
                  code: null,
                  page: 1,
                })}
              >
                Exceptions
              </a>
              <a className={BUTTON_PLAIN} href={href({ name: "checks", id: engagement.id })}>
                Total checks
              </a>
              <a
                className={BUTTON_PLAIN}
                href={href({ name: "confirmations", id: engagement.id, show: "all", page: 1 })}
              >
                Confirmations
              </a>
              <a className={BUTTON_PLAIN} href={href({ name: "procedures", id: engagement.id })}>
                Procedure cards
              </a>
              <a className={BUTTON_PLAIN} href={href({ name: "disclosures", id: engagement.id })}>
                Loss allowance and related parties
              </a>
              <a className={BUTTON_PLAIN} href={href({ name: "paper", id: engagement.id })}>
                Working paper
              </a>
              <a
                className={BUTTON_PLAIN}
                href={`/api/engagements/${engagement.id}/shared-bill-data`}
                download
              >
                Download shared bill data
              </a>
            </div>
          </nav>
          <ChangeHistoryCard
            engagementId={engagement.id}
            version={engagement.periods.map((p) => p.book_balance ?? "").join("|")}
          />
        </>
      )}
    </div>
  );
}
