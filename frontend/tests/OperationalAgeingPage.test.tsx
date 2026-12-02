import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";
import { readDayLimits } from "../src/components/DayRangesCard";
import { href, parseRoute } from "../src/router";
import { ENGAGEMENT, ID, type Reply, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}`;
const AGEING = `GET /api/engagements/${ID}/operational-ageing?limit=100&offset=0`;
const SETTINGS = `GET /api/engagements/${ID}/settings`;
const PUT = `PUT /api/engagements/${ID}/settings`;
const SAVED = { operational_day_limits: [30, 365], book_tolerance: "2.50" };

const cell = (bills: number, amount: string) => ({ bills, amount });

const year = (kind: "current" | "prior", amount: string) => ({
  kind,
  reporting_date: kind === "current" ? "2026-03-31" : "2025-03-31",
  totals: { days_to_30: cell(1, amount), days_to_365: cell(0, "0.00"), undated: cell(2, "0.00") },
  total: cell(3, amount),
  total_customers: 1,
  customers: [
    {
      party_code: "X999",
      party_name: null,
      in_customer_list: false,
      cells: { days_to_30: cell(1, amount), undated: cell(2, "0.00") },
      total: cell(3, amount),
    },
  ],
});

const ageing = (amount = "174450.85") => ({
  status: "Provisional",
  basis: "Days from the bill date.",
  columns: [
    { key: "days_to_30", label: "0-30 days" },
    { key: "days_to_365", label: "31-365 days" },
    { key: "undated", label: "Undated" },
  ],
  years: [year("current", amount), year("prior", "99000.00")],
});

function open(routes: Record<string, Reply> = {}, query = "") {
  const server = backend({
    [GET]: () => answer(ENGAGEMENT),
    [SETTINGS]: () => answer(SAVED),
    [AGEING]: () => answer(ageing()),
    ...routes,
  });
  window.location.hash = `#/engagements/${ID}/operational-ageing${query}`;
  render(<App />);
  return server;
}

