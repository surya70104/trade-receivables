import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { DisclosuresPage } from "../src/pages/DisclosuresPage";
import { ENGAGEMENT, ID, answer, backend } from "./backend";

const year = (kind: string) => ({
  kind,
  reporting_date: kind === "current" ? "2025-03-31" : "2024-03-31",
  gross_receivables: "5000.00",
  credit_balances: "0.00",
  allowance: null,
  after_allowance: null,
  history: [],
});
const DATA = {
  note: "Entered by the auditor.",
  years: [year("current"), year("prior")],
  customers: [
    {
      party_code: "C001",
      party_name: "Made-up Customer",
      in_customer_list: true,
      uploaded_director_flag: "not_given",
      net: "5000.00",
      record: null,
    },
  ],
  totals: {
    related_party_net: "0.00",
    director_interest_net: "0.00",
    by_category: {},
    customers_without_record: 1,
  },
};

describe("DisclosuresPage", () => {
  it("saves a loss allowance with the typed name", async () => {
    window.localStorage.setItem("oak_actor", "Asha Made-up");
    const server = backend({
      [`GET /api/engagements/${ID}`]: () => answer(ENGAGEMENT),
      [`GET /api/engagements/${ID}/disclosures`]: () => answer(DATA),
      [`POST /api/engagements/${ID}/loss-allowance`]: () => answer(DATA, 201),
    });
    render(<DisclosuresPage id={ID} />);
    await screen.findByLabelText(/Current year loss allowance \(in rupees/);

    fireEvent.change(screen.getByLabelText(/Current year loss allowance \(in rupees/), {
      target: { value: "1234.50" },
    });
    fireEvent.change(screen.getByLabelText("Current year source of the loss allowance"), {
      target: { value: "Sheet 3" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save current year loss allowance" }));

    const url = `POST /api/engagements/${ID}/loss-allowance`;
    await waitFor(() => expect(server.sent(url)).toHaveLength(1));
    expect(JSON.parse(String(server.sent(url)[0]?.init?.body))).toEqual({
      year: "current",
      amount: "1234.50",
      basis: "Sheet 3",
      recorded_by: "Asha Made-up",
    });
  });

  it("asks for the kind of related party before saving", async () => {
    window.localStorage.setItem("oak_actor", "Asha Made-up");
    const server = backend({
      [`GET /api/engagements/${ID}`]: () => answer(ENGAGEMENT),
      [`GET /api/engagements/${ID}/disclosures`]: () => answer(DATA),
      [`POST /api/engagements/${ID}/party-disclosures`]: () => answer(DATA, 201),
    });
    render(<DisclosuresPage id={ID} />);
    fireEvent.click(await screen.findByLabelText("C001 is a related party"));
    fireEvent.click(screen.getByRole("button", { name: "Save C001" }));

    expect(await screen.findByText("Choose the kind of related party.")).toBeInTheDocument();
    expect(server.sent(`POST /api/engagements/${ID}/party-disclosures`)).toHaveLength(0);
  });
});
