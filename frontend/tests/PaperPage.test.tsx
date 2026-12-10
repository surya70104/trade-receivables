import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";
import { href, parseRoute } from "../src/router";
import { ENGAGEMENT, ID, type Reply, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}`;
const PAPER = `GET /api/engagements/${ID}/paper`;
const TEXTS = `POST /api/engagements/${ID}/paper/texts`;
const SIGN = `POST /api/engagements/${ID}/paper/sign`;
const REVIEW = `POST /api/engagements/${ID}/paper/review`;
const QUALITY = `POST /api/engagements/${ID}/paper/quality-review`;
const UNLOCK = `POST /api/engagements/${ID}/paper/unlock`;
const TEXTS_URL = `POST /api/engagements/${ID}/paper/texts`;
const PREVIEW = `GET /api/engagements/${ID}/paper/ai-preview`;
const DRAFT = `POST /api/engagements/${ID}/paper/ai-draft`;

const SECTIONS = [
  "Header and scope",
  "Objective and standards",
  "Total checks (tie-out)",
  "Procedure cards",
  "Ageing and customer analysis",
  "Confirmations",
  "Exceptions",
  "Underlying register",
  "Conclusion",
];

const text = (body: string, source: "auditor" | "ai" = "auditor") => ({
  body,
  source,
  model: source === "ai" ? "claude-opus-5-5" : null,
  saved_by: "Asha",
});

const content = (changes: Record<string, unknown> = {}) => ({
  sections: SECTIONS,
  header: {
    client_name: "Made-up Client",
    reference: "DEMO-1",
    periods: [{ kind: "current", reporting_date: "2026-03-31", book_balance: "1000.00" }],
  },
  accounting_framework: null,
  ageing_method: ["Made-up age rule"],
  report_date: null,
  scope: null,
  objective: { objective: "To record the work.", standards: ["SA 505"] },
  tie_out: { years: [{ kind: "current", checks: [{ result: "passed" }, { result: "failed" }] }] },
  procedures: [],
  automatic_procedures: [
    { title: "Exception checks", performed: "Each bill was tested.", results: ["1 flag."] },
  ],
  ageing: {
    citation: "Schedule III Division II.",
    statutory: {
      years: [
        {
          kind: "current",
          total_in_tables: { bills: 1, amount: "1000.00" },
          disclosure_status: "Not ready for disclosure.",
        },
      ],
    },
    top_customers: [],
    over_three_years: [],
  },
  confirmations: { note: "Nothing is sent.", summary: { customers: 1, chosen: 0, needs_work: 0 } },
  exceptions: { items: [{ response: null }], other: [] },
  register: { current: [{}] },
  conclusion: text("Made-up conclusion"),
  not_decided: "No provision is decided.",
  open_items: ["Total checks that failed: 1"],
  ...changes,
});

const signature = (action: string, id: number, name: string) => ({
  id,
  action,
  name,
  identity: "Name typed, identity not checked",
  note: "",
  content_hash: "a".repeat(64),
  prepared_id: action === "prepared" ? null : 1,
  signed_at: "2026-12-01T10:15:00+05:30",
});

const paper = (changes: Record<string, unknown> = {}) => ({
  state: "draft",
  content: content(),
  content_hash: "a".repeat(64),
  blockers: [],
  signatures: [],
  ai: { available: false, model: "claude-opus-5-5", reason: "The AI draft is off: no key." },
  ...changes,
});

const SIGNED = paper({ state: "signed", signatures: [signature("prepared", 1, "Asha")] });

function open(routes: Record<string, Reply> = {}) {
  const server = backend({
    [GET]: () => answer(ENGAGEMENT),
    [PAPER]: () => answer(paper()),
    ...routes,
  });
  window.location.hash = `#/engagements/${ID}/paper`;
  render(<App />);
  return server;
}

