import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { DifferenceReasons } from "../src/components/DifferenceReasons";
import { ID, answer, backend } from "./backend";

const SAVE = `POST /api/engagements/${ID}/periods/current/reconciliation-reasons`;

const year = (difference: string | null, reasons: unknown[] = []) => ({
  kind: "current" as const,
  reporting_date: "2026-03-31",
  bills: 1,
  checks: [],
  book_comparison: {
    book_balance: "100.00",
    positive_bills: "99.99",
    credit_bills: "0.00",
    net_of_all_bills: "99.99",
    positive_minus_book: difference,
    net_minus_book: difference,
    explained: false,
    reasons: reasons as never,
  },
});

describe("reason for a book difference", () => {
  it("shows nothing when the amounts agree", () => {
    const { container } = render(
      <DifferenceReasons engagementId={ID} year={year("0.00")} onSaved={() => {}} />,
    );

    expect(container).toBeEmptyDOMElement();
  });

  it("sends the reason with the amounts on screen", async () => {
    const server = backend({ [SAVE]: () => answer({ years: [] }, 201) });
    const onSaved = vi.fn();
    render(<DifferenceReasons engagementId={ID} year={year("-0.01")} onSaved={onSaved} />);
    expect(screen.getByText("No reason is recorded for this difference.")).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Reason"), { target: { value: " Timing " } });
    fireEvent.change(screen.getByLabelText(/Your name/), { target: { value: "Asha" } });

    fireEvent.click(screen.getByRole("button", { name: "Save reason" }));

    await vi.waitFor(() => expect(onSaved).toHaveBeenCalled());
    expect(JSON.parse(String(server.sent(SAVE)[0]?.init?.body))).toEqual({
      book_amount: "100.00",
      positive_bills: "99.99",
      reason: "Timing",
      recorded_by: "Asha",
    });
  });

  it("does not send an empty reason", async () => {
    const server = backend({});
    render(<DifferenceReasons engagementId={ID} year={year("-0.01")} onSaved={() => {}} />);

    fireEvent.click(screen.getByRole("button", { name: "Save reason" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Write the reason");
    expect(server.calls).toHaveLength(0);
  });
});
