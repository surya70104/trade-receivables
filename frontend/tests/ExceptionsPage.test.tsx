import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";
import { href, parseRoute } from "../src/router";
import { ENGAGEMENT, ID, type Reply, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}`;
const list = (query = "limit=100&offset=0") => `GET /api/engagements/${ID}/exceptions?${query}`;
const SAVE = `POST /api/engagements/${ID}/exception-responses`;
const HISTORY = `GET /api/engagements/${ID}/exception-responses?bill_id=bill-1&code=E03`;

const response = (status: "follow_up" | "reviewed", note: string) => ({
  status,
  note,
  created_at: "2026-11-30T10:15:00+05:30",
});

const flag = (changes: Record<string, unknown> = {}) => ({
  code: "E03",
  title: "Credit balance",
  message: "Credit balance: review what it is.",
  period: "current",
  bill_id: "bill-1",
  party_code: "007",
  party_name: "Example Agencies",
  ledger: null,
  bill_number: "CR-001",
  bill_date: "2025-11-30",
  amount: "-1500.00",
  response: null,
  response_count: 0,
  ...changes,
});

const page = (flags: unknown[], total = flags.length) =>
  answer({ counts: { E03: 1, E01: 0 }, total, limit: 100, offset: 0, exceptions: flags });

function open(routes: Record<string, Reply> = {}, query = "") {
  const server = backend({
    [GET]: () => answer(ENGAGEMENT),
    [list()]: () => page([flag()]),
    ...routes,
  });
  window.location.hash = `#/engagements/${ID}/exceptions${query}`;
  render(<App />);
  return server;
}

const card = async () => within(await screen.findByRole("article"));

async function write(status: string, note: string) {
  const inside = await card();
  fireEvent.click(inside.getByRole("button", { name: /Add response|Change response/ }));
  fireEvent.change(inside.getByLabelText("Your response"), { target: { value: status } });
  fireEvent.change(inside.getByLabelText("Note"), { target: { value: note } });
  fireEvent.click(inside.getByRole("button", { name: "Save response" }));
  return inside;
}