const ready = () => screen.findByText("Draft. Not signed.");
const type = (label: string | RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const click = (name: string | RegExp) => fireEvent.click(screen.getByRole("button", { name }));
const signForm = () => within(screen.getByRole("form", { name: "Sign as preparer" }));

describe("working paper screen", () => {
  it("shows nine sections, the unfinished items and that signatures are not checked", async () => {
    open();
    await ready();

    for (const [index, name] of SECTIONS.entries()) {
      expect(screen.getByRole("heading", { name: `${index + 1}. ${name}` })).toBeInTheDocument();
    }
    expect(screen.getByRole("list", { name: "Unfinished items" })).toHaveTextContent(
      "Total checks that failed: 1",
    );
    expect(screen.getByText(/does not prove who signed/)).toBeInTheDocument();
    expect(screen.getByText("Checks passed: 1 · failed: 1 · not checked: 0")).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Tests run by the module" })).toHaveTextContent(
      "Exception checks. Each bill was tested. 1 flag.",
    );
    expect(screen.getByText("Schedule III Division II.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "How Schedule III ages are counted" })).toBeInTheDocument();
    expect(screen.getByText("Made-up age rule")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Download draft PDF/ })).toHaveAttribute(
      "href",
      `/api/engagements/${ID}/paper/pdf?version=current`,
    );
    expect(screen.queryByRole("link", { name: "Download signed PDF" })).not.toBeInTheDocument();
  });

  it("fills each name box with the name typed at the top", async () => {
    open();
    await ready();

    expect(screen.getByLabelText("Your name, to save the conclusion")).toHaveValue("Asha Made-up");
    expect(screen.getByLabelText("Your name, to save the scope")).toHaveValue("Asha Made-up");
  });

  it("saves the conclusion with a name", async () => {
    const server = open({
      [TEXTS]: () => answer(paper({ content: content({ conclusion: text("New words") }) }), 201),
    });
    await ready();

    type("Conclusion", "  New words ");
    type("Your name, to save the conclusion", "Asha");
    click("Save conclusion");

    expect(await screen.findByText("Conclusion saved.")).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(TEXTS)[0]?.init?.body))).toEqual({
      kind: "conclusion",
      body: "New words",
      saved_by: "Asha",
    });
    expect(screen.getByLabelText("Conclusion")).toHaveValue("New words");
    // A message beside the button, so the save is seen without scrolling to the top.
    expect(screen.getByText("✓ Saved just now")).toBeInTheDocument();
    type("Conclusion", "New words, edited");
    expect(screen.queryByText("✓ Saved just now")).not.toBeInTheDocument();
  });

  it("will not sign while typed text is unsaved", async () => {
    open();
    await ready();

    type("Conclusion", "Changed but not saved");

    expect(signForm().getByRole("button", { name: "Sign as preparer" })).toBeDisabled();
    expect(signForm().getByText(/Save your text first/)).toBeInTheDocument();
  });

  it("will not sign without every tick and a name", async () => {
    const server = open();
    await ready();
    type(/Preparer's name/, "Asha");
    fireEvent.click(screen.getByLabelText(/I have read the whole paper/));

    click("Sign as preparer");

    expect(await signForm().findByRole("alert")).toHaveTextContent("tick each box");
    expect(server.sent(SIGN)).toHaveLength(0);
  });

  it("signs the version that was read", async () => {
    const server = open({ [SIGN]: () => answer(SIGNED, 201) });
    await ready();
    type(/Preparer's name/, " Asha ");
    fireEvent.click(screen.getByLabelText(/I have read the whole paper/));
    fireEvent.click(screen.getByLabelText(/I have seen the 1 unfinished item/));
    type("Your evaluation of the pending matters", " Considered ");

    click("Sign as preparer");

    expect(await screen.findByText("Paper signed as preparer.")).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(SIGN)[0]?.init?.body))).toEqual({
      name: "Asha",
      content_hash: "a".repeat(64),
      confirm: true,
      acknowledge_open_items: true,
      evaluation: "Considered",
    });
    expect(screen.getByRole("link", { name: "Download signed PDF" })).toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "Sign as preparer" })).not.toBeInTheDocument();
  });

  it("needs a reason to return, and sends the review of that signature", async () => {
    const server = open({
      [PAPER]: () => answer(SIGNED),
      [REVIEW]: () =>
        answer(
          paper({
            state: "returned",
            signatures: [signature("returned", 2, "Ravi"), signature("prepared", 1, "Asha")],
          }),
          201,
        ),
    });
    await screen.findByRole("group", { name: "Review" });
    type(/Reviewer's name/, "Ravi");
    fireEvent.click(screen.getByLabelText("I have read the signed copy."));

    click("Return to preparer");
    expect(await screen.findByText("Say why you are returning the paper.")).toBeInTheDocument();
    expect(server.sent(REVIEW)).toHaveLength(0);
    type(/Review note/, "Add scope");
    click("Return to preparer");

    expect(await screen.findByText("Paper returned.")).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(REVIEW)[0]?.init?.body))).toEqual({
      prepared_id: 1,
      name: "Ravi",
      decision: "returned",
      note: "Add scope",
      reviewed: "",
      confirm: true,
    });
  });

  it("cannot approve a paper that changed after signing", async () => {
    open({
      [PAPER]: () =>
        answer(
          paper({
            state: "changed_since_signed",
            signatures: [signature("prepared", 1, "Asha")],
          }),
        ),
    });

    expect(await screen.findByRole("button", { name: "Approve" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Return to preparer" })).toBeEnabled();
  });

  it("keeps the AI off without a key but shows what would be sent", async () => {
    open({
      [PREVIEW]: () =>
        answer({ ai: paper().ai, instructions: "Rules here", data: { open_items: [] } }),
    });
    await ready();

    expect(screen.getByText("The AI draft is off: no key.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Write AI draft" })).not.toBeInTheDocument();
    click("See what would be sent to the AI");
    expect(await screen.findByText(/Rules here/)).toHaveTextContent('"open_items": []');
  });

  it("asks the AI only after the tick, and marks the draft", async () => {
    const ai = { available: true, model: "claude-opus-5-5", reason: null };
    const server = open({
      [PAPER]: () => answer(paper({ ai })),
      [DRAFT]: () =>
        answer(paper({ ai, content: content({ conclusion: text("From AI", "ai") }) }), 201),
    });
    await ready();
    type("Your name, to ask for the draft", "Asha");

    click("Write AI draft");
    expect(await screen.findByText(/tick the box to send the figures/)).toBeInTheDocument();
    expect(server.sent(DRAFT)).toHaveLength(0);
    fireEvent.click(screen.getByLabelText(/Send these figures to the Claude API/));
    click("Write AI draft");

    expect(await screen.findByText("AI draft.")).toBeInTheDocument();
    expect(screen.getByLabelText("Conclusion")).toHaveValue("From AI");
  });

  it("says the local AI can be wrong and asks for a tick before using it", async () => {
    const ai = { provider: "local", available: true, model: "llama3.2:3b", reason: null };
    const server = open({
      [PAPER]: () => answer(paper({ ai })),
      [DRAFT]: () =>
        answer(paper({ ai, content: content({ conclusion: text("From local AI", "ai") }) }), 201),
    });
    await ready();

    expect(screen.getByText(/can still be wrong. Check the whole draft/)).toBeInTheDocument();
    expect(screen.queryByText(/Claude API/)).not.toBeInTheDocument();
    type("Your name, to ask for the draft", "Asha");
    click("Write AI draft");
    expect(await screen.findByText("Type your name and tick the box.")).toBeInTheDocument();
    expect(server.sent(DRAFT)).toHaveLength(0);
    fireEvent.click(screen.getByLabelText(/Write a draft with the AI on this computer/));
    click("Write AI draft");

    expect(await screen.findByText("AI draft.")).toBeInTheDocument();
    expect(screen.getByLabelText("Conclusion")).toHaveValue("From local AI");
  });

  it("lists matters for the reviewer and has a place for each record", async () => {
    open({
      [PAPER]: () =>
        answer(
          paper({
            content: content({
              review_attention: ["Confirmation C001: a misstatement is recorded."],
              significant_matters: text("Made-up judgment"),
              discussions: null,
              inconsistencies: null,
            }),
          }),
        ),
    });
    await ready();

    expect(screen.getByRole("list", { name: "Matters for the reviewer" })).toHaveTextContent(
      "a misstatement is recorded",
    );
    expect(screen.getByLabelText("Significant matters and judgments")).toHaveValue("Made-up judgment");
    expect(screen.getByLabelText(/Discussions of significant matters/)).toHaveValue("");
    expect(screen.getByLabelText(/Information that disagrees/)).toHaveValue("");
    expect(screen.getByText(/not a complete list of significant matters/)).toBeInTheDocument();
  });

  it("lets the quality reviewer sign after the reviewer, and shows the lock", async () => {
    const approved = paper({
      state: "approved",
      signatures: [signature("approved", 2, "Ravi"), signature("prepared", 1, "Asha")],
    });
    const done = paper({
      state: "quality_approved",
      signatures: [
        signature("quality_approved", 3, "Meera"),
        signature("approved", 2, "Ravi"),
        signature("prepared", 1, "Asha"),
      ],
    });
    const server = open({ [PAPER]: () => answer(approved), [QUALITY]: () => answer(done, 201) });
    await screen.findByRole("group", { name: "Quality review" });
    expect(screen.getByText("This paper is approved and locked")).toBeInTheDocument();
    expect(screen.queryByRole("form", { name: "Sign as preparer" })).not.toBeInTheDocument();
    type(/Quality reviewer's name/, "Meera");
    fireEvent.click(screen.getByLabelText("I have read the approved signed copy."));

    click("Quality approve");
    expect(await screen.findByText("Write what you reviewed before approving.")).toBeInTheDocument();
    expect(server.sent(QUALITY)).toHaveLength(0);
    type(/What you reviewed as quality reviewer/, "Cards and the signed PDF");
    click("Quality approve");

    expect(await screen.findByText("Quality review approved.")).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(QUALITY)[0]?.init?.body))).toEqual({
      approved_id: 2,
      name: "Meera",
      decision: "approved",
      note: "",
      reviewed: "Cards and the signed PDF",
      confirm: true,
    });
    expect(screen.getByText("Approved by quality reviewer:")).toBeInTheDocument();
  });

  it("unlocks only with a name, a tick and a reason", async () => {
    const locked = paper({
      state: "quality_approved",
      signatures: [
        signature("quality_approved", 3, "Meera"),
        signature("approved", 2, "Ravi"),
        signature("prepared", 1, "Asha"),
      ],
    });
    const opened = paper({
      state: "unlocked",
      signatures: [signature("unlocked", 4, "Ravi"), ...locked.signatures],
    });
    const server = open({ [PAPER]: () => answer(locked), [UNLOCK]: () => answer(opened, 201) });
    await screen.findByRole("group", { name: "Unlock" });

    click("Unlock the paper");
    expect(await screen.findByText("Type your name and tick the box.")).toBeInTheDocument();
    type(/Your name to unlock/, "Ravi");
    fireEvent.click(screen.getByLabelText("I am unlocking this approved paper."));
    click("Unlock the paper");
    expect(await screen.findByText("Say why the paper is being unlocked.")).toBeInTheDocument();
    expect(server.sent(UNLOCK)).toHaveLength(0);
    type(/Reason for unlocking/, "A figure was wrong");
    click("Unlock the paper");

    expect(await screen.findByText(/Paper unlocked/)).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(UNLOCK)[0]?.init?.body))).toEqual({
      name: "Ravi",
      reason: "A figure was wrong",
      confirm: true,
    });
  });

  it("shows materiality and risk as recorded in Planning, with links to change them", async () => {
    open({
      [PAPER]: () =>
        answer(
          paper({
            content: content({
              materiality: text("150000.00"),
              risk_assessment: text("Medium risk. Made-up."),
            }),
          }),
        ),
    });
    await ready();

    expect(screen.getByText("₹1,50,000.00")).toBeInTheDocument();
    expect(screen.getByText("Medium risk. Made-up.")).toBeInTheDocument();
    expect(screen.queryByLabelText("Materiality (in rupees)")).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Materiality" })).toHaveAttribute(
      "href",
      `#/engagements/${ID}/section/materiality`,
    );
  });

  it("numbers the planning and completion sections when the paper has them", async () => {
    const phase = (key: string, title: string) => ({
      key,
      title,
      standard: "SA 210",
      status: "done",
      recorded_by: "Asha",
      recorded_at: "2026-04-02T10:00:00+05:30",
      lines: [["Letter reference", "EL-1"]],
    });
    const withPhases = [...SECTIONS.slice(0, 2), "Planning", ...SECTIONS.slice(2, 8), "Completion", "Conclusion"];
    open({
      [PAPER]: () =>
        answer(
          paper({
            content: content({
              sections: withPhases,
              phases: {
                planning: [phase("engagement_letter", "Engagement letter")],
                completion: [phase("representation", "Management representation")],
              },
            }),
          }),
        ),
    });
    await ready();

    expect(screen.getByRole("heading", { name: /3\. Planning/ })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /10\. Completion/ })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: /11\. Conclusion/ })).toBeInTheDocument();
    expect(within(screen.getByRole("main")).getByText("Engagement letter")).toBeInTheDocument();
    expect(screen.getAllByText("EL-1")).toHaveLength(2);
  });

  it("shows no paper when loading fails", async () => {
    open({ [PAPER]: () => answer({ detail: "The database cannot be reached." }, 503) });

    expect(await screen.findByRole("alert")).toHaveTextContent("database cannot be reached");
    expect(screen.queryByRole("button", { name: "Sign as preparer" })).not.toBeInTheDocument();
  });

  it("has addresses and links from the engagement screen", async () => {
    for (const name of ["paper", "procedures"] as const) {
      expect(parseRoute(href({ name, id: ID }))).toEqual({ name, id: ID });
    }
    backend({ [GET]: () => answer(ENGAGEMENT), [PAPER]: () => answer(paper()) });
    window.location.hash = `#/engagements/${ID}`;
    render(<App />);

    expect(await screen.findByRole("link", { name: "Procedure cards" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("link", { name: "Working paper" }));

    expect(await ready()).toBeInTheDocument();
  });
});

