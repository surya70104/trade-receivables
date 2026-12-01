import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";
import { ENGAGEMENT, ID, type Reply, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}`;
const LIST = `GET /api/engagements/${ID}/procedures`;
const ADD = `POST /api/engagements/${ID}/procedures`;
const CHANGE = `POST /api/engagements/${ID}/procedures/card-1/versions`;
const ATTACH = `POST /api/engagements/${ID}/procedures/card-1/evidence`;

const version = {
  title: "Agree ledger",
  objective: "Check completeness",
  work_done: "Compared totals",
  finding: "",
  outcome: "no_exception",
  done_by: "Asha",
  test_date: "2026-04-05",
  evidence_examined: "Ledger extract",
  standard: "SA 500 (made-up)",
  withdrawn: false,
  saved_at: "2026-12-01T10:15:00+05:30",
};

const card = (changes: Record<string, unknown> = {}) => ({
  id: "card-1",
  number: 1,
  current: version,
  history: [version],
  evidence: [],
  ...changes,
});

function open(routes: Record<string, Reply> = {}) {
  const server = backend({
    [GET]: () => answer(ENGAGEMENT),
    [LIST]: () => answer({ procedures: [card()] }),
    ...routes,
  });
  window.location.hash = `#/engagements/${ID}/procedures`;
  render(<App />);
  return server;
}

const set = (label: string | RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

describe("procedure cards screen", () => {
  it("shows each card and says names are not checked", async () => {
    open();

    const shown = within(await screen.findByRole("article"));

    expect(shown.getByRole("heading")).toHaveTextContent("Card 1: Agree ledger");
    expect(shown.getByText("No exception")).toBeInTheDocument();
    expect(shown.getByText(/identity not checked/)).toBeInTheDocument();
  });

  it("will not save an exception without saying what was found", async () => {
    const server = open();
    await screen.findByRole("article");
    click("Add procedure card");
    set("Test name", "Cut-off");
    set(/Objective/, "Check dates");
    set("Work done", "Looked at bills");
    set("Date of the test", "2026-04-06");
    set("Evidence examined (name the bills or items tested)", " Invoices ");
    set(/Standard this test follows/, "SA 505");
    set("Result", "exception");
    set("Your name (typed, not checked)", "Asha");

    click("Save card");

    expect(await screen.findByRole("alert")).toHaveTextContent("Still needed: what was found.");
    expect(server.sent(ADD)).toHaveLength(0);
  });

  it("adds a card and reads the list again", async () => {
    const server = open({ [ADD]: () => answer(card({ number: 2 }), 201) });
    await screen.findByRole("article");
    click("Add procedure card");
    expect(screen.getByLabelText("Result")).toHaveValue("");
    set("Test name", " Cut-off ");
    set(/Objective/, "Check dates");
    set("Work done", "Looked at bills");
    set("Date of the test", "2026-04-06");
    set("Evidence examined (name the bills or items tested)", " Invoices ");
    set(/Standard this test follows/, " SA 505 ");
    set("Result", "not_completed");
    set("Your name (typed, not checked)", "Asha");

    click("Save card");

    expect(await screen.findByText("Card 2 saved.")).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(ADD)[0]?.init?.body))).toEqual({
      title: "Cut-off",
      objective: "Check dates",
      work_done: "Looked at bills",
      finding: "",
      outcome: "not_completed",
      test_date: "2026-04-06",
      evidence_examined: "Invoices",
      standard: "SA 505",
      done_by: "Asha",
      withdrawn: false,
    });
    expect(server.sent(LIST)).toHaveLength(2);
  });

  it("asks for the name again when a card is changed", async () => {
    const server = open({ [CHANGE]: () => answer(card(), 201) });
    await screen.findByRole("article");

    click("Change card");

    expect(screen.getByLabelText("Test name")).toHaveValue("Agree ledger");
    expect(screen.getByLabelText("Your name (typed, not checked)")).toHaveValue("");
    click("Save card");
    expect(await screen.findByRole("alert")).toHaveTextContent("your name");
    expect(server.sent(CHANGE)).toHaveLength(0);
  });

  it("attaches a file with the name of who added it", async () => {
    const server = open({ [ATTACH]: () => answer(card(), 201) });
    await screen.findByRole("article");
    const file = new File(["made-up"], "note.txt", { type: "text/plain" });
    fireEvent.change(screen.getByLabelText(/Evidence file/), { target: { files: [file] } });
    set("Added by (typed, not checked)", "Asha");

    click("Attach file");

    expect(await screen.findByText("File attached to card 1.")).toBeInTheDocument();
    const sent = server.sent(ATTACH)[0]?.init?.body as FormData;
    expect(sent.get("added_by")).toBe("Asha");
    expect((sent.get("file") as File).name).toBe("note.txt");
  });

  it("links to saved evidence as a download", async () => {
    open({
      [LIST]: () =>
        answer({
          procedures: [
            card({
              evidence: [
                { id: "file-1", file_name: "letter.pdf", size: 2048, added_by: "Asha" },
              ],
            }),
          ],
        }),
    });

    const link = await screen.findByRole("link", { name: "letter.pdf" });

    expect(link).toHaveAttribute("href", `/api/engagements/${ID}/evidence/file-1`);
    expect(link).toHaveAttribute("download");
  });
});

describe("test date and evidence", () => {
  it("will not save a card without them", async () => {
    const server = open();
    await screen.findByRole("article");
    click("Add procedure card");
    set("Test name", "Cut-off");
    set(/Objective/, "Check dates");
    set("Work done", "Looked at bills");
    set(/Standard this test follows/, "SA 505");
    set("Result", "no_exception");
    set("Your name (typed, not checked)", "Asha");

    click("Save card");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Still needed: the test date, the evidence examined.",
    );
    expect(server.sent(ADD)).toHaveLength(0);
  });

  it("says when an earlier card did not record them", async () => {
    const old = { ...version, test_date: null, evidence_examined: null };
    open({ [LIST]: () => answer({ procedures: [card({ current: old, history: [old] })] }) });

    const shown = within(await screen.findByRole("article"));

    expect(shown.getAllByText("not recorded")).toHaveLength(2);
  });
});
