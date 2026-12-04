// The working paper: every section in short, the scope and conclusion, sign-off by typed
// name, and the PDF. The PDF is the full paper.
import { getActor } from "../actor";
import { type FormEvent, Fragment, type ReactNode, useState } from "react";

import { AUDIT_TYPE_NAME, ApiError, type AuditType, getEngagement } from "../api";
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
import { YEAR_NAME, formatDate, formatMoney } from "../format";
import {
  type AiPreview,
  type Paper,
  type PaperPhaseSection,
  type PaperState,
  type AmountKind,
  type PaperText,
  type ReviewTextKind,
  getAiPreview,
  getPaper,
  pdfUrl,
  requestAiDraft,
  qualityReview,
  reviewPaper,
  savePaperText,
  signPaper,
  unlockPaper,
} from "../paperApi";
import { type Route, href } from "../router";
import type { SectionKey } from "../sectionsApi";
import { useAction } from "../useAction";
import { useLoad } from "../useLoad";

export const STATE_TEXT: Record<PaperState, [string, string]> = {
  draft: ["Draft. Not signed.", "bg-slate-200"],
  signed: ["Signed by the preparer. Waiting for review.", "bg-amber-100"],
  approved: ["Approved by the reviewer. Waiting for the quality reviewer.", "bg-green-100"],
  quality_approved: ["Approved by the reviewer and the quality reviewer.", "bg-green-100"],
  quality_returned: ["Returned by the quality reviewer. The preparer must sign again.", "bg-red-100"],
  unlocked: ["Unlocked after approval. The preparer must sign again.", "bg-red-100"],
  returned: ["Returned by the reviewer. The preparer must sign again.", "bg-red-100"],
  changed_since_signed: [
    "Changed after it was signed. The preparer must sign again.",
    "bg-red-100",
  ],
  changed_since_approved: [
    "Changed after approval. The approval covers only the signed copy.",
    "bg-red-100",
  ],
};

const ACTION_TEXT = {
  prepared: "Signed by preparer",
  approved: "Approved by reviewer",
  returned: "Returned by reviewer",
  quality_approved: "Approved by quality reviewer",
  quality_returned: "Returned by quality reviewer",
  unlocked: "Unlocked after approval",
};

type Update = (paper: Paper, message: string) => void;

function Section({ number, title, children }: { number: number; title: string; children: ReactNode }) {
  const headingId = `section-${number}`;
  return (
    <section className={`${CARD} space-y-2`} aria-labelledby={headingId}>
      <h2 id={headingId} className="font-medium">
        {number}. {title}
      </h2>
      {children}
    </section>
  );
}

/** The scope or the conclusion. What is typed counts only once it is saved. */
function TextEditor({
  engagementId,
  kind,
  label,
  saved,
  text,
  onText,
  onUpdate,
}: {
  engagementId: string;
  kind: "scope" | "conclusion" | ReviewTextKind;
  label: string;
  saved: PaperText | null;
  text: string;
  onText: (text: string) => void;
  onUpdate: Update;
}) {
  const [name, setName] = useState(getActor);
  const action = useAction();
  const [done, setDone] = useState(false);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void action.run(async () => {
      if (!text.trim() || !name.trim()) {
        throw new ApiError("Write the text and type your name.", null);
      }
      const paper = await savePaperText(engagementId, kind, text.trim(), name.trim());
      onText(paper.content[kind]?.body ?? "");
      onUpdate(paper, `${label} saved.`);
      setDone(true);
    });
  };
  return (
    <form onSubmit={submit} className="max-w-3xl space-y-2">
      {saved?.source === "ai" && (
        <p className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-sm">
          <strong>AI draft.</strong> Written by {saved.model} and not yet edited by the auditor.
          Check every statement before you save or sign it.
        </p>
      )}
      {saved && saved.source === "auditor" && (
        <p className="text-xs text-slate-500">Saved by {saved.saved_by} (identity not checked)</p>
      )}
      <TextField
        id={`${kind}-text`}
        label={label}
        rows={kind === "conclusion" ? 8 : 3}
        max={20000}
        value={text}
        onChange={(value) => {
          setDone(false);
          onText(value);
        }}
      />
      <TextField
        id={`${kind}-name`}
        label={`Your name, to save the ${label.toLowerCase()}`}
        max={100}
        value={name}
        onChange={setName}
      />
      <button type="submit" className={BUTTON_PLAIN} disabled={action.busy}>
        {action.busy ? "Saving…" : `Save ${label.toLowerCase()}`}
      </button>
      {done && !action.error && (
        <p role="status" className="text-sm font-medium text-green-800">
          ✓ Saved just now
        </p>
      )}
      <ErrorMessage error={action.error} />
    </form>
  );
}

