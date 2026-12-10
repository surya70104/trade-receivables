// One flag on one bill, with its response. A response is a note and a status; it never removes
// the flag or changes a figure.
import { type FormEvent, useState } from "react";

import {
  ApiError,
  type Flag,
  type ResponseStatus,
  type SavedResponse,
  addResponse,
  getResponses,
} from "../api";
import { YEAR_NAME, formatDate, formatMoney } from "../format";
import { href } from "../router";
import { useAction } from "../useAction";
import { BUTTON, BUTTON_PLAIN, CARD, ErrorMessage, INPUT, Success } from "./Messages";

export const STATUS_TEXT: Record<ResponseStatus, string> = {
  follow_up: "Follow-up needed",
  reviewed: "Reviewed",
};

export function formatTime(value: string): string {
  const time = new Date(value);
  return Number.isNaN(time.getTime())
    ? value
    : time.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
}

function Badge({ response }: { response: SavedResponse | null }) {
  const colour = !response
    ? "bg-slate-200 text-slate-800"
    : response.status === "reviewed"
      ? "font-semibold text-green-700"
      : "font-semibold text-amber-700";
  return (
    <span className={`rounded px-2 py-0.5 text-sm font-medium ${colour}`}>
      {response ? STATUS_TEXT[response.status] : "No response"}
    </span>
  );
}

function Entry({ response }: { response: SavedResponse }) {
  return (
    <>
      <p className="whitespace-pre-wrap break-words">{response.note}</p>
      <p className="text-xs text-slate-500">
        {STATUS_TEXT[response.status]}, saved {formatTime(response.created_at)}
      </p>
    </>
  );
}

export function FlagCard({ engagementId, flag }: { engagementId: string; flag: Flag }) {
  const [current, setCurrent] = useState(flag.response);
  const [count, setCount] = useState(flag.response_count);
  const [history, setHistory] = useState<SavedResponse[] | null>(null);
  const [writing, setWriting] = useState(false);
  const [status, setStatus] = useState<ResponseStatus | "">("");
  const [note, setNote] = useState("");
  const [saved, setSaved] = useState(false);
  const saving = useAction();
  const reading = useAction();
  const key = `${flag.bill_id}-${flag.code}`;
  const headingId = `flag-${key}`;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setSaved(false);
    const ok = await saving.run(async () => {
      // Never chosen for the auditor: both must be given.
      if (!status || !note.trim()) {
        throw new ApiError("Choose a response and write a note.", null);
      }
      const result = await addResponse(engagementId, {
        bill_id: flag.bill_id,
        code: flag.code,
        status,
        note: note.trim(),
      });
      setCurrent(result.responses[0] ?? null);
      setCount(result.responses.length);
      if (history) setHistory(result.responses);
    });
    if (ok) {
      setSaved(true);
      setWriting(false);
      setStatus("");
      setNote("");
    }
  };

  const showHistory = () =>
    void reading.run(async () => {
      const result = await getResponses(engagementId, flag.bill_id, flag.code);
      setHistory(result.responses);
    });

  return (
    <article className={`${CARD} space-y-2`} aria-labelledby={headingId}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 id={headingId} className="font-medium">
          {flag.code} {flag.title}: {flag.party_code}
          {flag.bill_number ? `, bill ${flag.bill_number}` : ""}
        </h2>
        <span className="flex gap-2">
          {flag.severity === "information" && (
            <span className="rounded border border-sky-300 bg-sky-50 px-2 py-0.5 text-sm text-sky-900">
              Information
            </span>
          )}
          <Badge response={current} />
        </span>
      </div>
      <p>{flag.message}</p>
      <p className="text-sm text-slate-600">
        {YEAR_NAME[flag.period]} · {flag.party_name ?? "name not in customer list"} · ledger{" "}
        {flag.ledger ?? "not given"} · bill date{" "}
        {flag.bill_date ? formatDate(flag.bill_date) : "blank"} · {formatMoney(flag.amount)} ·{" "}
        <a
          className="underline"
          href={href({
            name: "bills",
            id: engagementId,
            year: flag.period,
            customer: flag.party_code,
            page: 1,
          })}
        >
          see this customer's bills
        </a>
      </p>
      {current && (
        <div className="rounded bg-slate-50 p-2 text-sm">
          <Entry response={current} />
        </div>
      )}
      <div className="flex flex-wrap gap-2">
        {!writing && (
          <button
            type="button"
            className={BUTTON_PLAIN}
            onClick={() => {
              setWriting(true);
              setSaved(false);
            }}
          >
            {current ? "Change response" : "Add response"}
          </button>
        )}
        {count > 1 && !history && (
          <button type="button" className={BUTTON_PLAIN} disabled={reading.busy} onClick={showHistory}>
            Show history ({count})
          </button>
        )}
        {history && (
          <button type="button" className={BUTTON_PLAIN} onClick={() => setHistory(null)}>
            Hide history
          </button>
        )}
      </div>
      <ErrorMessage error={reading.error} />
      {writing && (
        <form onSubmit={(e) => void submit(e)} className="space-y-2">
          <div>
            <label htmlFor={`status-${key}`} className="block text-sm">
              Your response
            </label>
            <select
              id={`status-${key}`}
              className={`${INPUT} max-w-xs`}
              value={status}
              onChange={(e) => setStatus(e.target.value as ResponseStatus | "")}
            >
              <option value="">Choose…</option>
              <option value="follow_up">{STATUS_TEXT.follow_up}</option>
              <option value="reviewed">{STATUS_TEXT.reviewed}</option>
            </select>
          </div>
          <div>
            <label htmlFor={`note-${key}`} className="block text-sm">
              Note
            </label>
            <textarea
              id={`note-${key}`}
              className={INPUT}
              rows={3}
              maxLength={2000}
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />
          </div>
          <div className="flex gap-2">
            <button type="submit" className={BUTTON} disabled={saving.busy}>
              {saving.busy ? "Saving…" : "Save response"}
            </button>
            <button type="button" className={BUTTON_PLAIN} onClick={() => setWriting(false)}>
              Cancel
            </button>
          </div>
          <ErrorMessage error={saving.error} />
        </form>
      )}
      {saved && <Success>Response saved.</Success>}
      {history && (
        <ol aria-label="Response history, newest first" className="space-y-2 border-t pt-2 text-sm">
          {history.map((response, index) => (
            <li key={index}>
              <Entry response={response} />
            </li>
          ))}
        </ol>
      )}
    </article>
  );
}
