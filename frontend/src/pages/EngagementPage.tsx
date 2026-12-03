// Screen 2: one engagement. Years, book balances, template and upload.
import { useCallback, useEffect, useState } from "react";

import { AUDIT_TYPE_NAME, type Engagement, getEngagement } from "../api";
import { BookBalanceCard } from "../components/BookBalanceCard";
import { ChangeHistoryCard } from "../components/ChangeHistoryCard";
import { BUTTON_PLAIN, ErrorMessage, Loading } from "../components/Messages";
import { UploadCard } from "../components/UploadCard";
import { YEAR_NAME, formatDate } from "../format";
import { href } from "../router";

const ICON: Record<string, string> = {
  "View bills": "M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z M14 3v5h5 M9 13h6 M9 17h6",
  "Customer summary": "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2 M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M22 21v-2a4 4 0 0 0-3-3.9 M16 3.1a4 4 0 0 1 0 7.8",
  "Operational ageing": "M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M12 6v6l4 2",
  "Schedule III ageing": "M8 2v4 M16 2v4 M3 10h18 M5 4h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z",
  "Exceptions": "M12 9v4 M12 17h.01 M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z",
  "Total checks": "M9 12l2 2 4-4 M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20",
  "Confirmations": "M4 4h16a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2z M22 6l-10 7L2 6",
  "Procedure cards": "M9 2h6a1 1 0 0 1 1 1v2a1 1 0 0 1-1 1H9a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1z M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2",
  "Loss allowance and related parties": "M19 5 5 19 M6.5 9a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z M17.5 20a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z",
  "Working paper": "M4 19.5A2.5 2.5 0 0 1 6.5 17H20 M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z",
  "Download shared bill data": "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4 M7 10l5 5 5-5 M12 15V3",
};
const TONES = [
  "bg-green-100 text-green-700",
  "bg-sky-100 text-sky-700",
  "bg-amber-100 text-amber-700",
  "bg-violet-100 text-violet-700",
  "bg-rose-100 text-rose-700",
  "bg-teal-100 text-teal-700",
];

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
          <header className="flex flex-wrap items-center gap-4 rounded-2xl bg-slate-900 p-6 text-white shadow-md">
            <span
              aria-hidden="true"
              className="grid size-16 shrink-0 place-items-center rounded-xl bg-green-300 text-3xl font-bold text-green-950 uppercase"
            >
              {engagement.client_name.charAt(0)}
            </span>
            <div className="min-w-0 flex-1">
              <h1 className="text-3xl font-semibold tracking-tight break-words">{engagement.client_name}</h1>
              <p className="text-slate-300">
                Engagement {engagement.reference}
                {engagement.audit_type && ` · ${AUDIT_TYPE_NAME[engagement.audit_type]}`}
              </p>
              {engagement.client_address && (
                <p className="text-sm text-slate-400">{engagement.client_address}</p>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              {engagement.periods.map((period) => (
                <span key={period.kind} className="rounded-full bg-slate-800 px-3 py-1 text-sm text-slate-200">
                  {YEAR_NAME[period.kind]}: ended {formatDate(period.reporting_date)}
                </span>
              ))}
            </div>
          </header>
          {engagement.locked && (
            <p role="status" className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
              <strong>Approved and locked.</strong> Nothing here can be changed until the paper is
              unlocked on the working paper screen.
            </p>
          )}
          <nav aria-label="Saved data" className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 2xl:grid-cols-4">
              {tiles(engagement.id).map((tile, index) => (
                <a
                  key={tile.title}
                  aria-label={tile.title}
                  className="group flex items-start gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-green-400 hover:shadow-md"
                  href={tile.href}
                  download={tile.download}
                >
                  <span
                    aria-hidden="true"
                    className={`grid size-11 shrink-0 place-items-center rounded-lg ${TONES[index % TONES.length]}`}
                  >
                    <svg
                      viewBox="0 0 24 24"
                      className="size-6"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.8"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <path d={ICON[tile.title] ?? ""} />
                    </svg>
                  </span>
                  <span className="min-w-0">
                    <strong className="block text-base">{tile.title}</strong>
                    <span className="mt-0.5 block text-sm text-slate-600">{tile.about}</span>
                  </span>
                </a>
              ))}
            </div>
          </nav>
          <h2 className="text-xl font-semibold">Book balances</h2>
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
