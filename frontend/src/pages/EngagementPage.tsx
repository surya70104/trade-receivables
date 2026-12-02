// Screen 2: one engagement. Years, book balances, template and upload.
import { useCallback, useEffect, useState } from "react";

import { type Engagement, getEngagement } from "../api";
import { BookBalanceCard } from "../components/BookBalanceCard";
import { ChangeHistoryCard } from "../components/ChangeHistoryCard";
import { BUTTON_PLAIN, ErrorMessage, Loading } from "../components/Messages";
import { UploadCard } from "../components/UploadCard";
import { href } from "../router";

interface Tile {
  title: string;
  about: string;
  href: string;
  download?: boolean;
}

const tiles = (id: string): Tile[] => [
  { title: "View bills", about: "Every uploaded bill, by year and customer.", href: href({ name: "bills", id, year: "current", customer: null, page: 1 }) },
  { title: "Customer summary", about: "Each customer's total bills in one list.", href: href({ name: "customers", id, page: 1 }) },
  { title: "Operational ageing", about: "How old the bills are, from the bill date.", href: href({ name: "operational-ageing", id, year: "current", page: 1 }) },
  { title: "Schedule III ageing", about: "The balance sheet ageing tables, from the due date.", href: href({ name: "schedule-iii", id, year: "current" }) },
  { title: "Exceptions", about: "Bills with problems, and your response to each.", href: href({ name: "exceptions", id, year: null, code: null, page: 1 }) },
  { title: "Total checks", about: "Whether bill totals agree to the book balance.", href: href({ name: "checks", id }) },
  { title: "Confirmations", about: "Balance confirmations sent to customers, and replies.", href: href({ name: "confirmations", id, show: "all", page: 1 }) },
  { title: "Procedure cards", about: "Each audit test done, with its standard and evidence.", href: href({ name: "procedures", id }) },
  { title: "Loss allowance and related parties", about: "Type the loss allowance, related parties and director interest.", href: href({ name: "disclosures", id }) },
  { title: "Working paper", about: "The full paper: sign, review and download the PDF.", href: href({ name: "paper", id }) },
  { title: "Download shared bill data", about: "A read-only copy of all bills, with a fingerprint.", href: `/api/engagements/${id}/shared-bill-data`, download: true },
];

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
          <header className="flex items-center gap-4">
            <span
              aria-hidden="true"
              className="grid size-14 shrink-0 place-items-center rounded-xl bg-green-100 text-2xl font-semibold text-green-800 uppercase"
            >
              {engagement.client_name.charAt(0)}
            </span>
            <div className="min-w-0">
              <h1 className="text-3xl font-semibold tracking-tight break-words">{engagement.client_name}</h1>
              <p className="text-slate-600">Engagement {engagement.reference}</p>
            </div>
          </header>
          {engagement.locked && (
            <p role="status" className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
              <strong>Approved and locked.</strong> Nothing here can be changed until the paper is
              unlocked on the working paper screen.
            </p>
          )}
          <nav aria-label="Saved data" className="space-y-3">
            <h2 className="text-lg font-semibold">Saved data</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {tiles(engagement.id).map((tile) => (
                <a
                  key={tile.title}
                  aria-label={tile.title}
                  className="group rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-green-400 hover:shadow-md"
                  href={tile.href}
                  download={tile.download}
                >
                  <span className="flex items-center justify-between gap-2">
                    <strong className="text-sm">{tile.title}</strong>
                    <span aria-hidden="true" className="text-slate-300 group-hover:text-green-600">
                      →
                    </span>
                  </span>
                  <span className="mt-1 block text-xs text-slate-500">{tile.about}</span>
                </a>
              ))}
            </div>
          </nav>
          <h2 className="text-lg font-semibold">Book balances</h2>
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
          <ChangeHistoryCard
            engagementId={engagement.id}
            version={engagement.periods.map((p) => p.book_balance ?? "").join("|")}
          />
        </>
      )}
    </div>
  );
}
