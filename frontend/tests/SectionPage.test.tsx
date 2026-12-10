import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it } from "vitest";

import { App } from "../src/App";
import { setActor } from "../src/actor";
import { parseRoute } from "../src/router";
import { suggestedMateriality } from "../src/pages/SectionPage";
import { ENGAGEMENT, ID, type Reply, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}`;
const LIST = `GET /api/engagements/${ID}/audit-sections`;
const save = (key: string) => `POST /api/engagements/${ID}/audit-sections/${key}`;

const field = (key: string, label: string, kind: string, extra: Record<string, unknown> = {}) => ({
  key,
  label,
  kind,
  required: true,
  help: "",
  options: [],
  required_if: null,
  ...extra,
});

const ACCEPTANCE = {
  key: "acceptance",
  phase: "planning",
  title: "Engagement acceptance",
  standard: "SA 220; SA 210",
  purpose: "Decide whether to accept.",
  fields: [
    field("independence", "Independence confirmed", "yes_no"),
    field("concern", "Any concern", "yes_no"),
    field("details", "Details of the concern", "long", { required: false, required_if: ["concern", "yes"] }),
    field("decision_date", "Date of decision", "date"),
  ],
  current: null,
  history: [],
};

const RISK = {
  key: "risk_response",
  phase: "planning",
  title: "Risks and planned response",
  standard: "SA 315; SA 330",
  purpose: "Assess risk.",
  fields: [
    field("existence", "Existence", "risk", { help: "The amounts are real." }),
    field("cut_off", "Cut-off", "risk", { help: "Right year." }),
  ],
  current: null,
  history: [],
};

const LETTER = {
  key: "engagement_letter",
  phase: "planning",
  title: "Engagement letter",
  standard: "SA 210",
  purpose: "Agree terms.",
  fields: [field("covers_report", "Gives the form of the report", "tick"), field("fees", "Fees", "text", { required: false })],
  current: { status: "done", recorded_by: "Asha", recorded_at: "2026-04-02T10:00:00+05:30", answers: { covers_report: true } },
  history: [{ status: "done", recorded_by: "Asha", recorded_at: "2026-04-02T10:00:00+05:30" }],
};

const list = (sections: unknown[] = [ACCEPTANCE, LETTER, RISK]) => ({ note: "Entered by the auditor.", sections });

function open(key: string, routes: Record<string, Reply> = {}) {
  const server = backend({ [GET]: () => answer(ENGAGEMENT), [LIST]: () => answer(list()), ...routes });
  window.location.hash = `#/engagements/${ID}/section/${key}`;
  render(<App />);
  return server;
}

const body = (server: ReturnType<typeof backend>, key: string) =>
  JSON.parse(String(server.sent(save(key))[0]?.init?.body));

