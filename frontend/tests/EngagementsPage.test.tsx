import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { EngagementsPage } from "../src/pages/EngagementsPage";
import { ENGAGEMENT, ID, answer, backend } from "./backend";

const fill = (label: string | RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

function fillForm() {
  fill("Engagement reference", "DEMO-2");
  fill("Client name", "Another Made-up Client");
  fill("Current year-end", "2026-03-31");
}

const submit = () => fireEvent.click(screen.getByRole("button", { name: "Create engagement" }));

describe("engagement list", () => {
  it("shows loading and then each engagement with its year-end", async () => {
    backend({ "GET /api/engagements": () => answer([ENGAGEMENT]) });

    render(<EngagementsPage />);

    expect(screen.getByRole("status")).toHaveTextContent("Loading engagements");
    const link = await screen.findByRole("link", { name: /DEMO-1/ });
    expect(link).toHaveAttribute("href", `#/engagements/${ID}`);
    expect(link).toHaveTextContent("Year ended 31 Mar 2026");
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
      "POST /api/engagements": () => answer(ENGAGEMENT, 201),
    });
    render(<EngagementsPage />);
    fillForm();

    submit();

    await waitFor(() => expect(window.location.hash).toBe(`#/engagements/${ID}`));
    expect(JSON.parse(String(server.sent("POST /api/engagements")[0]?.init?.body))).toEqual({
      reference: "DEMO-2",
      client_name: "Another Made-up Client",
      current_reporting_date: "2026-03-31",
      prior_reporting_date: null,
    });
  });

  it("sends the previous year-end when given", async () => {
    const server = backend({
      "GET /api/engagements": () => answer([]),
      "POST /api/engagements": () => answer(ENGAGEMENT, 201),
    });
    render(<EngagementsPage />);
    fillForm();
    fill(/Previous year-end/, "2025-03-31");

    submit();

    await waitFor(() => expect(server.sent("POST /api/engagements")).toHaveLength(1));
    expect(String(server.sent("POST /api/engagements")[0]?.init?.body)).toContain(
      '"prior_reporting_date":"2025-03-31"',
    );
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
      "POST /api/engagements": () => reply,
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
      "POST /api/engagements": () => new Promise<Response>((resolve) => (finish = resolve)),
    });
    render(<EngagementsPage />);
    fillForm();
    const form = screen.getByRole("button", { name: "Create engagement" }).closest("form");

    fireEvent.submit(form as HTMLFormElement);
    fireEvent.submit(form as HTMLFormElement);

    expect(screen.getByRole("button", { name: "Creating…" })).toBeDisabled();
    expect(server.sent("POST /api/engagements")).toHaveLength(1);
    finish(answer(ENGAGEMENT, 201));
    await waitFor(() => expect(window.location.hash).toBe(`#/engagements/${ID}`));
  });
});