describe("exceptions screen", () => {
  it("shows each flag as unanswered, marked provisional", async () => {
    open();

    const inside = await card();

    expect(screen.queryByText("Provisional: not confirmed by a CA.")).not.toBeInTheDocument();
    expect(inside.getByRole("heading")).toHaveTextContent("E03 Credit balance: 007, bill CR-001");
    expect(inside.getByText("No response")).toBeInTheDocument();
    expect(inside.getByText(/-₹1,500.00/)).toHaveTextContent("ledger not given");
    expect(inside.getByRole("link", { name: /see this customer's bills/ })).toHaveAttribute(
      "href",
      `#/engagements/${ID}/bills?customer=007`,
    );
    expect(screen.getByRole("option", { name: "E03 Credit balance (1)" })).toBeInTheDocument();
  });

  it("saves a response with its note and status, and keeps the flag", async () => {
    const server = open({
      [SAVE]: () =>
        answer({ bill_id: "bill-1", code: "E03", responses: [response("follow_up", "Ask")] }, 201),
    });

    const inside = await write("follow_up", "  Ask  ");

    expect(await inside.findByText("Response saved.")).toBeInTheDocument();
    expect(inside.getByText("Ask")).toBeInTheDocument();
    expect(inside.queryByText("No response")).not.toBeInTheDocument();
    expect(inside.getByRole("button", { name: "Change response" })).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(SAVE)[0]?.init?.body))).toEqual({
      recorded_by: "Asha Made-up",
      bill_id: "bill-1",
      code: "E03",
      status: "follow_up",
      note: "Ask",
    });
    expect(screen.getByRole("article")).toBeInTheDocument();
  });

  it.each([
    ["", "a note"],
    ["reviewed", "   "],
  ])("does not send an incomplete response %j %j", async (status, note) => {
    const server = open();

    const inside = await write(status, note);

    expect(await inside.findByRole("alert")).toHaveTextContent("Choose a response and write");
    expect(server.sent(SAVE)).toHaveLength(0);
  });

  it("keeps what was typed when saving fails", async () => {
    open({ [SAVE]: () => answer({ detail: "This bill does not have that flag." }, 409) });

    const inside = await write("reviewed", "my note");

    expect(await inside.findByRole("alert")).toHaveTextContent("does not have that flag");
    expect(inside.getByLabelText("Note")).toHaveValue("my note");
    expect(inside.queryByText("Response saved.")).not.toBeInTheDocument();
    expect(inside.getByText("No response")).toBeInTheDocument();
  });

  it("shows the history, newest first", async () => {
    open({
      [list()]: () =>
        page([flag({ response: response("reviewed", "newer"), response_count: 2 })]),
      [HISTORY]: () =>
        answer({
          bill_id: "bill-1",
          code: "E03",
          responses: [response("reviewed", "newer"), response("follow_up", "older")],
        }),
    });
    const inside = await card();

    fireEvent.click(inside.getByRole("button", { name: "Show history (2)" }));

    const items = within(await inside.findByRole("list")).getAllByRole("listitem");
    expect(items.map((li) => li.textContent?.slice(0, 5))).toEqual(["newer", "older"]);
    fireEvent.click(inside.getByRole("button", { name: "Hide history" }));
    expect(inside.queryByRole("list")).not.toBeInTheDocument();
  });

  it("shows a note as plain text", async () => {
    open({
      [list()]: () =>
        page([flag({ response: response("reviewed", "<img src=x>"), response_count: 1 })]),
    });

    const inside = await card();

    expect(inside.getByText("<img src=x>")).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull();
  });

  it("filters by year and type through the address", async () => {
    const filtered = list("limit=100&offset=0&period=prior&code=E03");
    const server = open({
      [list("limit=100&offset=0&period=prior")]: () => page([flag({ period: "prior" })]),
      [filtered]: () => page([]),
    });
    await card();

    fireEvent.change(screen.getByLabelText("Year"), { target: { value: "prior" } });
    await screen.findByText(/Previous year ·/);
    fireEvent.change(screen.getByLabelText("Type of flag"), { target: { value: "E03" } });

    expect(await screen.findByText(/No flags for this choice/)).toBeInTheDocument();
    expect(server.sent(filtered)).toHaveLength(1);
    expect(window.location.hash).toContain("year=prior&code=E03");
  });

  it("keeps filters in the address and refuses odd ones", () => {
    const route = { name: "exceptions", id: ID, year: "current", code: "E08", page: 2 } as const;
    expect(parseRoute(href(route))).toEqual(route);
    expect(parseRoute(`#/engagements/${ID}/exceptions?code=E10`)).toMatchObject({ code: "E10" });
    expect(parseRoute(`#/engagements/${ID}/exceptions?year=x&code=E99`)).toEqual({
      name: "exceptions",
      id: ID,
      year: null,
      code: null,
      page: 1,
    });
    expect(parseRoute(`#/engagements/${ID}/checks`)).toEqual({ name: "checks", id: ID });
  });

  it("shows no flags when loading fails", async () => {
    open({ [list()]: () => answer({}, 502) });

    expect(await screen.findByRole("alert")).toHaveTextContent("status 502");
    expect(screen.queryByRole("article")).not.toBeInTheDocument();
    expect(screen.queryByText(/No flags for this choice/)).not.toBeInTheDocument();
  });
});

describe("stage A2 exceptions", () => {
  it("marks a missing due date as information", async () => {
    open({
      [list()]: () => page([flag({ code: "E08", title: "No due date", severity: "information" })]),
    });

    expect((await card()).getByText("Information")).toBeInTheDocument();
  });

  it("lists exceptions that are not about one bill, with where to clear them", async () => {
    const other = (code: string, party_code: string | null) => ({
      code,
      title: `Title ${code}`,
      message: "Made-up message.",
      period: "current",
      party_code,
      party_name: null,
      difference: "-0.01",
      explained: false,
    });
    open({
      [list()]: () =>
        answer({
          counts: { E09: 1, E10: 1 },
          total: 0,
          limit: 100,
          offset: 0,
          exceptions: [],
          other_exceptions: [other("E09", null), other("E10", "C001")],
        }),
    });

    expect(await screen.findByRole("link", { name: "open total checks" })).toHaveAttribute(
      "href",
      `#/engagements/${ID}/checks`,
    );
    expect(screen.getByRole("link", { name: "open confirmations" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "E09 Book-to-bill mismatch (1)" })).toBeInTheDocument();
    expect(screen.queryByText(/No flags for this choice/)).not.toBeInTheDocument();
  });
});