/** One typed detail of section 1: the accounting framework or the report date. */
function DetailEditor({
  engagementId,
  kind,
  label,
  saved,
  text,
  onText,
  onUpdate,
}: {
  engagementId: string;
  kind: "accounting_framework" | "report_date" | AmountKind;
  label: string;
  saved: PaperText | null;
  text: string;
  onText: (text: string) => void;
  onUpdate: Update;
}) {
  const [name, setName] = useState(getActor);
  const action = useAction();
  const [done, setDone] = useState(false);
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void action.run(async () => {
      if (!text.trim() || !name.trim()) {
        throw new ApiError(`Give the ${label.toLowerCase()} and type your name.`, null);
      }
      const paper = await savePaperText(engagementId, kind, text.trim(), name.trim());
      onText(paper.content[kind]?.body ?? "");
      onUpdate(paper, `${label} saved.`);
      setDone(true);
    });
  };
  return (
    <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
      <div>
        <label htmlFor={`${kind}-text`} className="block text-sm">
          {label}
        </label>
        <input
          id={`${kind}-text`}
          type={kind === "report_date" ? "date" : "text"}
          inputMode={kind === "materiality" || kind === "performance_materiality" ? "decimal" : undefined}
          maxLength={200}
          className={INPUT}
          value={text}
          onChange={(e) => {
            setDone(false);
            onText(e.target.value);
          }}
        />
      </div>
      <TextField
        id={`${kind}-name`}
        label={`Your name, to save the ${label.toLowerCase()}`}
        max={100}
        value={name}
        onChange={setName}
      />
      <button type="submit" className={BUTTON_PLAIN} disabled={action.busy}>
        {action.busy ? "Saving…" : `Save ${label.toLowerCase()}`}
      </button>
      {saved && <p className="text-xs text-slate-500">Saved by {saved.saved_by} (identity not checked)</p>}
      {done && !action.error && (
        <p role="status" className="text-sm font-medium text-green-800">
          ✓ Saved just now
        </p>
      )}
      <ErrorMessage error={action.error} />
    </form>
  );
}

const REVIEW_TEXTS: [ReviewTextKind, string][] = [
  ["sa705_impact", "SA 705 audit report impact (needed when a necessary reply is missing or other procedures were not enough)"],
  ["significant_matters", "Significant matters and judgments"],
  ["discussions", "Discussions of significant matters (what, with whom, when)"],
  ["inconsistencies", "Information that disagrees with the conclusion, and how it was dealt with"],
];

function AiPanel({
  engagementId,
  paper,
  onText,
  onUpdate,
}: {
  engagementId: string;
  paper: Paper;
  onText: (text: string) => void;
  onUpdate: Update;
}) {
  const [preview, setPreview] = useState<AiPreview | null>(null);
  const [name, setName] = useState(getActor);
  const [agreed, setAgreed] = useState(false);
  const reading = useAction();
  const drafting = useAction();
  const local = paper.ai.provider === "local";
  const draft = () =>
    void drafting.run(async () => {
      if (!name.trim() || !agreed) {
        throw new ApiError(
          local
            ? "Type your name and tick the box."
            : "Type your name and tick the box to send the figures.",
          null,
        );
      }
      const result = await requestAiDraft(engagementId, name.trim());
      onText(result.content.conclusion?.body ?? "");
      setAgreed(false);
      onUpdate(result, "AI draft saved. Check it before you sign.");
    });
  return (
    <div className="max-w-3xl space-y-2 border-t pt-2">
      <h3 className="text-sm font-medium">AI draft (optional)</h3>
      {!paper.ai.available && <p className="text-sm text-slate-600">{paper.ai.reason}</p>}
      <p className="text-xs text-slate-600">
        Live testing of the optional outside AI service (an API key) is pending. Only the AI on this computer has been tested.
        With no key or no local AI running, this draft is off and the rest of the paper works as normal.
      </p>
      <button
        type="button"
        className={BUTTON_PLAIN}
        disabled={reading.busy}
        onClick={() =>
          preview
            ? setPreview(null)
            : void reading.run(async () => setPreview(await getAiPreview(engagementId)))
        }
      >
        {preview ? "Hide what would be sent" : "See what would be sent to the AI"}
      </button>
      <ErrorMessage error={reading.error} />
      {preview && (
        <div className="space-y-1 text-xs">
          <p>
            {local
              ? "The AI on this computer gets only the instructions and the statements under given_to_the_ai. The app adds the other lines itself. Nothing is sent outside this computer."
              : "Only these instructions and figures. No client name, customer names or codes, notes or files."}
          </p>
          <pre className="max-h-64 overflow-auto rounded bg-slate-100 p-2 whitespace-pre-wrap">
            {preview.instructions}
            {"\n\n"}
            {JSON.stringify(preview.data, null, 2)}
          </pre>
        </div>
      )}
      {paper.ai.available && (
        <>
          {local && (
            <p className="text-sm text-amber-900">
              This uses a small AI on this computer. The app writes the figures. The AI only
              rewords short statements, and can still be wrong. Check the whole draft. It may
              take a few minutes.
            </p>
          )}
          <Tick checked={agreed} onChange={setAgreed}>
            {local
              ? "Write a draft with the AI on this computer and replace the saved conclusion with it. Earlier versions are kept."
              : "Send these figures to the Claude API (a paid outside service) and replace the saved conclusion with its draft. Earlier versions are kept."}
          </Tick>
          <TextField
            id="ai-name"
            label="Your name, to ask for the draft"
            max={100}
            value={name}
            onChange={setName}
          />
          <button type="button" className={BUTTON_PLAIN} disabled={drafting.busy} onClick={draft}>
            {drafting.busy ? "Writing the draft…" : "Write AI draft"}
          </button>
          <ErrorMessage error={drafting.error} />
        </>
      )}
    </div>
  );
}

