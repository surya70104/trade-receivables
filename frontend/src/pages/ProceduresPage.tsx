// Procedure cards: what was tested, what was done and what was found, with evidence files.
import { type FormEvent, useRef, useState } from "react";

import { ApiError, getEngagement } from "../api";
import { LoadFailed } from "../components/AgeingParts";
import { EngagementHeading } from "../components/EngagementHeading";
import { TextField, Tick } from "../components/Fields";
import { formatTime } from "../components/FlagCard";
import {
  BUTTON,
  BUTTON_PLAIN,
  CARD,
  ErrorMessage,
  INPUT,
  Loading,
  Success,
} from "../components/Messages";
import { ProvisionalBanner } from "../components/ProvisionalBanner";
import { formatDate } from "../format";
import {
  type Outcome,
  type Procedure,
  type ProcedureInput,
  addEvidence,
  evidenceUrl,
  listProcedures,
  saveProcedure,
} from "../paperApi";
import { useAction } from "../useAction";
import { useLoad } from "../useLoad";

export const OUTCOME_NAME: Record<Outcome, string> = {
  no_exception: "No exception",
  exception: "Exception found",
  not_completed: "Not completed",
};

type Draft = Omit<ProcedureInput, "outcome"> & { outcome: Outcome | "" };

const BLANK: Draft = {
  title: "",
  objective: "",
  work_done: "",
  finding: "",
  outcome: "",
  done_by: "",
  test_date: "",
  evidence_examined: "",
  standard: "",
  withdrawn: false,
};

export function toProcedure(draft: Draft): ProcedureInput {
  const trimmed = {
    title: draft.title.trim(),
    objective: draft.objective.trim(),
    work_done: draft.work_done.trim(),
    finding: draft.finding.trim(),
    done_by: draft.done_by.trim(),
    test_date: draft.test_date,
    evidence_examined: draft.evidence_examined.trim(),
    standard: draft.standard.trim(),
  };
  const missing: string[] = [];
  if (!trimmed.title) missing.push("the test name");
  if (!trimmed.standard) missing.push("the standard the test follows");
  if (!trimmed.objective) missing.push("the objective");
  if (!trimmed.work_done) missing.push("the work done");
  if (!trimmed.test_date) missing.push("the test date");
  if (!trimmed.evidence_examined) missing.push("the evidence examined");
  if (!draft.outcome) missing.push("the result");
  if (draft.outcome === "exception" && !trimmed.finding) missing.push("what was found");
  if (!trimmed.done_by) missing.push("your name");
  if (missing.length || !draft.outcome) {
    throw new ApiError(`Still needed: ${missing.join(", ")}.`, null);
  }
  return { ...trimmed, outcome: draft.outcome, withdrawn: draft.withdrawn };
}

function ProcedureForm({
  prefix,
  start,
  editing,
  onSave,
  onCancel,
}: {
  prefix: string;
  start: Draft;
  editing: boolean;
  onSave: (data: ProcedureInput) => Promise<void>;
  onCancel: () => void;
}) {
  const [draft, setDraft] = useState<Draft>(start);
  const action = useAction();
  const set = (changes: Partial<Draft>) => setDraft((old) => ({ ...old, ...changes }));
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void action.run(() => onSave(toProcedure(draft)));
  };
  return (
    <form onSubmit={submit} className="max-w-2xl space-y-2">
      <TextField
        id={`${prefix}-title`}
        label="Test name"
        max={200}
        value={draft.title}
        onChange={(title) => set({ title })}
      />
      <TextField
        id={`${prefix}-standard`}
        label="Standard this test follows (for example SA 505; write None if none)"
        max={200}
        value={draft.standard}
        onChange={(standard) => set({ standard })}
      />
      <TextField
        id={`${prefix}-objective`}
        label="Objective: what the test checks"
        rows={2}
        max={2000}
        value={draft.objective}
        onChange={(objective) => set({ objective })}
      />
      <TextField
        id={`${prefix}-work`}
        label="Work done"
        rows={3}
        max={5000}
        value={draft.work_done}
        onChange={(work_done) => set({ work_done })}
      />
      <div>
        <label htmlFor={`${prefix}-date`} className="block text-sm">
          Date of the test
        </label>
        <input
          id={`${prefix}-date`}
          type="date"
          className={`${INPUT} max-w-xs`}
          value={draft.test_date}
          onChange={(e) => set({ test_date: e.target.value })}
        />
      </div>
      <TextField
        id={`${prefix}-evidence`}
        label="Evidence examined (name the bills or items tested)"
        rows={2}
        max={5000}
        value={draft.evidence_examined}
        onChange={(evidence_examined) => set({ evidence_examined })}
      />
      <div>
        <label htmlFor={`${prefix}-outcome`} className="block text-sm">
          Result
        </label>
        <select
          id={`${prefix}-outcome`}
          className={`${INPUT} max-w-xs`}
          value={draft.outcome}
          onChange={(e) => set({ outcome: e.target.value as Outcome | "" })}
        >
          <option value="">Choose…</option>
          {Object.entries(OUTCOME_NAME).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <TextField
        id={`${prefix}-finding`}
        label="What was found (needed for an exception)"
        rows={2}
        max={5000}
        value={draft.finding}
        onChange={(finding) => set({ finding })}
      />
      <TextField
        id={`${prefix}-name`}
        label="Your name (typed, not checked)"
        max={100}
        value={draft.done_by}
        onChange={(done_by) => set({ done_by })}
      />
      {editing && (
        <Tick checked={draft.withdrawn} onChange={(withdrawn) => set({ withdrawn })}>
          Mark this card as removed. It stays in the paper and its history.
        </Tick>
      )}
      <div className="flex gap-2">
        <button type="submit" className={BUTTON} disabled={action.busy}>
          {action.busy ? "Saving…" : "Save card"}
        </button>
        <button type="button" className={BUTTON_PLAIN} onClick={onCancel}>
          Cancel
        </button>
      </div>
      <ErrorMessage error={action.error} />
    </form>
  );
}

