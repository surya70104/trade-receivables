import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";
import { ENGAGEMENT, ID, type Reply, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}`;
const CHECKS = `GET /api/engagements/${ID}/checks`;
const SETTINGS = `GET /api/engagements/${ID}/settings`;
const PUT = `PUT /api/engagements/${ID}/settings`;
const SAVED = { operational_day_limits: [45, 365], book_tolerance: "1.00" };

const check = (code: string, result: string, figures: Record<string, string | null> = {}) => ({
  code,
  title: `Title of ${code}`,
  result,
  expected: null,
  found: null,
  difference: null,
  allowed_difference: null,
  note: null,
  ...figures,
});

const checks = (c3 = "failed") => ({
  note: "Agreement does not show the data is correct.",
  years: [
    {
      kind: "current",
      reporting_date: "2026-03-31",
      bills: 5,
      checks: [
        check("C1", "passed", { expected: "174450.85", found: "174450.85", difference: "0.00" }),
        check("C3", c3, {
          expected: "175951.00",
          found: "175950.85",
          difference: "-0.15",
          allowed_difference: "0.00",
        }),
        check("C5", "passed", { expected: "5", found: "5", difference: "0" }),
      ],
      book_comparison: {
        book_balance: "175951.00",
        positive_bills: "175950.85",
        credit_bills: "-1500.00",
        net_of_all_bills: "174450.85",
        positive_minus_book: "-0.15",
        net_minus_book: "-1500.15",
      },
    },
    {
      kind: "prior",
      reporting_date: "2025-03-31",
      bills: 1,
      checks: [check("C3", "not_checked", {})],
      book_comparison: {
        book_balance: null,
        positive_bills: "99000.00",
        credit_bills: "0.00",
        net_of_all_bills: "99000.00",
        positive_minus_book: null,
        net_minus_book: null,
      },
    },
  ],
});

function open(routes: Record<string, Reply> = {}) {
  const server = backend({
    [GET]: () => answer(ENGAGEMENT),
    [SETTINGS]: () => answer(SAVED),
    [CHECKS]: () => answer(checks()),
    ...routes,
  });
  window.location.hash = `#/engagements/${ID}/checks`;
  render(<App />);
  return server;
}

const table = async () =>
  within(await screen.findByRole("table", { name: /Current year, ended 31 Mar 2026/ }));

describe("total checks screen", () => {
  it("shows each result with its figures, counting bills as numbers", async () => {
    open();

    const current = await table();

    expect(screen.queryByText("Provisional: not confirmed by a CA.")).not.toBeInTheDocument();
    expect(screen.getByText(/does not show the data is correct/)).toBeInTheDocument();
    expect(current.getByRole("row", { name: /C1/ })).toHaveTextContent("Passed");
    expect(current.getByRole("row", { name: /C3/ })).toHaveTextContent("Failed");
    expect(current.getByRole("row", { name: /C3/ })).toHaveTextContent("-₹0.15");
    const counted = within(current.getByRole("row", { name: /C5/ }))
      .getAllByRole("cell")
      .map((c) => c.textContent);
    expect(counted).toEqual(["Passed", "5", "5", "0"]);
  });

  it("shows both differences and says when nothing was checked", async () => {
    open();
    await table();

    const current = screen.getByRole("region", { name: /Current year/ });
    expect(current).toHaveTextContent("Positive bills minus book balance-₹0.15");
    expect(current).toHaveTextContent("Net of all bills minus book balance-₹1,500.15");
    const prior = screen.getByRole("region", { name: /Previous year.*\(1 bill\)/ });
    expect(prior).toHaveTextContent("Not checked");
    expect(prior).toHaveTextContent("Book balance enterednot entered");
    expect(prior).not.toHaveTextContent("Passed");
  });

  it("saves a new allowed difference, keeps the day ranges and runs the checks again", async () => {
    let result = "failed";
    const server = open({
      [CHECKS]: () => answer(checks(result)),
      [PUT]: () => {
        result = "passed";
        return answer({ ...SAVED, book_tolerance: "2.00" });
      },
    });
    await table();

    fireEvent.change(await screen.findByLabelText("Allowed difference in ₹"), {
      target: { value: " 2 " },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save allowed difference" }));

    expect(await screen.findByText("Allowed difference saved.")).toBeInTheDocument();
    expect(server.sent(PUT)[0]?.init?.body).toBe(
      '{"operational_day_limits":[45,365],"book_tolerance":"2","recorded_by":"Asha Made-up"}',
    );
    await waitFor(() => expect(server.sent(CHECKS)).toHaveLength(2));
    const row = (await table()).getByRole("row", { name: /C3/ });
    expect(row).toHaveTextContent("Passed");
  });

  it("restores the standard difference without resetting the day ranges", async () => {
    const server = open({ [PUT]: () => answer(SAVED) });
    await screen.findByLabelText("Allowed difference in ₹");

    fireEvent.click(screen.getByRole("button", { name: "Use standard ₹0.00" }));

    expect(await screen.findByText("Allowed difference saved.")).toBeInTheDocument();
    expect(server.sent(PUT)[0]?.init?.body).toBe(
      '{"operational_day_limits":[45,365],"recorded_by":"Asha Made-up"}',
    );
  });

  it("shows why a difference was refused", async () => {
    open({
      [PUT]: () =>
        answer(
          {
            detail: [
              { loc: ["body", "book_tolerance"], msg: "Value error, cannot be negative" },
            ],
          },
          422,
        ),
    });
    fireEvent.change(await screen.findByLabelText("Allowed difference in ₹"), {
      target: { value: "-1" },
    });

    fireEvent.click(screen.getByRole("button", { name: "Save allowed difference" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Allowed difference: cannot be negative",
    );
    expect(screen.queryByText("Allowed difference saved.")).not.toBeInTheDocument();
  });

  it("shows no results when loading fails", async () => {
    open({ [CHECKS]: () => answer({ detail: "The database cannot be reached." }, 503) });

    expect(await screen.findByRole("alert")).toHaveTextContent("database cannot be reached");
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
    expect(screen.queryByText("Passed")).not.toBeInTheDocument();
  });

  it("is reachable from the engagement screen", async () => {
    backend({
      [GET]: () => answer(ENGAGEMENT),
      [SETTINGS]: () => answer(SAVED),
      [CHECKS]: () => answer(checks()),
    });
    window.location.hash = `#/engagements/${ID}`;
    render(<App />);

    expect(await screen.findByRole("link", { name: "Exceptions" })).toHaveAttribute(
      "href",
      `#/engagements/${ID}/exceptions`,
    );
    fireEvent.click(screen.getByRole("link", { name: "Total checks" }));

    expect((await table()).getByRole("row", { name: /C1/ })).toBeInTheDocument();
  });
});