describe("section 1 details", () => {
  it("saves the framework and report date as typed, with a name", async () => {
    const server = open({
      [TEXTS]: () =>
        answer(paper({ content: content({ report_date: text("2026-06-30") }) }), 201),
    });
    await ready();
    expect(screen.getByLabelText("Accounting framework")).toHaveValue("");
    type("Report date", "2026-06-30");
    type("Your name, to save the report date", "Asha");

    click("Save report date");

    expect(await screen.findByText("Report date saved.")).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(TEXTS)[0]?.init?.body))).toEqual({
      kind: "report_date",
      body: "2026-06-30",
      saved_by: "Asha",
    });
  });

  it("shows preparer, reviewer and pending matters", async () => {
    open({
      [PAPER]: () =>
        answer(
          paper({
            state: "approved",
            signatures: [signature("approved", 2, "Ravi"), signature("prepared", 1, "Asha")],
          }),
        ),
    });

    expect(await screen.findByText(/Preparer: Asha \(identity not checked\)/)).toHaveTextContent(
      "Reviewer: Ravi (identity not checked): approved",
    );
    expect(screen.getByRole("list", { name: "Pending matters" })).toHaveTextContent(
      "Total checks that failed: 1",
    );
  });

  it("will not sign while a typed detail is unsaved", async () => {
    open();
    await ready();

    type("Accounting framework", "Typed only");

    expect(signForm().getByRole("button", { name: "Sign as preparer" })).toBeDisabled();
  });
});