function SignForm({
  engagementId,
  paper,
  unsaved,
  onUpdate,
}: {
  engagementId: string;
  paper: Paper;
  unsaved: boolean;
  onUpdate: Update;
}) {
  const [name, setName] = useState(getActor);
  const [read, setRead] = useState(false);
  const [seen, setSeen] = useState(false);
  const [evaluation, setEvaluation] = useState("");
  const action = useAction();
  const openItems = paper.content.open_items;
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void action.run(async () => {
      if (!name.trim() || !read || (openItems.length > 0 && !seen)) {
        throw new ApiError("Type your name and tick each box.", null);
      }
      if (openItems.length > 0 && !evaluation.trim()) {
        throw new ApiError("Write your evaluation of the pending matters.", null);
      }
      const result = await signPaper(engagementId, {
        name: name.trim(),
        content_hash: paper.content_hash,
        confirm: read,
        acknowledge_open_items: seen,
        evaluation: evaluation.trim(),
      });
      setEvaluation("");
      setName("");
      setRead(false);
      setSeen(false);
      onUpdate(result, "Paper signed as preparer.");
    });
  };
  const stopped = [
    ...(unsaved ? ["Save your text first (or reload to drop the changes)."] : []),
    ...paper.blockers,
  ];
  return (
    <form onSubmit={submit} className="max-w-2xl space-y-2" aria-label="Sign as preparer">
      <h3 className="font-medium">Preparer</h3>
      {stopped.length > 0 && (
        <ul aria-label="Items that block signing" className="list-disc pl-5 text-sm text-red-800">
          {stopped.map((reason) => (
            <li key={reason}>{reason}</li>
          ))}
        </ul>
      )}
      <Tick checked={read} onChange={setRead}>
        I have read the whole paper (the PDF has all nine sections), including the conclusion, and I
        take responsibility for it.
      </Tick>
      {openItems.length > 0 && (
        <Tick checked={seen} onChange={setSeen}>
          I have seen the {openItems.length} unfinished{" "}
          {openItems.length === 1 ? "item" : "items"} listed in section 9.
        </Tick>
      )}
      {openItems.length > 0 && (
        <TextField
          id="sign-evaluation"
          label="Your evaluation of the pending matters"
          rows={3}
          max={2000}
          value={evaluation}
          onChange={setEvaluation}
        />
      )}
      <TextField
        id="sign-name"
        label="Preparer's name (typed, identity not checked)"
        max={100}
        value={name}
        onChange={setName}
      />
      <button type="submit" className={BUTTON} disabled={action.busy || stopped.length > 0}>
        {action.busy ? "Signing…" : "Sign as preparer"}
      </button>
      <ErrorMessage error={action.error} />
    </form>
  );
}

