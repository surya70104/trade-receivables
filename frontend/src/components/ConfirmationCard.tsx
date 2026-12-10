// One customer on the confirmation list: where it stands, what SA 505 still asks for, and the
// next step. The backend decides which steps fit; this screen only offers those.
import { type FormEvent, useState } from "react";

import {
  ApiError,
  type ConfirmationAction,
  type ConfirmationCustomer,
  type ConfirmationStatus,
  type NewEntry,
  type RequestType,
  type SavedEntry,
  type SelectionInput,
  addSelection,
  chooseCustomer,
  recordStep,
} from "../api";
import { formatDate, formatMoney } from "../format";
import { href } from "../router";
import { useAction } from "../useAction";
import { formatTime } from "./FlagCard";
import { BUTTON, BUTTON_PLAIN, CARD, ErrorMessage, INPUT } from "./Messages";
import { SelectionForm } from "./SelectionForm";

const GREY = "bg-slate-200 text-slate-800";
const GREEN = "font-semibold text-green-700";
const AMBER = "font-semibold text-amber-700";
const RED = "font-semibold text-red-700";

export const CONFIRMATION_STATUS: Record<ConfirmationStatus, [string, string]> = {
  selected: ["Chosen, not sent", GREY],
  withdrawn: ["Removed from the list", GREY],
  waiting: ["Sent, waiting", AMBER],
  no_response: ["No reply", AMBER],
  check_reply: ["Check the reply", AMBER],
  agrees: ["Reply agrees", GREEN],
  difference: ["Different amount", RED],
  difference_explained: ["Difference, not a misstatement", GREEN],
  misstatement: ["Misstatement found", RED],
  unreliable: ["Reply not reliable", RED],
  refused: ["Management refused", RED],
  alternative_done: ["Other checks done", GREEN],
  alternative_insufficient: ["More evidence needed", AMBER],
  undelivered: ["Returned undelivered", AMBER],
  // Silence after a negative request confirms nothing.
  no_disagreement: ["No disagreement received (not a confirmation)", GREY],
};

interface Step {
  choose: string;
  done: string;
  note: string;
  hint?: string;
}

export const STEPS: Record<ConfirmationAction, Step> = {
  sent: {
    choose: "I sent the request",
    done: "Request sent",
    note: "What you sent, to whom and how",
    hint: "The app does not send anything. Do not type private contact details.",
  },
  follow_up: {
    choose: "I sent a follow-up",
    done: "Follow-up sent",
    note: "What you sent again, and how",
  },
  reply: {
    choose: "The customer replied",
    done: "Reply received",
    note: "How the reply came and what it said",
    hint:
      "A spoken answer is not a confirmation: ask for a written reply (SA 505 A15). Email and " +
      "fax replies carry extra risk (A12).",
  },
  reliability: {
    choose: "I checked whether the reply is reliable",
    done: "Reliability checked",
    note: "What you did to check the reply",
  },
  no_reply: {
    choose: "There is no reply",
    done: "No reply",
    note: "What happened",
    hint: "This includes an incomplete reply and a request returned undelivered.",
  },
  investigated: {
    choose: "I investigated the difference",
    done: "Difference investigated",
    note: "What you checked and why you decided this",
    hint: "Some differences come from timing, measurement or clerical errors (SA 505 A22).",
  },
  alternative: {
    choose: "I did other checks",
    done: "Other checks",
    note: "What you checked and found",
    hint:
      "For receivables, examples are specific later cash receipts, shipping documents and sales " +
      "near the year-end (SA 505 A18).",
  },
  refused: {
    choose: "Management refused to let me send it",
    done: "Management refused",
    note: "Management's reasons, your evidence about them, and the effect on risk and other work",
  },
  undelivered: {
    choose: "The request came back undelivered",
    done: "Returned undelivered",
    note: "How you know it was not delivered",
    hint: "This counts as a non-response: other checks are needed (SA 505 6(d) and 12).",
  },
  withdrawn: {
    choose: "Remove from the list",
    done: "Removed from the list",
    note: "Why you are removing it",
  },
};