describe("sign-off controls", () => {
  const BLOCK = "Confirmation C001: the different amount is not investigated (SA 505 paragraph 14).";

  it("lists what blocks signing and disables the button", async () => {
    open({ [PAPER]: () => answer(paper({ blockers: [BLOCK] })) });
    await ready();

    expect(screen.getByRole("list", { name: "Items that block signing" })).toHaveTextContent(BLOCK);
    expect(signForm().getByRole("button", { name: "Sign as preparer" })).toBeDisabled();
  });

  it("wants words about pending matters, not only a tick", async () => {
    const server = open();
    await ready();
    type(/Preparer's name/, "Asha");
    fireEvent.click(screen.getByLabelText(/I have read the whole paper/));
    fireEvent.click(screen.getByLabelText(/I have seen the 1 unfinished item/));

    click("Sign as preparer");

    expect(await signForm().findByRole("alert")).toHaveTextContent("evaluation of the pending");
    expect(server.sent(SIGN)).toHaveLength(0);
  });

  it("wants to know what was reviewed before approving", async () => {
    const server = open({ [PAPER]: () => answer(SIGNED) });
    await screen.findByRole("group", { name: "Review" });
    type(/Reviewer's name/, "Ravi");
    fireEvent.click(screen.getByLabelText("I have read the signed copy."));

    click("Approve");

    expect(await screen.findByText("Write what you reviewed before approving.")).toBeInTheDocument();
    expect(server.sent(REVIEW)).toHaveLength(0);
  });

  it("wants a review note to approve while matters are pending", async () => {
    const server = open({ [PAPER]: () => answer(SIGNED) });
    await screen.findByRole("group", { name: "Review" });
    type(/Reviewer's name/, "Ravi");
    type(/What you reviewed/, "The signed PDF");
    fireEvent.click(screen.getByLabelText("I have read the signed copy."));

    click("Approve");

    expect(await screen.findByText(/write why the paper can be approved/)).toBeInTheDocument();
    expect(server.sent(REVIEW)).toHaveLength(0);
  });

  it("cannot approve while something blocks", async () => {
    open({
      [PAPER]: () =>
        answer(
          paper({
            state: "signed",
            blockers: [BLOCK],
            signatures: [signature("prepared", 1, "Asha")],
          }),
        ),
    });

    expect(await screen.findByRole("button", { name: "Approve" })).toBeDisabled();
  });
});