function ReviewForm({
  engagementId,
  preparedId,
  changed,
  blocked,
  pending,
  onUpdate,
}: {
  engagementId: string;
  preparedId: number;
  changed: boolean;
  blocked: boolean;
  pending: boolean;
  onUpdate: Update;
}) {
  const [name, setName] = useState(getActor);
  const [note, setNote] = useState("");
  const [reviewed, setReviewed] = useState("");
  const [read, setRead] = useState(false);
  const action = useAction();
  const decide = (decision: "approved" | "returned") =>
    void action.run(async () => {
      if (!name.trim() || !read) throw new ApiError("Type your name and tick the box.", null);
      if (decision === "returned" && !note.trim()) {
        throw new ApiError("Say why you are returning the paper.", null);
      }
      if (decision === "approved" && !reviewed.trim()) {
        throw new ApiError("Write what you reviewed before approving.", null);
      }
      if (decision === "approved" && pending && !note.trim()) {
        throw new ApiError("Matters are pending: write why the paper can be approved.", null);
      }
      const result = await reviewPaper(engagementId, {
        prepared_id: preparedId,
        name: name.trim(),
        decision,
        note: note.trim(),
        reviewed: reviewed.trim(),
        confirm: read,
      });
      onUpdate(result, decision === "approved" ? "Paper approved." : "Paper returned.");
    });
  return (
    <div className="max-w-2xl space-y-2" role="group" aria-label="Review">
      <h3 className="font-medium">Reviewer</h3>
      <p className="text-sm text-slate-600">
        Read the signed PDF. The reviewer's name must differ from the preparer's. The app cannot
        check that two different people typed the names.
      </p>
      {changed && (
        <p className="text-sm text-red-800">
          The paper changed after signing, so it can only be returned.
        </p>
      )}
      <Tick checked={read} onChange={setRead}>
        I have read the signed copy.
      </Tick>
      <TextField
        id="review-extent"
        label="What you reviewed (needed to approve)"
        rows={2}
        max={2000}
        value={reviewed}
        onChange={setReviewed}
      />
      <TextField
        id="review-note"
        label={
          pending
            ? "Review note (needed to return, and to approve while matters are pending)"
            : "Review note (needed to return)"
        }
        rows={2}
        max={2000}
        value={note}
        onChange={setNote}
      />
      <TextField
        id="review-name"
        label="Reviewer's name (typed, identity not checked)"
        max={100}
        value={name}
        onChange={setName}
      />
      <div className="flex gap-2">
        <button
          type="button"
          className={BUTTON}
          disabled={action.busy || changed || blocked}
          onClick={() => decide("approved")}
        >
          Approve
        </button>
        <button
          type="button"
          className={BUTTON_PLAIN}
          disabled={action.busy}
          onClick={() => decide("returned")}
        >
          Return to preparer
        </button>
      </div>
      <ErrorMessage error={action.error} />
    </div>
  );
}

function QualityForm({
  engagementId,
  approvedId,
  onUpdate,
}: {
  engagementId: string;
  approvedId: number;
  onUpdate: Update;
}) {
  const [name, setName] = useState(getActor);
  const [note, setNote] = useState("");
  const [reviewed, setReviewed] = useState("");
  const [read, setRead] = useState(false);
  const action = useAction();
  const decide = (decision: "approved" | "returned") =>
    void action.run(async () => {
      if (!name.trim() || !read) throw new ApiError("Type your name and tick the box.", null);
      if (decision === "approved" && !reviewed.trim()) {
        throw new ApiError("Write what you reviewed before approving.", null);
      }
      if (decision === "returned" && !note.trim()) {
        throw new ApiError("Say why you are returning the paper.", null);
      }
      const result = await qualityReview(engagementId, {
        approved_id: approvedId,
        name: name.trim(),
        decision,
        note: note.trim(),
        reviewed: reviewed.trim(),
        confirm: read,
      });
      onUpdate(result, decision === "approved" ? "Quality review approved." : "Paper returned.");
    });
  return (
    <div className="max-w-2xl space-y-2" role="group" aria-label="Quality review">
      <h3 className="font-medium">Quality reviewer</h3>
      <p className="text-sm text-slate-600">
        Signs after the reviewer. The name must differ from the preparer's and the reviewer's.
        The app cannot check that three different people typed the names.
      </p>
      <Tick checked={read} onChange={setRead}>
        I have read the approved signed copy.
      </Tick>
      <TextField
        id="quality-extent"
        label="What you reviewed as quality reviewer (needed to approve)"
        rows={2}
        max={2000}
        value={reviewed}
        onChange={setReviewed}
      />
      <TextField
        id="quality-note"
        label="Quality review note (needed to return)"
        rows={2}
        max={2000}
        value={note}
        onChange={setNote}
      />
      <TextField
        id="quality-name"
        label="Quality reviewer's name (typed, identity not checked)"
        max={100}
        value={name}
        onChange={setName}
      />
      <div className="flex gap-2">
        <button type="button" className={BUTTON} disabled={action.busy} onClick={() => decide("approved")}>
          Quality approve
        </button>
        <button type="button" className={BUTTON_PLAIN} disabled={action.busy} onClick={() => decide("returned")}>
          Quality return
        </button>
      </div>
      <ErrorMessage error={action.error} />
    </div>
  );
}

