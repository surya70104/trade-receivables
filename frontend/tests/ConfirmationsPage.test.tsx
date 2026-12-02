import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";
import { href, parseRoute } from "../src/router";
import { ENGAGEMENT, ID, type Reply, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}`;
const list = (query = "limit=100&offset=0") => `GET /api/engagements/${ID}/confirmations?${query}`;
const CHOOSE = `POST /api/engagements/${ID}/confirmations`;
const STEP = `POST /api/engagements/${ID}/confirmations/conf-1/entries`;

const confirmation = (changes: Record<string, unknown> = {}) => ({
  id: "conf-1",
  selection: { reason: "Largest balance", method: "By value", recorded_at: "2026-04-01" },
  book_amount: "40000.00",
  status: "selected",
  needs_work: true,
  reply_necessary: null,
  replied_amount: null,
  difference: null,
  alerts: [],
  allowed_actions: ["sent", "refused", "withdrawn"],
  history: [],
  ...changes,
});

const customer = (made: unknown = null) => ({
  party_code: "C001",
  party_name: "Made-up Traders",
  in_customer_list: true,
  bills: 2,
  positive: "41000.00",
  credit: "-1000.00",
  net: "40000.00",
  confirmation: made,
});

const page = (made: unknown = null, chosen = made ? 1 : 0) =>
  answer({
    reporting_date: "2026-03-31",
    summary: {
      customers: 1,
      chosen,
      needs_work: chosen,
      by_status: {},
      chosen_positive_net: chosen ? "40000.00" : "0.00",
      positive_net_total: "40000.00",
      chosen_percent: chosen ? "100.00" : null,
    },
    total: 1,
    limit: 100,
    offset: 0,
    customers: [customer(made)],
  });

/** The list answers with each state in turn, then keeps giving the last one. */
function turns(...replies: Reply[]): Reply {
  let used = 0;
  return () => replies[Math.min(used++, replies.length - 1)]!();
}

function open(routes: Record<string, Reply> = {}) {
  const server = backend({ [GET]: () => answer(ENGAGEMENT), [list()]: () => page(), ...routes });
  window.location.hash = `#/engagements/${ID}/confirmations`;
  render(<App />);
  return server;
}

const card = async () => within(await screen.findByRole("article"));

/** Opens the choice form, says why and how, and sends it. */
function chooseWithReason(inside: ReturnType<typeof within>) {
  fireEvent.click(inside.getByRole("button", { name: "Choose for confirmation" }));
  fireEvent.change(inside.getByLabelText("Why this customer was chosen"), {
    target: { value: " Largest balance " },
  });
  fireEvent.change(inside.getByLabelText(/Selection method/), {
    target: { value: "By value" },
  });
  fireEvent.click(inside.getByRole("button", { name: "Add to the list" }));
}
const set = (inside: ReturnType<typeof within>, label: string | RegExp, value: string) =>
  fireEvent.change(inside.getByLabelText(label), { target: { value } });

async function startStep(action: string) {
  const inside = await card();
  fireEvent.click(inside.getByRole("button", { name: "Record next step" }));
  set(inside, "What happened?", action);
  return inside;
}

const waiting = () =>
  confirmation({
    status: "waiting",
    reply_necessary: false,
    allowed_actions: ["reply", "follow_up", "no_reply"],
  });

