import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";
import { href, parseRoute } from "../src/router";
import { ENGAGEMENT, ID, type Reply, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}`;
const bills = (query: string) => `GET /api/engagements/${ID}/bills?${query}`;
const CURRENT = bills("period=current&limit=100&offset=0");

const BILL = {
  id: "b1",
  party_code: "C001",
  party_name: "Made-up Traders",
  in_customer_list: true,
  ledger: "Sundry Debtors",
  bill_number: "INV-001",
  bill_date: "2025-04-15",
  amount: "125000.50",
  due_date: "2025-05-15",
  no_due_date_agreed: null,
  transaction_date: null,
  current_status: "non_current",
  unbilled: false,
  disputed: true,
  credit_quality: "significant_increase",
  secured: null,
};
const UNKNOWN = {
  ...BILL,
  id: "b2",
  party_code: "X999",
  party_name: null,
  in_customer_list: false,
  ledger: null,
  bill_number: null,
  bill_date: null,
  amount: "-1500.00",
};

const page = (rows: unknown[], total = rows.length) =>
  answer({ total, limit: 100, offset: 0, bills: rows });

function open(routes: Record<string, Reply>, query = "") {
  const server = backend({ [GET]: () => answer(ENGAGEMENT), ...routes });
  window.location.hash = `#/engagements/${ID}/bills${query}`;
  render(<App />);
  return server;
}

describe("addresses", () => {
  it.each(["C001", "X Y&Z#1?=%+", "ABC / 7"])("keeps the customer code %j intact", (code) => {
    const route = { name: "bills", id: ID, year: "prior", customer: code, page: 3 } as const;

    expect(parseRoute(href(route))).toEqual(route);
  });

  it("falls back safely for odd values", () => {
    expect(parseRoute(`#/engagements/${ID}/bills?year=next&page=-2&customer=%20%20`)).toEqual({
      name: "bills",
      id: ID,
      year: "current",
      customer: null,
      page: 1,
    });
    expect(parseRoute(`#/engagements/${ID}/customers?page=abc`)).toEqual({
      name: "customers",
      id: ID,
      page: 1,
    });
    expect(parseRoute(`#/engagements/${ID}/ageing`)).toEqual({ name: "not-found" });
  });
});

