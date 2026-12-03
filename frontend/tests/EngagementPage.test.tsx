import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { EngagementPage } from "../src/pages/EngagementPage";
import { ENGAGEMENT, ID, type Reply, answer, backend } from "./backend";

const GET = `GET /api/engagements/${ID}`;
const BALANCE = `PUT /api/engagements/${ID}/periods/current/book-balance`;
const UPLOAD = `POST /api/engagements/${ID}/uploads`;

async function open(routes: Record<string, Reply> = {}) {
  const server = backend({ [GET]: () => answer(ENGAGEMENT), ...routes });
  render(<EngagementPage id={ID} />);
  await screen.findByRole("heading", { name: "Made-up Client" });
  return server;
}

const currentYear = () => within(screen.getByRole("region", { name: "Current year" }));

function typeBalance(value: string) {
  fireEvent.change(currentYear().getByLabelText(/book balance in/), { target: { value } });
  fireEvent.click(currentYear().getByRole("button", { name: "Save balance" }));
}

const FILE = new File(["made-up"], "bills.xlsx");

function choose(file: File = FILE) {
  fireEvent.change(screen.getByLabelText("Filled template (.xlsx)"), {
    target: { files: [file] },
  });
}

const press = () => fireEvent.click(screen.getByRole("button", { name: "Upload" }));