describe("confirmations screen", () => {
  it("shows each customer's balance and says what the screen does not do", async () => {
    open();

    const inside = await card();

    expect(screen.queryByText("Provisional: not confirmed by a CA.")).not.toBeInTheDocument();
    expect(screen.getByText(/does not send anything/)).toBeInTheDocument();
    expect(inside.getByRole("heading")).toHaveTextContent("C001: Made-up Traders");
    expect(inside.getByText("Not chosen")).toBeInTheDocument();
    expect(inside.getByText(/all bills together\) ₹40,000.00/)).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Confirmation summary" })).toHaveTextContent(
      "Chosen does not mean confirmed.",
    );
  });

  it("chooses a customer and then reads the totals again", async () => {
    const server = open({
      [list()]: turns(
        () => page(),
        () => page(confirmation()),
      ),
      [CHOOSE]: () => answer(confirmation(), 201),
    });
    const inside = await card();

    chooseWithReason(inside);

    expect(await screen.findByText("C001 added to the confirmation list.")).toBeInTheDocument();
    expect(await screen.findByText("Chosen, not sent")).toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Confirmation summary" })).toHaveTextContent(
      "(100.00%)",
    );
    expect(JSON.parse(String(server.sent(CHOOSE)[0]?.init?.body))).toEqual({
      recorded_by: "Asha Made-up",
      party_code: "C001",
      selection_reason: "Largest balance",
      selection_method: "By value",
    });
  });

  it("offers only the steps the backend allows and chooses none", async () => {
    open({ [list()]: () => page(confirmation()) });
    const inside = await card();

    fireEvent.click(inside.getByRole("button", { name: "Record next step" }));

    const select = inside.getByLabelText("What happened?");
    expect(select).toHaveValue("");
    expect(
      within(select)
        .getAllByRole("option")
        .map((o) => o.getAttribute("value")),
    ).toEqual(["", "sent", "refused", "withdrawn"]);
  });

  it("will not record a request without the control tick and the other answers", async () => {
    const server = open({ [list()]: () => page(confirmation()) });
    const inside = await startStep("sent");
    expect(inside.getByRole("checkbox")).not.toBeChecked();
    set(inside, "Date it happened", "2026-04-05");
    set(inside, "Type of request", "positive");
    set(inside, "What you sent, to whom and how", "Letter");

    fireEvent.click(inside.getByRole("button", { name: "Save step" }));

    expect(await inside.findByRole("alert")).toHaveTextContent(
      "Still needed: whether a reply is necessary, the control tick box.",
    );
    expect(server.sent(STEP)).toHaveLength(0);
  });

  it("records a sent request with only that step's fields", async () => {
    const server = open({
      [list()]: turns(
        () => page(confirmation()),
        () => page(waiting()),
      ),
      [STEP]: () => answer(waiting(), 201),
    });
    const inside = await startStep("sent");
    set(inside, "Date it happened", "2026-04-05");
    set(inside, "Type of request", "positive");
    set(inside, /Is a written reply/, "no");
    fireEvent.click(inside.getByRole("checkbox"));
    set(inside, "What you sent, to whom and how", "  Letter  ");

    fireEvent.click(inside.getByRole("button", { name: "Save step" }));

    expect(await screen.findByText("Step saved for C001.")).toBeInTheDocument();
    expect(await screen.findByText("Sent, waiting")).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(STEP)[0]?.init?.body))).toEqual({
      recorded_by: "Asha Made-up",
      action: "sent",
      happened_on: "2026-04-05",
      note: "Letter",
      request_type: "positive",
      reply_necessary: false,
      control_confirmed: true,
    });
  });

  it("sends the reply amount as typed text and clears answers when the step changes", async () => {
    const server = open({
      [list()]: () => page(waiting()),
      [STEP]: () => answer(waiting(), 201),
    });
    const inside = await startStep("reply");
    set(inside, "Balance the customer gave, in ₹", "1.00");
    set(inside, "What happened?", "no_reply");
    set(inside, "What happened?", "reply");
    expect(inside.getByLabelText("Balance the customer gave, in ₹")).toHaveValue("");
    expect(inside.getByText(/spoken answer is not a confirmation/)).toBeInTheDocument();

    set(inside, "Date it happened", "2026-04-10");
    set(inside, "Balance the customer gave, in ₹", "35000.10");
    set(inside, /straight to you/, "yes");
    set(inside, "How the reply came and what it said", "Signed letter");
    fireEvent.click(inside.getByRole("button", { name: "Save step" }));

    expect(await screen.findByText("Step saved for C001.")).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(STEP)[0]?.init?.body))).toEqual({
      recorded_by: "Asha Made-up",
      action: "reply",
      happened_on: "2026-04-10",
      note: "Signed letter",
      amount: "35000.10",
      direct: true,
    });
  });

  it("keeps what was typed when the backend refuses", async () => {
    open({
      [list()]: () => page(waiting()),
      [STEP]: () => answer({ detail: "The date cannot be in the future." }, 409),
    });
    const inside = await startStep("no_reply");
    set(inside, "Date it happened", "2099-01-01");
    set(inside, "What happened", "nothing came");

    fireEvent.click(inside.getByRole("button", { name: "Save step" }));

    expect(await inside.findByRole("alert")).toHaveTextContent("cannot be in the future");
    expect(inside.getByLabelText("What happened")).toHaveValue("nothing came");
    expect(screen.queryByText("Step saved for C001.")).not.toBeInTheDocument();
  });

  it("shows the difference, what still needs attention and the history", async () => {
    open({
      [list()]: () =>
        page(
          confirmation({
            status: "difference",
            replied_amount: "35000.00",
            difference: "-5000.00",
            alerts: ["Investigate this difference."],
            history: [
              {
                action: "reply",
                happened_on: "2026-04-10",
                note: "<img src=x>",
                outcome: null,
                amount: "35000.00",
                direct: true,
                reply_necessary: null,
                recorded_at: "2026-11-30T10:15:00+05:30",
              },
            ],
          }),
        ),
    });
    const inside = await card();

    expect(inside.getByText("Different amount")).toBeInTheDocument();
    expect(inside.getByText(/minus the books: -₹5,000.00/)).toBeInTheDocument();
    expect(inside.getByRole("list", { name: "What still needs attention" })).toHaveTextContent(
      "Investigate this difference.",
    );
    fireEvent.click(inside.getByRole("button", { name: "Show history (1)" }));
    const history = inside.getByRole("list", { name: /Confirmation history/ });
    expect(history).toHaveTextContent("Reply received on 10 Apr 2026: customer gave ₹35,000.00");
    expect(history).toHaveTextContent("<img src=x>");
    expect(document.querySelector("img")).toBeNull();
  });

  it("does not leave old figures up when reading again fails after a save", async () => {
    open({
      [list()]: turns(
        () => page(),
        () => answer({ detail: "The database cannot be reached." }, 503),
      ),
      [CHOOSE]: () => answer(confirmation(), 201),
    });
    const inside = await card();

    chooseWithReason(inside);

    expect(await screen.findByRole("alert")).toHaveTextContent("database cannot be reached");
    expect(screen.queryByRole("article")).not.toBeInTheDocument();
  });

  it("filters through the address", async () => {
    const filtered = list("limit=100&offset=0&show=needs_work");
    const server = open({ [filtered]: () => page(confirmation()) });
    await card();

    fireEvent.change(screen.getByLabelText("Show"), { target: { value: "needs_work" } });

    expect(await screen.findByText("Chosen, not sent")).toBeInTheDocument();
    expect(server.sent(filtered)).toHaveLength(1);
    expect(window.location.hash).toContain("show=needs_work");
  });

  it("keeps the filter in the address and refuses odd ones", () => {
    const route = { name: "confirmations", id: ID, show: "selected", page: 2 } as const;
    expect(parseRoute(href(route))).toEqual(route);
    expect(parseRoute(`#/engagements/${ID}/confirmations?show=x&page=-1`)).toEqual({
      name: "confirmations",
      id: ID,
      show: "all",
      page: 1,
    });
  });

  it("is reachable from the engagement screen", async () => {
    backend({ [GET]: () => answer(ENGAGEMENT), [list()]: () => page() });
    window.location.hash = `#/engagements/${ID}`;
    render(<App />);

    fireEvent.click(await screen.findByRole("link", { name: "Confirmations" }));

    expect(await screen.findByRole("article")).toBeInTheDocument();
  });
});