export const OUTCOME_TEXT: Record<string, string> = {
  reliable: "Reliable",
  unreliable: "Not reliable",
  not_misstatement: "Not a misstatement",
  misstatement: "A misstatement",
  sufficient: "They gave enough evidence",
  not_sufficient: "They did not give enough evidence",
  reasonable: "The refusal is reasonable",
  unreasonable: "The refusal is unreasonable",
};

const OUTCOMES: Partial<Record<ConfirmationAction, [string, string[]]>> = {
  reliability: ["Is the reply reliable?", ["reliable", "unreliable"]],
  investigated: ["What does the difference show?", ["not_misstatement", "misstatement"]],
  alternative: ["Did these checks give enough evidence?", ["sufficient", "not_sufficient"]],
  refused: ["Is the refusal reasonable?", ["reasonable", "unreasonable"]],
};

const yesNo = (value: string) => (value === "" ? undefined : value === "yes");

/** The four conditions of SA 505 paragraph 15, (a) to (d). */
export const NEGATIVE_CONDITIONS = [
  [
    "low_risk_and_controls",
    "The risk is assessed as low, with enough evidence that the relevant controls work.",
  ],
  ["many_small_similar", "There are many small, similar balances or items."],
  ["low_exception_rate", "A very low rate of disagreements is expected."],
  [
    "no_reason_to_disregard",
    "I know of no reason why recipients would ignore these requests.",
  ],
] as const;

interface Form {
  action: ConfirmationAction | "";
  date: string;
  note: string;
  outcome: string;
  amount: string;
  direct: string;
  necessary: string;
  control: boolean;
  requestType: string;
  only: string;
  conditions: string[];
}

const EMPTY: Form = {
  action: "",
  date: "",
  note: "",
  outcome: "",
  amount: "",
  direct: "",
  necessary: "",
  control: false,
  requestType: "",
  only: "",
  conditions: [],
};

/** Only the fields this step takes are sent. Nothing is chosen for the auditor. */
export function toEntry(form: Form): NewEntry {
  const { action } = form;
  if (!action) throw new ApiError("Choose what happened.", null);
  const entry: NewEntry = { action, happened_on: form.date, note: form.note.trim() };
  const missing: string[] = [];
  if (!form.date) missing.push("the date");
  if (!entry.note) missing.push("a note");
  if (OUTCOMES[action]) {
    if (!form.outcome) missing.push("the result");
    entry.outcome = form.outcome;
  }
  if (action === "reply") {
    if (!form.amount.trim()) missing.push("the balance the customer gave");
    if (!form.direct) missing.push("how the reply reached you");
    entry.amount = form.amount.trim();
    entry.direct = yesNo(form.direct);
  }
  const negative = action === "sent" && form.requestType === "negative";
  if (action === "sent") {
    if (!form.requestType) missing.push("the type of request");
    else entry.request_type = form.requestType as RequestType;
  }
  if (negative) {
    if (!form.only) missing.push("whether it is the only substantive procedure");
    else entry.only_substantive = form.only === "yes";
    if (form.only === "yes") {
      if (form.conditions.length < NEGATIVE_CONDITIONS.length) {
        missing.push("all four conditions (otherwise it cannot be the only procedure)");
      }
      for (const [name] of NEGATIVE_CONDITIONS) entry[name] = form.conditions.includes(name);
    }
  }
  if ((action === "sent" && !negative) || action === "refused") {
    if (!form.necessary) missing.push("whether a reply is necessary");
    entry.reply_necessary = yesNo(form.necessary);
  }
  if (action === "sent" || action === "follow_up") {
    if (!form.control) missing.push("the control tick box");
    entry.control_confirmed = form.control;
  }
  if (missing.length) throw new ApiError(`Still needed: ${missing.join(", ")}.`, null);
  return entry;
}