function UnlockForm({ engagementId, onUpdate }: { engagementId: string; onUpdate: Update }) {
  const [name, setName] = useState(getActor);
  const [reason, setReason] = useState("");
  const [sure, setSure] = useState(false);
  const action = useAction();
  const open = () =>
    void action.run(async () => {
      if (!name.trim() || !sure) throw new ApiError("Type your name and tick the box.", null);
      if (!reason.trim()) throw new ApiError("Say why the paper is being unlocked.", null);
      const result = await unlockPaper(engagementId, {
        name: name.trim(),
        reason: reason.trim(),
        confirm: sure,
      });
      onUpdate(result, "Paper unlocked. The preparer must sign it again.");
    });
  return (
    <div className="max-w-2xl space-y-2 border-t pt-2" role="group" aria-label="Unlock">
      <h3 className="font-medium">This paper is approved and locked</h3>
      <p className="text-sm text-slate-600">
        Balances, confirmations, settings and every other record are read-only. Unlocking is
        kept with your name, the reason and the time. The signatures and the signed copy stay.
      </p>
      <Tick checked={sure} onChange={setSure}>
        I am unlocking this approved paper.
      </Tick>
      <TextField
        id="unlock-reason"
        label="Reason for unlocking (needed)"
        rows={2}
        max={2000}
        value={reason}
        onChange={setReason}
      />
      <TextField
        id="unlock-name"
        label="Your name to unlock (typed, identity not checked)"
        max={100}
        value={name}
        onChange={setName}
      />
      <button type="button" className={BUTTON_PLAIN} disabled={action.busy} onClick={open}>
        Unlock the paper
      </button>
      <ErrorMessage error={action.error} />
    </div>
  );
}

function Link({ to, children }: { to: Exclude<Route, { name: "not-found" }>; children: ReactNode }) {
  return (
    <a className="text-sm underline" href={href(to)}>
      {children}
    </a>
  );
}

const PHASE_STATUS = {
  done: ["Done", "bg-green-100 text-green-800"],
  in_progress: ["In progress", "bg-amber-100 text-amber-800"],
  not_started: ["Not started", "bg-slate-100 text-slate-600"],
} as const;

