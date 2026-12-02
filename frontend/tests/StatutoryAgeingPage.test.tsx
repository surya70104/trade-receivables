import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";
import { ENGAGEMENT, ID, type Reply, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}`;
const AGEING = `GET /api/engagements/${ID}/statutory-ageing`;

const cell = (bills: number, amount: string) => ({ bills, amount });
const NONE = cell(0, "0.00");

const table = (key: string, label: string, bills: number, amount: string) => ({
  key,
  label,
  rows: [
    {
      key: "undisputed_good",
      label: "Undisputed - considered good",
      cells: { not_due: cell(bills, amount), under_6_months: NONE },
      total: cell(bills, amount),
    },
    { key: "not_given", label: "Dispute or quality not given", cells: {}, total: NONE },
  ],
  column_totals: { not_due: cell(bills, amount), under_6_months: NONE },
  total: cell(bills, amount),
});

const year = (kind: "current" | "prior", complete: boolean) => ({
  kind,
  reporting_date: kind === "current" ? "2026-03-31" : "2025-03-31",
  tables: [
    table("current", "Current trade receivables", 1, "175950.85"),
    table("non_current", "Non-current trade receivables", 0, "0.00"),
    table("not_given", "Current or non-current not given", 0, "0.00"),
  ],
  total_in_tables: cell(1, "175950.85"),
  credit_balances_outside_tables: cell(1, "-1500.00"),
  net_of_all_bills: "174450.85",
  sub_classification: { good_unsecured: cell(1, "175950.85") },
  director_related: { no: cell(1, "175950.85") },
  information_complete: complete,
  disclosure_status: complete
    ? "No missing information found. Still provisional: not confirmed by a CA."
    : "Not ready for disclosure: information is missing or conflicting.",
  missing_information: complete ? [] : ["unbilled status not given: 1 bill(s)"],
});

const ageing = (complete = true) => ({
  status: "Provisional",
  basis: "Schedule III",
  columns: [
    { key: "not_due", label: "Not due" },
    { key: "under_6_months", label: "Less than 6 months" },
  ],
  years: [year("current", complete), year("prior", false)],
});

function open(routes: Record<string, Reply> = {}, engagement = ENGAGEMENT, query = "") {
  const server = backend({
    [GET]: () => answer(engagement),
    [AGEING]: () => answer(ageing()),
    ...routes,
  });
  window.location.hash = `#/engagements/${ID}/schedule-iii${query}`;
  render(<App />);
  return server;
}

describe("Schedule III screen", () => {
  it("shows the bill-date comparison, clearly marked as not for disclosure", async () => {
    const compared = ageing();
    Object.assign(compared.years[0] as object, {
      bill_date_comparison: [
        {
          key: "not_due",
          label: "Not due",
          for_disclosure: cell(1, "175950.85"),
          from_bill_date: NONE,
        },
      ],
    });
    open({ [AGEING]: () => answer(compared) });

    const table = await screen.findByRole("table", {
      name: "Comparison only: counted from the bill date",
    });

    expect(within(table).getByRole("row", { name: /Not due/ })).toHaveTextContent(
      "₹1,75,950.85—",
    );
    expect(screen.getByText(/Not for disclosure. Schedule III counts from the due date/)).toBeInTheDocument();
  });

  it("shows the tables, credits outside them and the net figure", async () => {
    open();

    const current = await screen.findByRole("table", { name: "Current trade receivables" });

    expect(screen.queryByText("Provisional: not confirmed by a CA.")).not.toBeInTheDocument();
    expect(screen.getByText(/Loss allowance and related disclosures are not/)).toBeInTheDocument();
    const row = within(current).getByRole("row", { name: /Undisputed - considered good/ });
    expect(
      within(row)
        .getAllByRole("cell")
        .map((c) => c.textContent),
    ).toEqual(["₹1,75,950.85", "—", "₹1,75,950.85"]);
    expect(screen.getAllByText("No bills in this table.")).toHaveLength(2);
    const relation = screen.getByRole("region", { name: "How the tables relate to all bills" });
    expect(relation).toHaveTextContent("kept outside the tables for review (1 bill)");
    expect(relation).toHaveTextContent("-₹1,500.00");
    expect(relation).toHaveTextContent("₹1,74,450.85");
    expect(screen.getByRole("table", { name: /Sub-classification/ })).toHaveTextContent(
      "Considered good, unsecured₹1,75,950.85",
    );
    expect(screen.getByRole("table", { name: /Director-related/ })).toHaveTextContent(
      "Not director-linked",
    );
  });

  it("complete data is still called provisional, never ready", async () => {
    open();

    expect(await screen.findByText(/No missing information found. Still provisional/)).toBeInTheDocument();
    expect(screen.queryByText(/ready for disclosure/i)).not.toBeInTheDocument();
  });

  it("says what is missing when not ready", async () => {
    open({ [AGEING]: () => answer(ageing(false)) });

    const status = (await screen.findByText(/^Not ready for disclosure/)).closest("[role=status]");
    expect(status).toHaveTextContent("Not ready for disclosure");
    expect(status).toHaveTextContent("unbilled status not given: 1 bill(s)");
  });

  it("switches year without asking the backend again", async () => {
    const server = open();
    await screen.findByRole("table", { name: "Current trade receivables" });

    fireEvent.click(screen.getByRole("button", { name: "Previous year" }));

    expect(await screen.findByText(/Previous year, ended 31 Mar 2025/)).toBeInTheDocument();
    expect(server.sent(AGEING)).toHaveLength(1);
  });

  it("shows each table's ages for both years side by side", async () => {
    open();

    const both = await screen.findByRole("table", {
      name: "Current trade receivables, both years",
    });

    expect(within(both).getAllByRole("columnheader").map((h) => h.textContent)).toEqual([
      "Age",
      "Current year",
      "Previous year",
    ]);
    const row = within(both).getByRole("row", { name: /Not due/ });
    expect(within(row).getAllByRole("cell").map((c) => c.textContent)).toEqual([
      "₹1,75,950.85",
      "₹1,75,950.85",
    ]);
  });

  it("says when there is no previous year", async () => {
    open(
      { [AGEING]: () => answer({ ...ageing(), years: [year("current", true)] }) },
      { ...ENGAGEMENT, periods: ENGAGEMENT.periods.slice(0, 1) },
      "?year=prior",
    );

    expect(await screen.findByText("This engagement has no previous year.")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows no tables when there are no bills", async () => {
    const empty = {
      ...year("current", true),
      total_in_tables: NONE,
      credit_balances_outside_tables: NONE,
    };
    open({ [AGEING]: () => answer({ ...ageing(), years: [empty] }) });

    expect(await screen.findByText("No bills are saved for this year.")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows no figures when loading fails", async () => {
    open({ [AGEING]: () => answer({ detail: "The database cannot be reached." }, 503) });

    expect(await screen.findByRole("alert")).toHaveTextContent("database cannot be reached");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("is reachable from the engagement screen", async () => {
    backend({ [GET]: () => answer(ENGAGEMENT), [AGEING]: () => answer(ageing()) });
    window.location.hash = `#/engagements/${ID}`;
    render(<App />);

    expect(await screen.findByRole("link", { name: "Operational ageing" })).toHaveAttribute(
      "href",
      `#/engagements/${ID}/operational-ageing`,
    );
    fireEvent.click(screen.getByRole("link", { name: "Schedule III ageing" }));

    expect(
      await screen.findByRole("table", { name: "Current trade receivables" }),
    ).toBeInTheDocument();
  });
});