describe("planning and completion sections", () => {
  beforeEach(() => setActor("Asha"));

  it("reads only known section addresses", () => {
    expect(parseRoute(`#/engagements/${ID}/section/acceptance`)).toEqual({ name: "section", id: ID, key: "acceptance" });
    expect(parseRoute(`#/engagements/${ID}/section/nonsense`)).toEqual({ name: "not-found" });
  });

  it("asks for details only when a concern is raised, and saves as typed", async () => {
    const server = open("acceptance", { [save("acceptance")]: () => answer(list(), 201) });
    await screen.findByRole("heading", { name: "Engagement acceptance" });

    expect(screen.queryByLabelText(/Details of the concern/)).not.toBeInTheDocument();
    fireEvent.click(within(screen.getByRole("radiogroup", { name: "Any concern" })).getByRole("radio", { name: "Yes" }));
    expect(screen.getByLabelText(/Details of the concern/)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Details of the concern/), { target: { value: "Resolved." } });
    fireEvent.click(within(screen.getByRole("radiogroup", { name: "Independence confirmed" })).getByRole("radio", { name: "Yes" }));
    expect(screen.getByText("3 of 4 required answers given")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Save as in progress" }));

    await waitFor(() => expect(server.sent(save("acceptance"))).toHaveLength(1));
    expect(body(server, "acceptance")).toEqual({
      answers: { concern: "yes", details: "Resolved.", independence: "yes" },
      status: "in_progress",
      recorded_by: "Asha",
    });
    expect(await screen.findByText(/Saved as in progress/)).toBeInTheDocument();
  });

  it("does not send the answer to a question that is hidden again", async () => {
    const server = open("acceptance", { [save("acceptance")]: () => answer(list(), 201) });
    await screen.findByRole("heading", { name: "Engagement acceptance" });
    const concern = within(screen.getByRole("radiogroup", { name: "Any concern" }));
    fireEvent.click(concern.getByRole("radio", { name: "Yes" }));
    fireEvent.change(screen.getByLabelText(/Details of the concern/), { target: { value: "Gone" } });
    fireEvent.click(concern.getByRole("radio", { name: "No" }));
    fireEvent.click(screen.getByRole("button", { name: "Save and mark done" }));

    await waitFor(() => expect(server.sent(save("acceptance"))).toHaveLength(1));
    expect(body(server, "acceptance").answers).toEqual({ concern: "no" });
    expect(body(server, "acceptance").status).toBe("done");
  });

  it("shows the backend's refusal and keeps the answers", async () => {
    open("acceptance", {
      [save("acceptance")]: () => answer({ detail: "Nothing was saved. To mark this section done, answer: Date of decision." }, 400),
    });
    await screen.findByRole("heading", { name: "Engagement acceptance" });
    fireEvent.click(screen.getByRole("button", { name: "Save and mark done" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("answer: Date of decision");
    expect(screen.getAllByText("Answer needed")).toHaveLength(3);
  });

  it("records a risk level and response for each assertion", async () => {
    const server = open("risk_response", { [save("risk_response")]: () => answer(list(), 201) });
    await screen.findByRole("heading", { name: "Risks and planned response" });

    fireEvent.click(within(screen.getByRole("radiogroup", { name: "Existence risk" })).getByRole("radio", { name: "high" }));
    fireEvent.change(screen.getByLabelText("Existence planned response"), { target: { value: "Confirm balances." } });
    fireEvent.click(screen.getByRole("button", { name: "Save as in progress" }));

    await waitFor(() => expect(server.sent(save("risk_response"))).toHaveLength(1));
    expect(body(server, "risk_response").answers).toEqual({
      existence: { level: "high", response: "Confirm balances." },
    });
  });

  it("keeps both the level and the response when they change together", async () => {
    const server = open("risk_response", { [save("risk_response")]: () => answer(list(), 201) });
    await screen.findByRole("heading", { name: "Risks and planned response" });

    act(() => {
      within(screen.getByRole("radiogroup", { name: "Cut-off risk" })).getByRole("radio", { name: "medium" }).click();
      fireEvent.change(screen.getByLabelText("Cut-off planned response"), { target: { value: "Test cut-off." } });
    });
    fireEvent.click(screen.getByRole("button", { name: "Save as in progress" }));

    await waitFor(() => expect(server.sent(save("risk_response"))).toHaveLength(1));
    expect(body(server, "risk_response").answers).toEqual({
      cut_off: { level: "medium", response: "Test cut-off." },
    });
  });

  it("shows saved ticks, status and version history", async () => {
    open("engagement_letter");
    await screen.findByRole("heading", { name: "Engagement letter" });

    expect(screen.getByRole("checkbox", { name: "Gives the form of the report" })).toBeChecked();
    expect(screen.getByText("Fees")).toBeInTheDocument();
    expect(screen.getByText("Optional")).toBeInTheDocument();
    expect(within(screen.getByRole("main")).getByText(/Planning · Step 1\.2$/)).toBeInTheDocument();
    expect(screen.getAllByText("Done").length).toBeGreaterThan(0);
  });

  it("refuses to save without a typed name", async () => {
    window.localStorage.clear();
    const server = open("acceptance");
    await screen.findByRole("heading", { name: "Engagement acceptance" });
    fireEvent.click(screen.getByRole("button", { name: "Save as in progress" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Type your name");
    expect(server.sent(save("acceptance"))).toHaveLength(0);
  });

  it("works out benchmark × percentage in paise without rounding errors", () => {
    expect(suggestedMateriality("10000000.00", "1")).toBe("100000.00");
    expect(suggestedMateriality("12345.67", "2.5")).toBe("308.64");
    expect(suggestedMateriality("100", "0")).toBeNull();
    expect(suggestedMateriality("abc", "1")).toBeNull();
  });
});
