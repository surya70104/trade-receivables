import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ChangeHistoryCard } from "../src/components/ChangeHistoryCard";
import { ID, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}/history`;
const HISTORY = {
  book_balances: [
    { period: "current", amount: "250000.50", recorded_at: "2026-12-01T10:00:00+05:30" },
    { period: "current", amount: "150000.00", recorded_at: null },
  ],
  settings: [
    { operational_day_limits: [45, 365], book_tolerance: null, recorded_at: null },
    { operational_day_limits: null, book_tolerance: "1.00", recorded_at: null },
  ],
};

const card = () => <ChangeHistoryCard engagementId={ID} version="1" />;
const show = () => fireEvent.click(screen.getByRole("button", { name: "Show change history" }));

describe("change history", () => {
  it("reads nothing until asked", () => {
    const server = backend({});

    render(card());

    expect(server.calls).toEqual([]);
  });

  it("lists earlier balances and settings, saying when a time is not known", async () => {
    backend({ [GET]: () => answer(HISTORY) });
    render(card());

    show();

    const balances = await screen.findByRole("list", { name: "Book balance history" });
    expect(balances).toHaveTextContent("Current year book balance ₹2,50,000.50");
    expect(balances).toHaveTextContent("₹1,50,000.00: saved before history began");
    const settings = screen.getByRole("list", { name: "Settings history" });
    expect(settings).toHaveTextContent("Day ranges 45, 365; allowed difference standard");
    expect(settings).toHaveTextContent("Day ranges standard; allowed difference ₹1.00");
  });

  it("says when nothing is recorded yet", async () => {
    backend({ [GET]: () => answer({ book_balances: [], settings: [] }) });
    render(card());

    show();

    expect(await screen.findByText(/No change is recorded yet/)).toBeInTheDocument();
  });

  it("shows why it could not be read", async () => {
    backend({ [GET]: () => answer({ detail: "The database cannot be reached." }, 503) });
    render(card());

    show();

    expect(await screen.findByRole("alert")).toHaveTextContent("database cannot be reached");
  });

  it("reads again after something on the screen is saved", async () => {
    const server = backend({ [GET]: () => answer(HISTORY) });
    const view = render(card());
    show();
    await screen.findByRole("list", { name: "Book balance history" });

    view.rerender(<ChangeHistoryCard engagementId={ID} version="2" />);

    await screen.findByRole("list", { name: "Book balance history" });
    expect(server.sent(GET)).toHaveLength(2);
  });
});