describe("bills screen", () => {
  it("shows each bill as saved, marking blanks and unknown customers", async () => {
    open({ [CURRENT]: () => page([BILL, UNKNOWN]) });

    const known = await screen.findByRole("row", { name: /C001/ });
    expect(known).toHaveTextContent("Made-up Traders");
    expect(known).toHaveTextContent("15 Apr 2025");
    expect(known).toHaveTextContent("₹1,25,000.50");
    const unknown = screen.getByRole("row", { name: /X999/ });
    expect(unknown).toHaveTextContent("not in customer list");
    expect(unknown).toHaveTextContent("-₹1,500.00");
    expect(within(unknown).getAllByText("blank")).toHaveLength(3);
    expect(screen.getByText("Showing 1 to 2 of 2 bills")).toBeInTheDocument();
    expect(screen.queryByText("Due date")).not.toBeInTheDocument();
  });

  it("shows audit columns on request, never reading blank as No", async () => {
    open({ [CURRENT]: () => page([BILL]) });
    await screen.findByRole("row", { name: /C001/ });

    fireEvent.click(screen.getByLabelText("Show audit columns"));

    const row = screen.getByRole("row", { name: /C001/ });
    expect(row).toHaveTextContent("15 May 2025");
    expect(row).toHaveTextContent("Non-current");
    expect(row).toHaveTextContent("Significant increase in credit risk");
    // what the bill is for, no due date agreed, transaction date and secured
    expect(within(row).getAllByText("not given")).toHaveLength(4);
  });

  it("shows what each bill is for, with Not trade marked", async () => {
    open({
      [CURRENT]: () =>
        page([
          { ...BILL, nature: "services", description: "Tax audit fees" },
          { ...BILL, id: "b2", bill_number: "FD-1", nature: "not_trade", description: "FD interest" },
        ]),
    });

    expect(await screen.findByText("Tax audit fees")).toBeInTheDocument();
    expect(screen.getByText("Services")).toBeInTheDocument();
    expect(screen.getByText("Not trade")).toBeInTheDocument();
    expect(screen.getByText("FD interest")).toBeInTheDocument();
  });

  it("switches year without showing the old year's bills meanwhile", async () => {
    let release: (r: Response) => void = () => {};
    open({
      [CURRENT]: () => page([BILL]),
      [bills("period=prior&limit=100&offset=0")]: () =>
        new Promise<Response>((resolve) => (release = resolve)),
    });
    await screen.findByRole("row", { name: /C001/ });

    fireEvent.click(screen.getByRole("button", { name: "Previous year" }));

    expect(await screen.findByText("Loading bills…")).toBeInTheDocument();
    expect(screen.queryByRole("row", { name: /C001/ })).not.toBeInTheDocument();
    release(page([UNKNOWN]));
    expect(await screen.findByRole("row", { name: /X999/ })).toBeInTheDocument();
  });

  it("ignores a late answer for a view that was left", async () => {
    let late: (r: Response) => void = () => {};
    open({
      [CURRENT]: () => new Promise<Response>((resolve) => (late = resolve)),
      [bills("period=prior&limit=100&offset=0")]: () => page([UNKNOWN]),
    });
    fireEvent.click(await screen.findByRole("button", { name: "Previous year" }));
    await screen.findByRole("row", { name: /X999/ });

    late(page([BILL]));
    await new Promise((resolve) => setTimeout(resolve, 20));

    expect(screen.queryByRole("row", { name: /C001/ })).not.toBeInTheDocument();
    expect(screen.getByRole("row", { name: /X999/ })).toBeInTheDocument();
  });

  it("filters by an exact customer code and clears the filter", async () => {
    const filtered = bills("period=current&limit=100&offset=0&party_code=X+Y%26Z");
    const server = open({ [CURRENT]: () => page([BILL]), [filtered]: () => page([]) });
    await screen.findByRole("row", { name: /C001/ });

    fireEvent.change(screen.getByLabelText(/Customer code/), { target: { value: " X Y&Z " } });
    fireEvent.click(screen.getByRole("button", { name: "Filter" }));

    expect(await screen.findByText(/No bills for this customer code/)).toBeInTheDocument();
    expect(server.sent(filtered)).toHaveLength(1);
    fireEvent.click(screen.getByRole("button", { name: "Show all customers" }));
    expect(await screen.findByRole("row", { name: /C001/ })).toBeInTheDocument();
    expect(screen.getByLabelText(/Customer code/)).toHaveValue("");
  });

  it("uses the singular for one bill", async () => {
    open({ [CURRENT]: () => page([BILL]) });

    expect(await screen.findByText("Showing 1 to 1 of 1 bill")).toBeInTheDocument();
  });

  it("moves between pages", async () => {
    open({
      [CURRENT]: () => page([BILL], 150),
      [bills("period=current&limit=100&offset=100")]: () => page([UNKNOWN], 150),
    });
    expect(await screen.findByText("Showing 1 to 100 of 150 bills")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Previous" })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: "Next" }));

    expect(await screen.findByText("Showing 101 to 150 of 150 bills")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Previous" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Next" })).not.toBeInTheDocument();
  });

  it("does not ask for a previous year the engagement lacks", async () => {
    const server = backend({
      [GET]: () => answer({ ...ENGAGEMENT, periods: ENGAGEMENT.periods.slice(0, 1) }),
    });
    window.location.hash = `#/engagements/${ID}/bills?year=prior`;
    render(<App />);

    expect(await screen.findByText("This engagement has no previous year.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Previous year" })).not.toBeInTheDocument();
    // Only the step list beside the screen asks for anything else.
    expect(server.calls.map((c) => c.key).filter((key) => !key.endsWith("/audit-sections"))).toEqual([GET, GET]);
  });

  it("shows a failure and tries again", async () => {
    let down = true;
    open({ [CURRENT]: () => (down ? answer({}, 502) : page([BILL])) });
    expect(await screen.findByRole("alert")).toHaveTextContent("status 502");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();

    down = false;
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByRole("row", { name: /C001/ })).toBeInTheDocument();
  });
});
