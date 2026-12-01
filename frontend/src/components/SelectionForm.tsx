// Why a customer is being confirmed, and how it was picked.
import { type FormEvent, useState } from "react";

import { ApiError, type SelectionInput } from "../api";
import { useAction } from "../useAction";
import { TextField } from "./Fields";
import { BUTTON_PLAIN, ErrorMessage } from "./Messages";

export function SelectionForm({
  prefix,
  button,
  onSave,
  onCancel,
}: {
  prefix: string;
  button: string;
  onSave: (selection: SelectionInput) => Promise<void>;
  onCancel?: () => void;
}) {
  const [reason, setReason] = useState("");
  const [method, setMethod] = useState("");
  const action = useAction();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void action.run(async () => {
      if (!reason.trim() || !method.trim()) {
        throw new ApiError("Say why this customer was chosen and how.", null);
      }
      await onSave({ selection_reason: reason.trim(), selection_method: method.trim() });
    });
  };
  return (
    <form onSubmit={submit} className="max-w-2xl space-y-2">
      <TextField
        id={`${prefix}-reason`}
        label="Why this customer was chosen"
        rows={2}
        max={2000}
        value={reason}
        onChange={setReason}
      />
      <TextField
        id={`${prefix}-method`}
        label="Selection method (how it was picked)"
        max={200}
        value={method}
        onChange={setMethod}
      />
      <p className="text-xs text-slate-500">This cannot be edited or deleted.</p>
      <div className="flex gap-2">
        <button type="submit" className={BUTTON_PLAIN} disabled={action.busy}>
          {action.busy ? "Saving…" : button}
        </button>
        {onCancel && (
          <button type="button" className={BUTTON_PLAIN} onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
      <ErrorMessage error={action.error} />
    </form>
  );
}