describe("selection reasons", () => {
  it("will not choose a customer without saying why and how", async () => {
    const server = open();
    const inside = await card();
    fireEvent.click(inside.getByRole("button", { name: "Choose for confirmation" }));

    fireEvent.click(inside.getByRole("button", { name: "Add to the list" }));

    expect(await inside.findByRole("alert")).toHaveTextContent("why this customer was chosen and how");
    expect(server.sent(CHOOSE)).toHaveLength(0);
  });

  it("lets an earlier choice record them once", async () => {
    const SELECTION = `POST /api/engagements/${ID}/confirmations/conf-1/selection`;
    const server = open({
      [list()]: () => page(confirmation({ selection: null })),
      [SELECTION]: () => answer(confirmation(), 201),
    });
    const inside = await card();
    expect(inside.getByText(/how this customer was chosen: not recorded/)).toBeInTheDocument();
    set(inside, "Why this customer was chosen", "Old choice");
    set(inside, /Selection method/, "Judgment");

    fireEvent.click(inside.getByRole("button", { name: "Record why and how" }));

    expect(await screen.findByText("Selection recorded for C001.")).toBeInTheDocument();
    expect(server.sent(SELECTION)[0]?.init?.body).toBe(
      '{"selection_reason":"Old choice","selection_method":"Judgment","recorded_by":"Asha Made-up"}',
    );
  });
});

describe("negative requests", () => {
  async function negative() {
    const server = open({
      [list()]: () => page(confirmation()),
      [STEP]: () => answer(waiting(), 201),
    });
    const inside = await startStep("sent");
    set(inside, "Date it happened", "2026-04-05");
    set(inside, "Type of request", "negative");
    set(inside, "What you sent, to whom and how", "Letter");
    fireEvent.click(inside.getByRole("checkbox", { name: /I control this request/ }));
    return { server, inside };
  }
  const save = (inside: ReturnType<typeof within>) =>
    fireEvent.click(inside.getByRole("button", { name: "Save step" }));

  it("will not be the only procedure without all four conditions", async () => {
    const { server, inside } = await negative();
    set(inside, /only substantive audit procedure/, "yes");
    fireEvent.click(inside.getByRole("checkbox", { name: /risk is assessed as low/ }));

    save(inside);

    expect(await inside.findByRole("alert")).toHaveTextContent("all four conditions");
    expect(server.sent(STEP)).toHaveLength(0);
  });

  it("asks no necessary-reply question and sends the four conditions", async () => {
    const { server, inside } = await negative();
    expect(inside.queryByLabelText(/Is a written reply/)).not.toBeInTheDocument();
    set(inside, /only substantive audit procedure/, "yes");
    for (const label of [/assessed as low/, /many small/, /very low rate/, /would ignore/]) {
      fireEvent.click(inside.getByRole("checkbox", { name: label }));
    }

    save(inside);

    expect(await screen.findByText("Step saved for C001.")).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(STEP)[0]?.init?.body))).toEqual({
      recorded_by: "Asha Made-up",
      action: "sent",
      happened_on: "2026-04-05",
      note: "Letter",
      request_type: "negative",
      only_substantive: true,
      low_risk_and_controls: true,
      many_small_similar: true,
      low_exception_rate: true,
      no_reason_to_disregard: true,
      control_confirmed: true,
    });
  });

  it("never calls silence a confirmation, and shows an undelivered request", async () => {
    open({
      [list()]: () => page(confirmation({ status: "no_disagreement", needs_work: false })),
    });

    expect(
      await screen.findByText("No disagreement received (not a confirmation)"),
    ).toBeInTheDocument();
  });
});