describe("engagement home", () => {
  it("shows the client, both years and their balances", async () => {
    await open();

    expect(screen.getByText("Engagement DEMO-1")).toBeInTheDocument();
    expect(screen.getByText("Year ended 31 Mar 2026")).toBeInTheDocument();
    expect(currentYear().getByText("not entered")).toBeInTheDocument();
    const prior = within(screen.getByRole("region", { name: "Previous year" }));
    expect(prior.getByText("₹12,34,567.50")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Download shared bill data" })).toHaveAttribute(
      "href",
      `/api/engagements/${ID}/shared-bill-data`,
    );
    expect(screen.getByRole("link", { name: "Download Excel template" })).toHaveAttribute(
      "href",
      "/api/upload-template",
    );
  });

  it("says when the approved paper has locked the engagement", async () => {
    backend({ [GET]: () => answer({ ...ENGAGEMENT, locked: true }) });

    render(<EngagementPage id={ID} />);

    expect(await screen.findByText(/Approved and locked/)).toBeInTheDocument();
  });

  it("refuses an action until a name is typed at the top", async () => {
    window.localStorage.clear();
    const server = await open();
    fireEvent.change(currentYear().getByLabelText(/book balance in/), { target: { value: "5" } });
    fireEvent.click(currentYear().getByRole("button", { name: "Save balance" }));

    expect(await currentYear().findByRole("alert")).toHaveTextContent("Type your name in the box at the top");
    expect(server.sent(BALANCE)).toHaveLength(0);
  });

  it("shows only the years the engagement has", async () => {
    backend({
      [GET]: () => answer({ ...ENGAGEMENT, periods: ENGAGEMENT.periods.slice(0, 1) }),
    });

    render(<EngagementPage id={ID} />);

    await screen.findByRole("heading", { name: "Made-up Client" });
    expect(screen.queryByRole("region", { name: "Previous year" })).not.toBeInTheDocument();
  });

  it("shows the name of a saved bills file as loaded, with no upload box", async () => {
    backend({ [GET]: () => answer({ ...ENGAGEMENT, uploaded_file_name: "march-bills.xlsx" }) });

    render(<EngagementPage id={ID} />);

    expect(await screen.findByText("march-bills.xlsx")).toBeInTheDocument();
    expect(screen.getByText("Loaded")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Upload" })).not.toBeInTheDocument();
  });

  it("shows an entered balance as plain text, with no box and no way to change it", async () => {
    const server = await open();
    const prior = within(screen.getByRole("region", { name: "Previous year" }));

    expect(prior.getByText("₹12,34,567.50")).toBeInTheDocument();
    expect(prior.queryByLabelText(/book balance in/)).not.toBeInTheDocument();
    expect(prior.queryByRole("button", { name: /balance/ })).not.toBeInTheDocument();
    expect(server.sent(BALANCE)).toHaveLength(0);
  });

  it("shows the type of audit and the client address in the banner", async () => {
    backend({
      [GET]: () =>
        answer({ ...ENGAGEMENT, audit_type: "tax", client_address: "12 Made-up Road" }),
    });

    render(<EngagementPage id={ID} />);

    expect(await screen.findByText(/Tax audit/)).toBeInTheDocument();
    expect(screen.getByText("12 Made-up Road")).toBeInTheDocument();
  });

  it("says when the engagement does not exist", async () => {
    backend({ [GET]: () => answer({ detail: "There is no engagement with that id." }, 404) });

    render(<EngagementPage id={ID} />);

    expect(await screen.findByRole("alert")).toHaveTextContent("no engagement with that id");
    expect(screen.queryByRole("button", { name: "Upload" })).not.toBeInTheDocument();
  });
});

describe("book balance", () => {
  it("sends the amount as the text typed and shows the saved figure", async () => {
    const saved = {
      ...ENGAGEMENT,
      periods: [{ ...ENGAGEMENT.periods[0], book_balance: "9999999999999999.99" }],
    };
    const server = await open({ [BALANCE]: () => answer(saved) });

    typeBalance(" 9999999999999999.99 ");

    expect(await currentYear().findByText(/Are you sure the current year book balance is/)).toBeInTheDocument();
    expect(server.sent(BALANCE)).toHaveLength(0);
    fireEvent.click(currentYear().getByRole("button", { name: "Yes, save" }));

    expect(await screen.findByText("Book balance saved.")).toBeInTheDocument();
    expect(server.sent(BALANCE)[0]?.init?.body).toBe(
      '{"amount":"9999999999999999.99","recorded_by":"Asha Made-up"}',
    );
    expect(screen.getByText("₹9,99,99,99,99,99,99,999.99")).toBeInTheDocument();
  });

  it("asks first, and saves nothing when the answer is to go back", async () => {
    const server = await open();

    typeBalance("150000.00");
    fireEvent.click(await currentYear().findByRole("button", { name: "No, go back" }));

    expect(currentYear().getByRole("button", { name: "Save balance" })).toBeInTheDocument();
    expect(currentYear().getByLabelText(/book balance in/)).toHaveValue("150000.00");
    expect(server.sent(BALANCE)).toHaveLength(0);
  });

  it("shows why an amount was refused", async () => {
    await open({
      [BALANCE]: () =>
        answer(
          { detail: [{ loc: ["body", "amount"], msg: "Value error, has more than 2 decimals" }] },
          422,
        ),
    });

    typeBalance("1.005");

    expect(await currentYear().findByRole("alert")).toHaveTextContent(
      "Amount: has more than 2 decimals",
    );
    expect(screen.queryByText("Book balance saved.")).not.toBeInTheDocument();
    expect(currentYear().getByText("not entered")).toBeInTheDocument();
  });
});

describe("upload", () => {
  const RESULT = {
    file_name: "bills.xlsx",
    bills: 6,
    customers: 3,
    bills_not_in_customer_list: 1,
    undated_bills: 2,
    totals: [
      { kind: "current", bills: 5, amount: "174450.85" },
      { kind: "prior", bills: 1, amount: "99000.00" },
    ],
  };

  it("cannot be pressed before a file is chosen", async () => {
    await open();

    expect(screen.getByRole("button", { name: "Upload" })).toBeDisabled();
  });

  it("sends the chosen file and shows what was saved", async () => {
    const server = await open({ [UPLOAD]: () => answer(RESULT, 201) });
    choose();

    press();

    expect(await screen.findByText("bills.xlsx was saved.")).toBeInTheDocument();
    expect(screen.getByText("Bills saved: 6")).toBeInTheDocument();
    expect(screen.getByText("Bills without a bill date: 2")).toBeInTheDocument();
    expect(screen.getByText("Current year: 5 bills, net ₹1,74,450.85")).toBeInTheDocument();
    expect(screen.getByText("Previous year: 1 bill, net ₹99,000.00")).toBeInTheDocument();
    const body = server.sent(UPLOAD)[0]?.init?.body as FormData;
    expect((body.get("file") as File).name).toBe("bills.xlsx");
    // The file's name is shown as loaded, and nothing more can be chosen.
    expect(screen.getByText("bills.xlsx", { selector: "strong" })).toBeInTheDocument();
    expect(screen.getByText("Loaded")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Upload" })).not.toBeInTheDocument();
  });

  it("lists each problem of a refused file", async () => {
    await open({
      [UPLOAD]: () =>
        answer(
          {
            detail: "The file was refused. Nothing was saved.",
            problem_count: 250,
            problems: [
              { sheet: "Bills", row: 3, column: "Amount", message: "has more than 2 decimals" },
              { sheet: null, row: null, column: null, message: "something general" },
            ],
          },
          422,
        ),
    });
    choose();

    press();

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Nothing was saved");
    expect(alert).toHaveTextContent("250 problems; the first 2 are shown");
    expect(within(alert).getByRole("row", { name: /Bills 3 Amount has more than 2/ })).toBeTruthy();
    expect(screen.queryByText("bills.xlsx was saved.")).not.toBeInTheDocument();
  });

  it.each([
    ["is unreachable", () => Promise.reject(new TypeError("network")), "Cannot reach the backend"],
    ["sends an empty error", () => new Response("", { status: 502 }), "status 502"],
    ["sends an unreadable success", () => new Response("<html>", { status: 200 }), "could not be"],
  ])("never reports success when the backend %s", async (_name, reply, shown) => {
    await open({ [UPLOAD]: reply });
    choose();

    press();

    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(shown));
    expect(screen.queryByText(/was saved\./)).not.toBeInTheDocument();
  });
});