/** The planning or completion sections as the paper holds them, each with its answers. */
function PhaseSummary({ engagementId, sections }: { engagementId: string; sections: PaperPhaseSection[] }) {
  return (
    <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200">
      {sections.map((section) => {
        const [label, look] = PHASE_STATUS[section.status];
        return (
          <li key={section.key} className="px-4 py-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="font-medium">{section.title}</span>{" "}
                <span className="text-xs text-slate-500">({section.standard})</span>
              </div>
              <div className="flex items-center gap-3">
                <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${look}`}>{label}</span>
                <a
                  className="text-sm underline"
                  href={href({ name: "section", id: engagementId, key: section.key as SectionKey })}
                >
                  Open
                </a>
              </div>
            </div>
            {section.recorded_by && (
              <p className="text-xs text-slate-500">
                Last saved by {section.recorded_by} (identity not checked)
                {section.recorded_at ? `, ${formatTime(section.recorded_at)}` : ""}
              </p>
            )}
            {section.status !== "not_started" && (
              <details className="mt-1">
                <summary className="cursor-pointer text-sm text-slate-600">Show answers</summary>
                <dl className="mt-2 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
                  {section.lines.map(([question, answer]) => (
                    <Fragment key={question}>
                      <dt className="text-slate-500">{question}</dt>
                      <dd className="whitespace-pre-wrap">{answer}</dd>
                    </Fragment>
                  ))}
                </dl>
              </details>
            )}
          </li>
        );
      })}
    </ul>
  );
}

function Document({ id, first }: { id: string; first: Paper }) {
  const [paper, setPaper] = useState(first);
  const [framework, setFramework] = useState(first.content.accounting_framework?.body ?? "");
  const [reportDate, setReportDate] = useState(first.content.report_date?.body ?? "");
  const [scope, setScope] = useState(first.content.scope?.body ?? "");
  const [conclusion, setConclusion] = useState(first.content.conclusion?.body ?? "");
  const [reviewTexts, setReviewTexts] = useState<Record<ReviewTextKind, string>>({
    significant_matters: first.content.significant_matters?.body ?? "",
    discussions: first.content.discussions?.body ?? "",
    inconsistencies: first.content.inconsistencies?.body ?? "",
    risk_assessment: first.content.risk_assessment?.body ?? "",
    sa705_impact: first.content.sa705_impact?.body ?? "",
  });
  const [message, setMessage] = useState("");
  const update: Update = (next, text) => {
    setPaper(next);
    setMessage(text);
  };

  const { content, signatures } = paper;
  const unsaved =
    framework !== (content.accounting_framework?.body ?? "") ||
    reportDate !== (content.report_date?.body ?? "") ||
    scope !== (content.scope?.body ?? "") ||
    conclusion !== (content.conclusion?.body ?? "") ||
    REVIEW_TEXTS.some(([kind]) => reviewTexts[kind] !== (content[kind]?.body ?? ""));
  // Signatures come newest first. The latest signed copy and any review of it.
  const prepared = signatures.find((s) => s.action === "prepared") ?? null;
  const reviewed = signatures.find((s) => prepared && s.prepared_id === prepared.id) ?? null;
  const results = content.tie_out.years.flatMap((y) => y.checks.map((c) => c.result));
  const count = (result: string) => results.filter((r) => r === result).length;
  const answered = content.exceptions.items.filter((f) => f.response).length;
  const waiting = signatures[0]?.action === "prepared" ? signatures[0] : null;
  const approvedNow = signatures[0]?.action === "approved" ? signatures[0] : null;
  const locked = signatures[0]?.action === "approved" || signatures[0]?.action === "quality_approved";
  const hasSigned = signatures.some((s) => s.action === "prepared");
  // By name, so a copy saved before sections were added keeps its own numbering.
  const number = (name: string) => content.sections.indexOf(name) + 1;
  const at = (name: string) => ({ number: number(name), title: name });

  return (
    <div className="space-y-4">
      <p className={`rounded px-3 py-2 font-medium ${STATE_TEXT[paper.state][1]}`}>
        {STATE_TEXT[paper.state][0]}
      </p>
      <div className="flex flex-wrap gap-2">
        <a className={BUTTON_PLAIN} href={pdfUrl(id, "current")} download>
          Download draft PDF (as it is now)
        </a>
        {hasSigned && (
          <a className={BUTTON_PLAIN} href={pdfUrl(id, "signed")} download>
            Download signed PDF
          </a>
        )}
      </div>
      {message && <Success>{message}</Success>}

      <Section {...at("Header and scope")}>
        <p className="text-sm">
          {content.header.client_name}, engagement {content.header.reference}.{" "}
          {content.header.periods
            .map(
              (p) =>
                `${YEAR_NAME[p.kind]} ended ${formatDate(p.reporting_date)}, book balance ${
                  p.book_balance === null ? "not entered" : formatMoney(p.book_balance)
                }`,
            )
            .join(". ")}
          .
        </p>
        {(content.header.client_address || content.header.audit_type) && (
          <p className="text-sm">
            {content.header.audit_type &&
              `Type of audit: ${AUDIT_TYPE_NAME[content.header.audit_type as AuditType] ?? content.header.audit_type}. `}
            {content.header.client_address && `Client address: ${content.header.client_address}.`}
          </p>
        )}
        <div>
          <h3 className="text-sm font-medium">
            Conclusion, stated early (also in section {content.sections.length})
          </h3>
          <p className="max-h-40 overflow-auto text-sm whitespace-pre-wrap" data-testid="early-conclusion">
            {content.conclusion?.body ?? "No conclusion has been saved."}
          </p>
          {content.conclusion?.source === "ai" && (
            <p className="text-xs text-amber-900">AI draft, not yet saved by the auditor as their own.</p>
          )}
        </div>
        {content.ageing_method && (
          <div>
            <h3 className="text-sm font-medium">How Schedule III ages are counted</h3>
            <ul className="list-disc pl-5 text-sm">
              {content.ageing_method.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
          </div>
        )}
        <DetailEditor
          engagementId={id}
          kind="accounting_framework"
          label="Accounting framework"
          saved={content.accounting_framework}
          text={framework}
          onText={setFramework}
          onUpdate={update}
        />
        <dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-[auto_1fr]">
          <dt className="text-slate-500">Materiality</dt>
          <dd>{content.materiality ? formatMoney(content.materiality.body) : "Not recorded"}</dd>
          <dt className="text-slate-500">Performance materiality</dt>
          <dd>
            {content.performance_materiality
              ? formatMoney(content.performance_materiality.body)
              : "Not recorded"}
          </dd>
          <dt className="text-slate-500">Risk assessment</dt>
          <dd className="whitespace-pre-wrap">{content.risk_assessment?.body ?? "Not recorded"}</dd>
        </dl>
        <p className="text-xs text-slate-500">
          Materiality and the risk assessment are recorded in Planning:{" "}
          <Link to={{ name: "section", id, key: "materiality" }}>Materiality</Link> ·{" "}
          <Link to={{ name: "section", id, key: "risk_response" }}>Risks and planned response</Link>
        </p>
        <DetailEditor
          engagementId={id}
          kind="report_date"
          label="Report date"
          saved={content.report_date}
          text={reportDate}
          onText={setReportDate}
          onUpdate={update}
        />
        <p className="text-sm">
          Preparer: {prepared ? `${prepared.name} (identity not checked)` : "not signed"} ·
          Reviewer:{" "}
          {reviewed
            ? `${reviewed.name} (identity not checked): ${
                reviewed.action === "approved" ? "approved" : "returned, not approved"
              }`
            : "not reviewed"}
        </p>
        <div>
          <h3 className="text-sm font-medium">Pending matters</h3>
          {content.open_items.length === 0 ? (
            <p className="text-sm">None found by the module.</p>
          ) : (
            <ul aria-label="Pending matters" className="list-disc pl-5 text-sm">
              {content.open_items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          )}
        </div>
        <TextEditor
          engagementId={id}
          kind="scope"
          label="Scope"
          saved={content.scope}
          text={scope}
          onText={setScope}
          onUpdate={update}
        />
      </Section>
      <Section {...at("Objective and standards")}>
        <p className="text-sm">{content.objective.objective}</p>
        <ul className="list-disc pl-5 text-sm">
          {content.objective.standards.map((line) => (
            <li key={line}>{line}</li>
          ))}
        </ul>
      </Section>
      {content.phases && (
        <Section {...at("Planning")}>
          <PhaseSummary engagementId={id} sections={content.phases.planning} />
        </Section>
      )}
      <Section {...at("Total checks (tie-out)")}>
        <p className="text-sm">
          Checks passed: {count("passed")} · failed: {count("failed")} · not checked:{" "}
          {count("not_checked")}
        </p>
        <Link to={{ name: "checks", id }}>Open total checks</Link>
      </Section>
      <Section {...at("Procedure cards")}>
        <h3 className="text-sm font-medium">Tests run by the module</h3>
        <ul aria-label="Tests run by the module" className="space-y-1 text-sm">
          {content.automatic_procedures.map((card) => (
            <li key={card.title}>
              <span className="font-medium">{card.title}.</span>{" "}
              {card.standard && <span>Standard: {card.standard} </span>}
              {card.performed}{" "}
              {card.results.join(" ")}
            </li>
          ))}
        </ul>
        <p className="text-sm">
          Procedure cards recorded by the auditor: {content.procedures.filter((c) => !c.current.withdrawn).length}
        </p>
        <Link to={{ name: "procedures", id }}>Open procedure cards</Link>
      </Section>
      <Section {...at("Ageing and customer analysis")}>
        <p className="text-sm text-slate-600">{content.ageing.citation}</p>
        <ul className="text-sm">
          {content.ageing.statutory.years.map((y) => (
            <li key={y.kind}>
              {YEAR_NAME[y.kind]}: {formatMoney(y.total_in_tables.amount)} in Schedule III tables.{" "}
              {y.disclosure_status}
            </li>
          ))}
        </ul>
        {content.ageing.top_customers[0] && (
          <p className="text-sm">
            Largest current-year customer: {content.ageing.top_customers[0].party_code},{" "}
            {formatMoney(content.ageing.top_customers[0].current.net)}
            {content.ageing.top_customers[0].current.share_percent
              ? ` (${content.ageing.top_customers[0].current.share_percent}%)`
              : ""}
            . Flags for balances over 3 years: {content.ageing.over_three_years.length}.
          </p>
        )}
        <Link to={{ name: "schedule-iii", id, year: "current" }}>Open Schedule III ageing</Link>
      </Section>
      <Section {...at("Confirmations")}>
        <p className="text-sm">
          Customers: {content.confirmations.summary.customers} · chosen:{" "}
          {content.confirmations.summary.chosen} · still needing work:{" "}
          {content.confirmations.summary.needs_work}
        </p>
        <p className="text-sm text-slate-600">{content.confirmations.note}</p>
        <Link to={{ name: "confirmations", id, show: "all", page: 1 }}>Open confirmations</Link>
      </Section>
      <Section {...at("Exceptions")}>
        <p className="text-sm">
          Exception flags: {content.exceptions.items.length} · with a response: {answered} ·
          other exceptions: {content.exceptions.other.length}
        </p>
        <Link to={{ name: "exceptions", id, year: null, code: null, page: 1 }}>
          Open exceptions
        </Link>
      </Section>
      <Section {...at("Underlying register")}>
        <p className="text-sm">
          {content.header.periods
            .map((p) => `${YEAR_NAME[p.kind]}: bills ${content.register[p.kind]?.length ?? 0}`)
            .join(" · ")}
          . The PDF lists every bill.
        </p>
        <Link to={{ name: "bills", id, year: "current", customer: null, page: 1 }}>Open bills</Link>
      </Section>
      {content.phases && (
        <Section {...at("Completion")}>
          <PhaseSummary engagementId={id} sections={content.phases.completion} />
        </Section>
      )}
      <Section {...at("Conclusion")}>
        <p className="text-sm text-slate-600">{content.not_decided}</p>
        {content.review_attention && (
          <div>
            <h3 className="text-sm font-medium">For the reviewer: matters the app found</h3>
            {content.review_attention.length === 0 ? (
              <p className="text-sm">None.</p>
            ) : (
              <ul aria-label="Matters for the reviewer" className="list-disc pl-5 text-sm">
                {content.review_attention.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            )}
            <p className="text-xs text-slate-500">
              This is not a complete list of significant matters or judgments. Write yours
              below, or write None.
            </p>
          </div>
        )}
        {REVIEW_TEXTS.map(([kind, label]) => (
          <TextEditor
            key={kind}
            engagementId={id}
            kind={kind}
            label={label}
            saved={content[kind] ?? null}
            text={reviewTexts[kind]}
            onText={(text) => setReviewTexts((old) => ({ ...old, [kind]: text }))}
            onUpdate={update}
          />
        ))}
        <TextEditor
          engagementId={id}
          kind="conclusion"
          label="Conclusion"
          saved={content.conclusion}
          text={conclusion}
          onText={setConclusion}
          onUpdate={update}
        />
        <AiPanel engagementId={id} paper={paper} onText={setConclusion} onUpdate={update} />
        <div className="border-t pt-2">
          <h3 className="text-sm font-medium">Unfinished items</h3>
          {content.open_items.length === 0 ? (
            <p className="text-sm">
              None found by the module. This does not show that the work is complete.
            </p>
          ) : (
            <ul aria-label="Unfinished items" className="list-disc pl-5 text-sm">
              {content.open_items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          )}
        </div>
      </Section>

      <section className={`${CARD} space-y-3`} aria-labelledby="signoff-heading">
        <h2 id="signoff-heading" className="text-lg font-medium">
          Sign-off
        </h2>
        <p className="text-sm text-slate-600">
          There is no sign-in. A signature here is a typed name and does not prove who signed.
        </p>
        {paper.state !== "signed" && !locked && (
          <SignForm engagementId={id} paper={paper} unsaved={unsaved} onUpdate={update} />
        )}
        {waiting && (
          <ReviewForm
            key={waiting.id}
            engagementId={id}
            preparedId={waiting.id}
            changed={paper.state !== "signed"}
            blocked={paper.blockers.length > 0}
            pending={content.open_items.length > 0}
            onUpdate={update}
          />
        )}
        {approvedNow && (
          <QualityForm key={approvedNow.id} engagementId={id} approvedId={approvedNow.id} onUpdate={update} />
        )}
        {locked && <UnlockForm engagementId={id} onUpdate={update} />}
        {signatures.length > 0 && (
          <ol aria-label="Signature history, newest first" className="space-y-1 text-sm">
            {signatures.map((signature) => (
              <li key={signature.id}>
                <span className="font-medium">{ACTION_TEXT[signature.action]}:</span>{" "}
                {signature.name} ({signature.identity}), {formatTime(signature.signed_at)}
                {signature.reviewed && (
                  <span className="block whitespace-pre-wrap">Reviewed: {signature.reviewed}</span>
                )}
                {signature.note && (
                  <span className="block whitespace-pre-wrap">Note: {signature.note}</span>
                )}
              </li>
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}

export function PaperPage({ id }: { id: string }) {
  const engagement = useLoad(id, () => getEngagement(id));
  const paper = useLoad(id, () => getPaper(id));
  // Raised to read the paper again from the start.
  const [version, setVersion] = useState(0);

  if (engagement.error !== null) {
    return <LoadFailed error={engagement.error} onRetry={engagement.retry} />;
  }
  if (!engagement.data) return <Loading what="the engagement" />;

  return (
    <div className="space-y-4">
      <EngagementHeading engagement={engagement.data} title="Working paper" />
      <button
        type="button"
        className={BUTTON_PLAIN}
        onClick={() => {
          setVersion((n) => n + 1);
          paper.retry();
        }}
      >
        Reload paper
      </button>
      {paper.error !== null && <LoadFailed error={paper.error} onRetry={paper.retry} />}
      {!paper.data && paper.error === null && <Loading what="the paper" />}
      {paper.data && <Document key={`${id} ${version}`} id={id} first={paper.data} />}
    </div>
  );
}