function EvidenceForm({
  engagementId,
  card,
  onSaved,
}: {
  engagementId: string;
  card: Procedure;
  onSaved: () => Promise<void>;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const action = useAction();
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void action.run(async () => {
      if (!file || !name.trim()) throw new ApiError("Choose a file and type your name.", null);
      await addEvidence(engagementId, card.id, file, name.trim());
      setFile(null);
      if (input.current) input.current.value = "";
      await onSaved();
    });
  };
  return (
    <form onSubmit={submit} className="space-y-2 border-t pt-2">
      <div className="flex flex-wrap items-end gap-3">
        <div>
          <label htmlFor={`file-${card.id}`} className="block text-sm">
            Evidence file (PDF, image, Excel, Word, CSV or text; up to 5 MB)
          </label>
          <input
            ref={input}
            id={`file-${card.id}`}
            type="file"
            accept=".pdf,.png,.jpg,.jpeg,.xlsx,.docx,.csv,.txt"
            className="mt-1 block text-sm"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
        </div>
        <TextField
          id={`by-${card.id}`}
          label="Added by (typed, not checked)"
          max={100}
          value={name}
          onChange={setName}
        />
        <button type="submit" className={BUTTON_PLAIN} disabled={action.busy}>
          {action.busy ? "Adding…" : "Attach file"}
        </button>
      </div>
      <p className="text-xs text-slate-500">
        A file cannot be removed once added. Files are not scanned for viruses. Use made-up files.
      </p>
      <ErrorMessage error={action.error} />
    </form>
  );
}

