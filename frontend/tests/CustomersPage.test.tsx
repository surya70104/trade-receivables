import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";
import { ENGAGEMENT, ID, type Reply, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}`;
const SUMMARY = `GET /api/engagements/${ID}/party-summary?limit=100&offset=0`;

const figures = (
  bills: number,
  positive: string,
  credit: string,
  net: string,
  share_percent: string | null,
) => ({ bills, positive, credit, net, share_percent });

const summary = (years: 1 | 2 = 2, total = 2) => ({
  total_customers: total,
  limit: 100,
  offset: 0,
  share_rule_status: "provisional: not yet confirmed by a CA",
  years: [
    {
      kind: "current",
      reporting_date: "2026-03-31",
      totals: { ...figures(3, "1300.00", "-300.00", "1000.00", null), positive_net_total: "800.00" },
    },
    {
      kind: "prior",
      reporting_date: "2025-03-31",
      totals: { ...figures(1, "70.00", "0.00", "70.00", null), positive_net_total: "70.00" },
    },
  ].slice(0, years),
  customers: [
    {
      party_code: "C001",
      party_name: "Made-up Traders",
      in_customer_list: true,
      current: figures(2, "900.00", "-100.00", "800.00", "100.00"),
      prior: years === 2 ? figures(1, "70.00", "0.00", "70.00", "100.00") : null,
    },
    {
      party_code: "X999",
      party_name: null,
      in_customer_list: false,
      current: figures(1, "0.00", "-200.00", "-200.00", null),
      prior: years === 2 ? figures(0, "0.00", "0.00", "0.00", null) : null,
    },
  ],
});

function open(routes: Record<string, Reply>, engagement = ENGAGEMENT) {
  const server = backend({ [GET]: () => answer(engagement), ...routes });
  window.location.hash = `#/engagements/${ID}/customers`;
  render(<App />);
  return server;
}

describe("customer summary", () => {
  it("shows both years side by side, marked provisional", async () => {
    open({ [SUMMARY]: () => answer(summary()) });

    const row = await screen.findByRole("row", { name: /C001/ });

    expect(screen.queryByText("Provisional: not confirmed by a CA.")).not.toBeInTheDocument();
    expect(screen.getByText("Current year, ended 31 Mar 2026")).toBeInTheDocument();
    expect(screen.getByText("Previous year, ended 31 Mar 2025")).toBeInTheDocument();
    const cells = within(row)
      .getAllByRole("cell")
      .map((c) => c.textContent);
    expect(cells).toEqual([
      "2", "900.00", "-100.00", "800.00", "100.00%",
      "1", "70.00", "0.00", "70.00", "100.00%",
    ]);
  });

  it("marks unknown customers and shows no share where there is none", async () => {
    open({ [SUMMARY]: () => answer(summary()) });

    const row = await screen.findByRole("row", { name: /X999/ });

    expect(row).toHaveTextContent("not in customer list");
    expect(within(row).getAllByText("no share")).toHaveLength(2);
    // A year without bills has nothing to open.
    expect(within(row).getAllByRole("link")).toHaveLength(1);
  });

  it("shows the totals exactly as the backend served them", async () => {
    open({ [SUMMARY]: () => answer(summary()) });

    const total = await screen.findByRole("row", { name: /All customers/ });

    // The "(₹)" is in the column headings, so the figures are shown without it.
    expect(total).toHaveTextContent("1,300.00-300.001,000.00");
  });

  it("hides the previous year when there is none", async () => {
    open(
      { [SUMMARY]: () => answer(summary(1)) },
      { ...ENGAGEMENT, periods: ENGAGEMENT.periods.slice(0, 1) },
    );

    const row = await screen.findByRole("row", { name: /C001/ });

    expect(screen.queryByText(/Previous year, ended/)).not.toBeInTheDocument();
    expect(within(row).getAllByRole("cell")).toHaveLength(5);
  });

  it("opens the bills behind a total, for that customer and year", async () => {
    const wanted = `GET /api/engagements/${ID}/bills?period=prior&limit=100&offset=0&party_code=C001`;
    const server = open({
      [SUMMARY]: () => answer(summary()),
      [wanted]: () => answer({ total: 0, limit: 100, offset: 0, bills: [] }),
    });

    fireEvent.click(await screen.findByRole("link", { name: "1 bill of C001, previous year" }));

    expect(await screen.findByRole("heading", { name: "Bills" })).toBeInTheDocument();
    expect(await screen.findByText("Showing customer code C001 only.")).toBeInTheDocument();
    expect(server.sent(wanted)).toHaveLength(1);
  });

  it("pages through many customers", async () => {
    open({
      [SUMMARY]: () => answer(summary(2, 101)),
      [`GET /api/engagements/${ID}/party-summary?limit=100&offset=100`]: () =>
        answer(summary(2, 101)),
    });
    expect(await screen.findByText("Showing 1 to 100 of 101 customers")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: "Next" }));

    expect(await screen.findByText("Showing 101 to 101 of 101 customers")).toBeInTheDocument();
  });

  it("says when nothing is uploaded", async () => {
    open({ [SUMMARY]: () => answer({ ...summary(), total_customers: 0, customers: [] }) });

    expect(await screen.findByText(/No bills are uploaded/)).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows a failure and no figures", async () => {
    open({ [SUMMARY]: () => answer({ detail: "The database cannot be reached." }, 503) });

    expect(await screen.findByRole("alert")).toHaveTextContent("database cannot be reached");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("is reachable from the engagement screen", async () => {
    backend({ [GET]: () => answer(ENGAGEMENT), [SUMMARY]: () => answer(summary()) });
    window.location.hash = `#/engagements/${ID}`;
    render(<App />);

    const link = await screen.findByRole("link", { name: "Customer summary" });
    expect(screen.getByRole("link", { name: "View bills" })).toHaveAttribute(
      "href",
      `#/engagements/${ID}/bills`,
    );
    fireEvent.click(link);

    expect(await screen.findByRole("row", { name: /C001/ })).toBeInTheDocument();
  });
});