describe("operational ageing screen", () => {
  it("shows customer totals above ageing totals, then each customer by age", async () => {
    open();

    await screen.findByRole("heading", { name: "Customer totals" });

    const headings = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(headings.slice(0, 3)).toEqual([
      "Customer totals",
      "Ageing totals, all customers",
      "Each customer by age",
    ]);
    expect(screen.queryByText("Provisional: not confirmed by a CA.")).not.toBeInTheDocument();
    const totals = within(screen.getByRole("table", { name: "Ageing totals, all customers" }));
    expect(totals.getByRole("row", { name: /0-30 days/ })).toHaveTextContent("₹1,74,450.85");
    // no bills is a dash; bills adding up to nothing show zero
    expect(totals.getByRole("row", { name: /31-365 days/ })).toHaveTextContent("—");
    expect(totals.getByRole("row", { name: /Undated/ })).toHaveTextContent("₹0.00");
    const byCustomer = within(screen.getByRole("table", { name: "Each customer by age" }));
    expect(byCustomer.getByRole("row", { name: /X999/ })).toHaveTextContent(
      "not in customer list",
    );
    expect(screen.getByRole("link", { name: "See bills of X999" })).toHaveAttribute(
      "href",
      `#/engagements/${ID}/bills?customer=X999`,
    );
  });

  it("switches to the previous year", async () => {
    open();
    await screen.findByRole("heading", { name: "Customer totals" });

    fireEvent.click(screen.getByRole("button", { name: "Previous year" }));

    expect(await screen.findByText(/to 31 Mar 2025/)).toBeInTheDocument();
    const byCustomer = screen.getByRole("table", { name: "Each customer by age" });
    expect(byCustomer).not.toHaveTextContent("₹1,74,450.85");
    expect(byCustomer).toHaveTextContent("₹99,000.00");
  });

  it("shows both years side by side in the ageing totals", async () => {
    open();
    await screen.findByRole("heading", { name: "Customer totals" });

    const totals = within(screen.getByRole("table", { name: "Ageing totals, all customers" }));

    expect(
      totals.getAllByRole("columnheader").map((h) => h.textContent),
    ).toEqual([
      "Age from bill date",
      "Current year: bills",
      "Current year: amount",
      "Previous year: bills",
      "Previous year: amount",
    ]);
    const row = totals.getByRole("row", { name: /0-30 days/ });
    expect(row).toHaveTextContent("₹1,74,450.85");
    expect(row).toHaveTextContent("₹99,000.00");
  });

  it("saves new ranges, keeps the book difference and reloads the figures", async () => {
    let amount = "1.00";
    const server = open({
      [AGEING]: () => answer(ageing(amount)),
      [PUT]: () => {
        amount = "2.00";
        return answer({ operational_day_limits: [45, 100], book_tolerance: "2.50" });
      },
    });
    await screen.findByRole("heading", { name: "Customer totals" });
    const input = await screen.findByLabelText("Last day of each range");
    expect(input).toHaveValue("30, 365");

    fireEvent.change(input, { target: { value: "45,100" } });
    fireEvent.click(screen.getByRole("button", { name: "Save day ranges" }));

    expect(await screen.findByText("Day ranges saved.")).toBeInTheDocument();
    expect(JSON.parse(String(server.sent(PUT)[0]?.init?.body))).toEqual({
      recorded_by: "Asha Made-up",
      operational_day_limits: [45, 100],
      book_tolerance: "2.50",
    });
    await waitFor(() => expect(screen.getAllByText("₹2.00").length).toBeGreaterThan(0));
    expect(server.sent(AGEING)).toHaveLength(2);
  });

  it("restores the standard ranges without resetting the book difference", async () => {
    const server = open({
      [PUT]: () =>
        answer({ operational_day_limits: [30, 60, 90, 180, 365], book_tolerance: "2.50" }),
    });
    await screen.findByLabelText("Last day of each range");

    fireEvent.click(screen.getByRole("button", { name: "Use standard ranges" }));

    expect(await screen.findByText("Day ranges saved.")).toBeInTheDocument();
    expect(server.sent(PUT)[0]?.init?.body).toBe(
      '{"book_tolerance":"2.50","recorded_by":"Asha Made-up"}',
    );
    expect(screen.getByLabelText("Last day of each range")).toHaveValue("30, 60, 90, 180, 365");
  });

  it.each(["", "30, abc", "30.5", "30,,60", "-5"])(
    "does not send the unreadable ranges %j",
    async (typed) => {
      const server = open();
      const input = await screen.findByLabelText("Last day of each range");

      fireEvent.change(input, { target: { value: typed } });
      fireEvent.click(screen.getByRole("button", { name: "Save day ranges" }));

      expect(await screen.findByRole("alert")).toHaveTextContent("whole numbers of days");
      expect(server.sent(PUT)).toHaveLength(0);
    },
  );

  it("shows why the backend refused ranges", async () => {
    open({
      [PUT]: () =>
        answer(
          {
            detail: [
              {
                loc: ["body", "operational_day_limits"],
                msg: "Value error, day limits must increase",
              },
            ],
          },
          422,
        ),
    });
    const input = await screen.findByLabelText("Last day of each range");

    fireEvent.change(input, { target: { value: "60, 30" } });
    fireEvent.click(screen.getByRole("button", { name: "Save day ranges" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Day ranges: day limits must increase",
    );
    expect(screen.queryByText("Day ranges saved.")).not.toBeInTheDocument();
  });

  it("shows no figures when loading fails", async () => {
    open({ [AGEING]: () => answer({}, 502) });

    expect(await screen.findByRole("alert")).toHaveTextContent("status 502");
    expect(screen.queryByRole("heading", { name: "Customer totals" })).not.toBeInTheDocument();
  });
});

describe("addresses and day text", () => {
  it("keeps the year and page", () => {
    for (const route of [
      { name: "operational-ageing", id: ID, year: "prior", page: 2 },
      { name: "schedule-iii", id: ID, year: "prior" },
    ] as const) {
      expect(parseRoute(href(route))).toEqual(route);
    }
  });

  it("reads comma separated days only", () => {
    expect(readDayLimits(" 30, 60 ,90")).toEqual([30, 60, 90]);
    expect(readDayLimits("30 60")).toBeNull();
  });
});