function Card({
  engagementId,
  card,
  onSaved,
}: {
  engagementId: string;
  card: Procedure;
  onSaved: (message: string) => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const now = card.current;
  const headingId = `card-${card.id}`;
  return (
    <article className={`${CARD} space-y-2`} aria-labelledby={headingId}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h2 id={headingId} className="font-medium">
          Card {card.number}: {now.title}
        </h2>
        <span className="rounded bg-slate-200 px-2 py-0.5 text-sm font-medium">
          {now.withdrawn ? "Removed" : OUTCOME_NAME[now.outcome]}
        </span>
      </div>
      <dl className="space-y-1 text-sm">
        {(
          [
            ["Objective", now.objective],
            ["Work done", now.work_done],
            ["Date of the test", now.test_date ? formatDate(now.test_date) : "not recorded"],
            ["Evidence examined", now.evidence_examined ?? "not recorded"],
            ["Standard followed", now.standard ?? "not recorded"],
            ["Finding", now.finding || "—"],
          ] as const
        ).map(([label, value]) => (
          <div key={label}>
            <dt className="font-medium">{label}</dt>
            <dd className="whitespace-pre-wrap break-words">{value}</dd>
          </div>
        ))}
      </dl>
      <p className="text-xs text-slate-500">
        {now.done_by} (name typed, identity not checked), saved {formatTime(now.saved_at)}
      </p>
      {card.evidence.length > 0 && (
        <ul aria-label={`Evidence for card ${card.number}`} className="space-y-1 text-sm">
          {card.evidence.map((file) => (
            <li key={file.id}>
              <a className="underline" href={evidenceUrl(engagementId, file.id)} download>
                {file.file_name}
              </a>{" "}
              <span className="text-slate-500">
                ({Math.ceil(file.size / 1024)} KB, added by {file.added_by})
              </span>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap gap-2">
        {!editing && (
          <button type="button" className={BUTTON_PLAIN} onClick={() => setEditing(true)}>
            Change card
          </button>
        )}
        {card.history.length > 1 && (
          <button
            type="button"
            className={BUTTON_PLAIN}
            aria-expanded={showHistory}
            onClick={() => setShowHistory((open) => !open)}
          >
            {showHistory ? "Hide history" : `Show history (${card.history.length})`}
          </button>
        )}
      </div>
      {editing && (
        <ProcedureForm
          prefix={`edit-${card.id}`}
          // Each change is signed with the name of whoever makes it.
          start={{
            title: now.title,
            objective: now.objective,
            work_done: now.work_done,
            finding: now.finding,
            outcome: now.outcome,
            test_date: now.test_date ?? "",
            evidence_examined: now.evidence_examined ?? "",
            standard: now.standard ?? "",
            withdrawn: now.withdrawn,
            done_by: "",
          }}
          editing
          onCancel={() => setEditing(false)}
          onSave={async (data) => {
            await saveProcedure(engagementId, card.id, data);
            setEditing(false);
            await onSaved(`Card ${card.number} saved.`);
          }}
        />
      )}
      {showHistory && (
        <ol aria-label="Card history, newest first" className="space-y-2 border-t pt-2 text-sm">
          {card.history.map((version, index) => (
            <li key={card.history.length - index}>
              <p className="font-medium">
                {version.withdrawn ? "Removed" : OUTCOME_NAME[version.outcome]}: {version.title}
              </p>
              <p className="whitespace-pre-wrap break-words">{version.work_done}</p>
              {version.finding && (
                <p className="whitespace-pre-wrap break-words">Finding: {version.finding}</p>
              )}
              <p className="text-xs text-slate-500">
                {version.done_by}, saved {formatTime(version.saved_at)}
              </p>
            </li>
          ))}
        </ol>
      )}
      <EvidenceForm
        engagementId={engagementId}
        card={card}
        onSaved={() => onSaved(`File attached to card ${card.number}.`)}
      />
    </article>
  );
}

export function ProceduresPage({ id }: { id: string }) {
  const engagement = useLoad(id, () => getEngagement(id));
  const loaded = useLoad(id, () => listProcedures(id));
  const [fresh, setFresh] = useState<Procedure[] | null>(null);
  const [message, setMessage] = useState("");
  const [adding, setAdding] = useState(false);

  if (engagement.error !== null) {
    return <LoadFailed error={engagement.error} onRetry={engagement.retry} />;
  }
  if (!engagement.data) return <Loading what="the engagement" />;
  const cards = loaded.data ? (fresh ?? loaded.data) : null;

  const saved = async (text: string) => {
    setMessage(text);
    try {
      setFresh(await listProcedures(id));
    } catch {
      // Never leave out-of-date cards up: load from the start, which shows any error.
      setFresh(null);
      loaded.retry();
    }
  };

  return (
    <div className="space-y-4">
      <EngagementHeading engagement={engagement.data} title="Procedure cards" />
      <ProvisionalBanner what="The card layout is a test choice." />
      <p className="text-sm text-slate-600">
        One card for each audit test you ran. Saved versions cannot be edited or deleted; a change
        adds a new version. Names are typed and not checked. The tests the module runs itself get their
        own cards in section 4 of the working paper.
      </p>
      {message && <Success>{message}</Success>}
      {loaded.error !== null && <LoadFailed error={loaded.error} onRetry={loaded.retry} />}
      {!cards && loaded.error === null && <Loading what="procedure cards" />}
      {cards && (
        <>
          {cards.length === 0 && <p>No procedure card yet.</p>}
          {cards.map((card) => (
            <Card key={card.id} engagementId={id} card={card} onSaved={saved} />
          ))}
          {!adding && (
            <button type="button" className={BUTTON} onClick={() => setAdding(true)}>
              Add procedure card
            </button>
          )}
          {adding && (
            <section className={CARD} aria-label="New procedure card">
              <ProcedureForm
                prefix="new"
                start={BLANK}
                editing={false}
                onCancel={() => setAdding(false)}
                onSave={async (data) => {
                  const card = await saveProcedure(id, null, data);
                  setAdding(false);
                  await saved(`Card ${card.number} saved.`);
                }}
              />
            </section>
          )}
        </>
      )}
    </div>
  );
}
