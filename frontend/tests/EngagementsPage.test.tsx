import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { EngagementsPage } from "../src/pages/EngagementsPage";
import { ENGAGEMENT, ID, answer, backend } from "./backend";

const fill = (label: string | RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

function fillForm() {
  fireEvent.click(screen.getByRole("button", { name: "Create engagement" }));
  fill("Engagement reference", "DEMO-2");
  fill("Client name", "Another Made-up Client");
  fill("Client address", "12 Made-up Road");
  fill("Type of audit", "statutory");
  fill("Current year-end", "2026-03-31");
}

const submit = () => fireEvent.click(screen.getByRole("button", { name: "Create Engagement" }));

describe("engagement list", () => {
  it("shows loading and then each engagement with its year-end", async () => {
    backend({ "GET /api/engagements": () => answer([ENGAGEMENT]) });

    render(<EngagementsPage />);

    expect(screen.getByRole("status")).toHaveTextContent("Loading engagements");
    const link = await screen.findByRole("link", { name: /DEMO-1/ });
    expect(link).toHaveAttribute("href", `#/engagements/${ID}`);
    expect(link).toHaveTextContent("Year ended 31 Mar 2026");
  });

  it("shows only the list and a Create engagement button until it is pressed", async () => {
    backend({ "GET /api/engagements": () => answer([ENGAGEMENT]) });

    render(<EngagementsPage />);
    await screen.findByRole("link", { name: /DEMO-1/ });

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Client name")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Create engagement" }));
    expect(screen.getByRole("dialog")).toBeInTheDocument();
    expect(screen.getByLabelText("Client name")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("stops future year-ends and a previous year-end less than a year before", async () => {
    backend({ "GET /api/engagements": () => answer([]) });
    render(<EngagementsPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Create engagement" }));
    const today = new Date();
    const text = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;

    expect(screen.getByLabelText("Current year-end")).toHaveAttribute("max", text);
    fill("Current year-end", "2026-03-31");
    expect(screen.getByLabelText(/Previous year-end/)).toHaveAttribute("max", "2025-03-31");
    fill("Current year-end", "2024-02-29");
    expect(screen.getByLabelText(/Previous year-end/)).toHaveAttribute("max", "2023-02-28");
  });

  it("says when there are none", async () => {
    backend({ "GET /api/engagements": () => answer([]) });

    render(<EngagementsPage />);

    expect(await screen.findByText(/No engagements yet/)).toBeInTheDocument();
  });

  it("shows a failure and can try again", async () => {
    let down = true;
    backend({
      "GET /api/engagements": () =>
        down ? answer({ detail: "The database cannot be reached." }, 503) : answer([ENGAGEMENT]),
    });
    render(<EngagementsPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent("database cannot be reached");
    expect(screen.queryByText(/No engagements yet/)).not.toBeInTheDocument();

    down = false;
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    expect(await screen.findByRole("link", { name: /DEMO-1/ })).toBeInTheDocument();
  });
});

describe("new engagement", () => {
  it("sends what was typed and opens the new engagement", async () => {
    const server = backend({
      "GET /api/engagements": () => answer([]),
      "POST /api/engagements/with-data": () => answer(ENGAGEMENT, 201),
    });
    render(<EngagementsPage />);
    fillForm();

    submit();

    await waitFor(() => expect(window.location.hash).toBe(`#/engagements/${ID}`));
    const form = server.sent("POST /api/engagements/with-data")[0]?.init?.body as FormData;
    expect(Object.fromEntries(form.entries())).toEqual({
      reference: "DEMO-2",
      client_name: "Another Made-up Client",
      current_reporting_date: "2026-03-31",
      client_address: "12 Made-up Road",
      audit_type: "statutory",
      current_book_balance: "",
      prior_book_balance: "",
      recorded_by: "unused",
    });
  });

  it("asks for the client address and the type of audit", async () => {
    backend({ "GET /api/engagements": () => answer([]) });
    render(<EngagementsPage />);
    fireEvent.click(await screen.findByRole("button", { name: "Create engagement" }));

    expect(screen.getByLabelText("Client address")).toBeRequired();
    const type = screen.getByLabelText("Type of audit");
    expect(type).toBeRequired();
    expect(within(type).getByRole("option", { name: "Statutory audit" })).toBeInTheDocument();
    expect(within(type).getByRole("option", { name: "Tax audit" })).toBeInTheDocument();
  });

  it("sends the previous year-end when given", async () => {
    const server = backend({
      "GET /api/engagements": () => answer([]),
      "POST /api/engagements/with-data": () => answer(ENGAGEMENT, 201),
    });
    render(<EngagementsPage />);
    fillForm();
    fill(/Previous year-end/, "2025-03-31");

    submit();

    await waitFor(() => expect(server.sent("POST /api/engagements/with-data")).toHaveLength(1));
    const form = server.sent("POST /api/engagements/with-data")[0]?.init?.body as FormData;
    expect(form.get("prior_reporting_date")).toBe("2025-03-31");
  });

  it("sends the typed book balances with the typed name, and no file", async () => {
    window.localStorage.setItem("oak_actor", "Asha Made-up");
    const server = backend({
      "GET /api/engagements": () => answer([]),
      "POST /api/engagements/with-data": () => answer(ENGAGEMENT, 201),
    });
    render(<EngagementsPage />);
    fillForm();
    fill(/Previous year-end/, "2025-03-31");
    fill(/Current year book balance/, "150000.00");
    fill(/Previous year book balance/, "90000.50");
    expect(screen.queryByLabelText(/Filled template/)).not.toBeInTheDocument();

    submit();

    await waitFor(() => expect(server.sent("POST /api/engagements/with-data")).toHaveLength(1));
    const form = server.sent("POST /api/engagements/with-data")[0]?.init?.body as FormData;
    expect(form.get("current_book_balance")).toBe("150000.00");
    expect(form.get("prior_book_balance")).toBe("90000.50");
    expect(form.get("recorded_by")).toBe("Asha Made-up");
    expect(form.get("file")).toBeNull();
  });

  it.each([
    [
      answer({ detail: "An engagement with this reference already exists." }, 409),
      "already exists",
    ],
    [
      answer(
        { detail: [{ loc: ["body"], msg: "Value error, the prior year must end before" }] },
        422,
      ),
      "the prior year must end before",
    ],
    [
      answer({ detail: [{ loc: ["body", "client_name"], msg: "too short" }] }, 422),
      "Client name: too short",
    ],
  ])("shows why it was refused and keeps what was typed", async (reply, shown) => {
    backend({
      "GET /api/engagements": () => answer([]),
      "POST /api/engagements/with-data": () => reply,
    });
    render(<EngagementsPage />);
    fillForm();

    submit();

    expect(await screen.findByRole("alert")).toHaveTextContent(shown);
    expect(screen.getByLabelText("Engagement reference")).toHaveValue("DEMO-2");
    expect(window.location.hash).toBe("");
  });

  it("sends only once when pressed twice", async () => {
    let finish: (r: Response) => void = () => {};
    const server = backend({
      "GET /api/engagements": () => answer([]),
      "POST /api/engagements/with-data": () => new Promise<Response>((resolve) => (finish = resolve)),
    });
    render(<EngagementsPage />);
    fillForm();
    const form = screen.getByRole("button", { name: "Create Engagement" }).closest("form");

    fireEvent.submit(form as HTMLFormElement);
    fireEvent.submit(form as HTMLFormElement);

    expect(screen.getByRole("button", { name: "Creating…" })).toBeDisabled();
    expect(server.sent("POST /api/engagements/with-data")).toHaveLength(1);
    finish(answer(ENGAGEMENT, 201));
    await waitFor(() => expect(window.location.hash).toBe(`#/engagements/${ID}`));
  });
});
