// The reason for a difference between the positive bills and the book balance.
import { type FormEvent, useState } from "react";

import { ApiError, type Checks, type DifferenceReason, addDifferenceReason } from "../api";
import { formatMoney } from "../format";
import { useAction } from "../useAction";
import { TextField } from "./Fields";
import { formatTime } from "./FlagCard";
import { BUTTON_PLAIN, ErrorMessage } from "./Messages";

function Reason({ reason }: { reason: DifferenceReason }) {
  return (
    <>
      <p className="whitespace-pre-wrap break-words">{reason.reason}</p>
      <p className="text-xs text-slate-500">
        For a difference of {formatMoney(reason.difference)}. {reason.recorded_by} (identity not
        checked), {formatTime(reason.recorded_at)}
      </p>
    </>
  );
}

export function DifferenceReasons({
  engagementId,
  year,
  onSaved,
}: {
  engagementId: string;
  year: Checks["years"][number];
  onSaved: () => void;
}) {
  const book = year.book_comparison;
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const action = useAction();
  const reasons = book.reasons ?? [];
  const current = reasons.find((r) => r.applies);
  const earlier = reasons.filter((r) => !r.applies);
  const differs =
    book.positive_minus_book !== null && !/^-?0(\.0+)?$/.test(book.positive_minus_book);
  if (!differs && reasons.length === 0) return null;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void action.run(async () => {
      if (!text.trim() || !name.trim() || book.book_balance === null) {
        throw new ApiError("Write the reason and type your name.", null);
      }
      await addDifferenceReason(engagementId, year.kind, {
        // The amounts on screen: the backend refuses if they have changed.
        book_amount: book.book_balance,
        positive_bills: book.positive_bills,
        reason: text.trim(),
        recorded_by: name.trim(),
      });
      setText("");
      onSaved();
    });
  };

  const prefix = `reason-${year.kind}`;
  return (
    <div className="mt-3 space-y-2 border-t pt-3 text-sm">
      <h4 className="font-medium">Reason for the difference</h4>
      {differs &&
        (current ? (
          <div className="rounded bg-slate-50 p-2">
            <Reason reason={current} />
          </div>
        ) : (
          <p className="text-red-800">No reason is recorded for this difference.</p>
        ))}
      {differs && (
        <form onSubmit={submit} className="space-y-2">
          <p className="text-slate-600">
            A reason does not change the check result. It cannot be edited or deleted.
          </p>
          <TextField
            id={`${prefix}-text`}
            label={current ? "New reason" : "Reason"}
            rows={2}
            max={2000}
            value={text}
            onChange={setText}
          />
          <TextField
            id={`${prefix}-name`}
            label="Your name (typed, not checked)"
            max={100}
            value={name}
            onChange={setName}
          />
          <button type="submit" className={BUTTON_PLAIN} disabled={action.busy}>
            {action.busy ? "Saving…" : "Save reason"}
          </button>
          <ErrorMessage error={action.error} />
        </form>
      )}
      {earlier.length > 0 && (
        <details>
          <summary>Earlier reasons that no longer apply ({earlier.length})</summary>
          <ul className="mt-1 space-y-2">
            {earlier.map((reason, index) => (
              <li key={index}>
                <Reason reason={reason} />
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}