function Choice({
  id,
  label,
  value,
  options,
  onChange,
}: {
  id: string;
  label: string;
  value: string;
  options: [string, string][];
  onChange: (value: string) => void;
}) {
  return (
    <div>
      <label htmlFor={id} className="block text-sm">
        {label}
      </label>
      <select id={id} className={INPUT} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Choose…</option>
        {options.map(([option, text]) => (
          <option key={option} value={option}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}

function Entry({ entry }: { entry: SavedEntry }) {
  return (
    <>
      <p>
        <span className="font-medium">{STEPS[entry.action].done}</span> on{" "}
        {formatDate(entry.happened_on)}
        {entry.amount !== null && `: customer gave ${formatMoney(entry.amount)}`}
        {entry.direct !== null &&
          (entry.direct ? ", in writing straight to the auditor" : ", not straight to the auditor")}
        {entry.outcome !== null && `: ${OUTCOME_TEXT[entry.outcome] ?? entry.outcome}`}
        {entry.reply_necessary === true && " (a positive reply is necessary)"}
        {entry.request_type && `, ${entry.request_type} request`}
        {entry.only_substantive === true &&
          ", the only substantive procedure (four conditions recorded)"}
        {entry.only_substantive === false && ", not the only substantive procedure"}
      </p>
      <p className="whitespace-pre-wrap break-words">{entry.note}</p>
      <p className="text-xs text-slate-500">Recorded {formatTime(entry.recorded_at)}</p>
    </>
  );
}

export function ConfirmationCard({
  engagementId,
  customer,
  onSaved,
}: {
  engagementId: string;
  customer: ConfirmationCustomer;
  onSaved: (message: string) => Promise<void>;
}) {
  const [writing, setWriting] = useState(false);
  const [choosing, setChoosing] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [form, setForm] = useState<Form>(EMPTY);
  const action = useAction();
  const { confirmation } = customer;
  const code = customer.party_code;
  const key = encodeURIComponent(code);
  const headingId = `confirmation-${key}`;
  const set = (changes: Partial<Form>) => setForm((old) => ({ ...old, ...changes }));
  const step = form.action ? STEPS[form.action] : null;
  const outcome = form.action ? OUTCOMES[form.action] : undefined;

  const choose = async (selection: SelectionInput) => {
    await chooseCustomer(engagementId, code, selection);
    setChoosing(false);
    await onSaved(`${code} added to the confirmation list.`);
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!confirmation) return;
    void action.run(async () => {
      await recordStep(engagementId, confirmation.id, toEntry(form));
      setForm(EMPTY);
      setWriting(false);
      await onSaved(`Step saved for ${code}.`);
    });
  };

  return (
    <article className={`${CARD} space-y-2`} aria-labelledby={headingId}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 id={headingId} className="font-medium">
          {code}: {customer.party_name ?? "name not in customer list"}
        </h2>
        <span
          className={`rounded px-2 py-0.5 text-sm font-medium ${
            confirmation ? CONFIRMATION_STATUS[confirmation.status][1] : GREY
          }`}
        >
          {confirmation ? CONFIRMATION_STATUS[confirmation.status][0] : "Not chosen"}
        </span>
      </div>
      <p className="text-sm text-slate-600">
        Balance in the books (all bills together) {formatMoney(customer.net)} · positive bills{" "}
        {formatMoney(customer.positive)} · credit bills {formatMoney(customer.credit)} ·{" "}
        <a
          className="underline"
          href={href({
            name: "bills",
            id: engagementId,
            year: "current",
            customer: code,
            page: 1,
          })}
        >
          see this customer's bills
        </a>
      </p>
      {confirmation && confirmation.replied_amount !== null && (
        <p className="text-sm">
          Customer's latest figure {formatMoney(confirmation.replied_amount)}. Customer's figure
          minus the books: {formatMoney(confirmation.difference ?? "")}
        </p>
      )}
      {confirmation && confirmation.alerts.length > 0 && (
        <ul
          aria-label="What still needs attention"
          className="list-disc space-y-1 rounded border border-amber-300 bg-amber-50 py-2 pr-3 pl-7 text-sm text-amber-900"
        >
          {confirmation.alerts.map((alert) => (
            <li key={alert}>{alert}</li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap gap-2">
        {!confirmation && !choosing && (
          <button type="button" className={BUTTON_PLAIN} onClick={() => setChoosing(true)}>
            Choose for confirmation
          </button>
        )}
        {confirmation && !writing && (
          <button type="button" className={BUTTON_PLAIN} onClick={() => setWriting(true)}>
            Record next step
          </button>
        )}
        {confirmation && confirmation.history.length > 0 && (
          <button
            type="button"
            className={BUTTON_PLAIN}
            aria-expanded={showHistory}
            onClick={() => setShowHistory((open) => !open)}
          >
            {showHistory ? "Hide history" : `Show history (${confirmation.history.length})`}
          </button>
        )}
      </div>
      {!confirmation && choosing && (
        <SelectionForm
          prefix={`choose-${key}`}
          button="Add to the list"
          onSave={choose}
          onCancel={() => setChoosing(false)}
        />
      )}
      {confirmation?.selection && (
        <p className="text-sm whitespace-pre-wrap">
          <span className="font-medium">Why chosen:</span> {confirmation.selection.reason}
          {" · "}
          <span className="font-medium">Selection method:</span> {confirmation.selection.method}
        </p>
      )}
      {confirmation && !confirmation.selection && (
        <div className="space-y-2">
          <p className="text-sm text-amber-900">Why and how this customer was chosen: not recorded.</p>
          <SelectionForm
            prefix={`why-${key}`}
            button="Record why and how"
            onSave={async (selection) => {
              await addSelection(engagementId, confirmation.id, selection);
              await onSaved(`Selection recorded for ${code}.`);
            }}
          />
        </div>
      )}
      {!writing && <ErrorMessage error={action.error} />}
      {confirmation && writing && (
        <form onSubmit={submit} className="max-w-2xl space-y-2">
          <Choice
            id={`action-${key}`}
            label="What happened?"
            value={form.action}
            options={confirmation.allowed_actions.map((a) => [a, STEPS[a].choose])}
            // A new choice starts empty, so no answer is carried from another step.
            onChange={(value) =>
              setForm({ ...EMPTY, action: value as ConfirmationAction | "" })
            }
          />
          {step && (
            <>
              {step.hint && <p className="text-sm text-slate-600">{step.hint}</p>}
              <div>
                <label htmlFor={`date-${key}`} className="block text-sm">
                  Date it happened
                </label>
                <input
                  id={`date-${key}`}
                  type="date"
                  className={INPUT}
                  value={form.date}
                  onChange={(e) => set({ date: e.target.value })}
                />
              </div>
              {form.action === "reply" && (
                <>
                  <div>
                    <label htmlFor={`amount-${key}`} className="block text-sm">
                      Balance the customer gave, in ₹
                    </label>
                    <input
                      id={`amount-${key}`}
                      className={INPUT}
                      inputMode="decimal"
                      autoComplete="off"
                      value={form.amount}
                      onChange={(e) => set({ amount: e.target.value })}
                    />
                    <p className="text-sm text-slate-600">
                      It is compared with {formatMoney(confirmation.book_amount)}. Use a minus
                      sign if the customer shows a balance in their favour.
                    </p>
                  </div>
                  <Choice
                    id={`direct-${key}`}
                    label="Did it come in writing, straight to you?"
                    value={form.direct}
                    options={[
                      ["yes", "Yes"],
                      ["no", "No, it came another way"],
                    ]}
                    onChange={(direct) => set({ direct })}
                  />
                </>
              )}
              {form.action === "sent" && (
                <Choice
                  id={`type-${key}`}
                  label="Type of request"
                  value={form.requestType}
                  options={[
                    ["positive", "Positive: asked to reply in every case"],
                    ["negative", "Negative: asked to reply only if they disagree"],
                  ]}
                  onChange={(requestType) =>
                    set({ requestType, only: "", conditions: [], necessary: "" })
                  }
                />
              )}
              {form.action === "sent" && form.requestType === "negative" && (
                <div className="space-y-2 rounded border border-slate-200 p-2">
                  <p className="text-sm text-slate-600">
                    A negative request gives weaker evidence than a positive one. No answer
                    does not confirm the balance (SA 505 paragraphs 15 and A23).
                  </p>
                  <Choice
                    id={`only-${key}`}
                    label="Is this the only substantive audit procedure for this risk?"
                    value={form.only}
                    options={[
                      ["yes", "Yes, the only one"],
                      ["no", "No, there are other substantive procedures"],
                    ]}
                    onChange={(only) => set({ only, conditions: [] })}
                  />
                  {form.only === "yes" &&
                    NEGATIVE_CONDITIONS.map(([name, label]) => (
                      <label key={name} className="flex items-start gap-2 text-sm">
                        <input
                          type="checkbox"
                          className="mt-1"
                          checked={form.conditions.includes(name)}
                          onChange={(e) =>
                            set({
                              conditions: e.target.checked
                                ? [...form.conditions, name]
                                : form.conditions.filter((c) => c !== name),
                            })
                          }
                        />
                        <span>{label}</span>
                      </label>
                    ))}
                </div>
              )}
              {((form.action === "sent" && form.requestType === "positive") ||
                form.action === "refused") && (
                <Choice
                  id={`necessary-${key}`}
                  label="Is a written reply from this customer necessary for enough evidence?"
                  value={form.necessary}
                  options={[
                    ["yes", "Yes, other checks cannot replace it"],
                    ["no", "No"],
                  ]}
                  onChange={(necessary) => set({ necessary })}
                />
              )}
              {outcome && (
                <Choice
                  id={`outcome-${key}`}
                  label={outcome[0]}
                  value={form.outcome}
                  options={outcome[1].map((o) => [o, OUTCOME_TEXT[o] ?? o])}
                  onChange={(value) => set({ outcome: value })}
                />
              )}
              {(form.action === "sent" || form.action === "follow_up") && (
                <label className="flex items-start gap-2 text-sm">
                  <input
                    type="checkbox"
                    className="mt-1"
                    checked={form.control}
                    onChange={(e) => set({ control: e.target.checked })}
                  />
                  <span>
                    I control this request: I chose what is asked and whom, checked the address,
                    sent it myself, and the reply comes directly to me (SA 505 paragraph 7).
                  </span>
                </label>
              )}
              <div>
                <label htmlFor={`entry-note-${key}`} className="block text-sm">
                  {step.note}
                </label>
                <textarea
                  id={`entry-note-${key}`}
                  className={INPUT}
                  rows={3}
                  maxLength={2000}
                  value={form.note}
                  onChange={(e) => set({ note: e.target.value })}
                />
              </div>
            </>
          )}
          <div className="flex gap-2">
            <button type="submit" className={BUTTON} disabled={action.busy}>
              {action.busy ? "Saving…" : "Save step"}
            </button>
            <button
              type="button"
              className={BUTTON_PLAIN}
              onClick={() => {
                setWriting(false);
                setForm(EMPTY);
              }}
            >
              Cancel
            </button>
          </div>
          <ErrorMessage error={action.error} />
        </form>
      )}
      {confirmation && showHistory && (
        <ol
          aria-label="Confirmation history, newest first"
          className="space-y-2 border-t pt-2 text-sm"
        >
          {confirmation.history.map((entry, index) => (
            <li key={confirmation.history.length - index}>
              <Entry entry={entry} />
            </li>
          ))}
        </ol>
      )}
    </article>
  );
}
