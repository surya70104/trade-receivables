import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";
import { parseRoute } from "../src/router";
import { ENGAGEMENT, HEALTH, ID, answer, backend } from "./backend";

const LIST = { "GET /api/engagements": () => answer([]) };

describe("connection status", () => {
  it("shows backend and database connected, with the data warning", async () => {
    backend(LIST);

    render(<App />);

    expect(await screen.findByText("Backend: connected")).toBeInTheDocument();
    expect(screen.getByText("Database: connected")).toBeInTheDocument();
    expect(screen.getByText(/only made-up or fully anonymised data/)).toBeInTheDocument();
  });

  it.each([
    ["not_configured", "Database: not set up yet"],
    ["unreachable", "Database: cannot be reached"],
  ])("shows a %s database", async (database, shown) => {
    backend({ ...LIST, "GET /api/health": () => answer({ ...HEALTH, database }) });

    render(<App />);

    expect(await screen.findByText(shown)).toBeInTheDocument();
  });

  it.each([
    ["an error", () => answer({}, 500)],
    ["nothing", () => Promise.reject(new Error("network down"))],
    ["an unknown database state", () => answer({ ...HEALTH, database: "maybe" })],
    ["another app", () => answer({ ...HEALTH, module: "working-paper-binder" })],
  ])("shows not connected when the backend gives %s", async (_name, reply) => {
    backend({ ...LIST, "GET /api/health": reply });

    render(<App />);

    expect(await screen.findByText(/Backend: not connected/)).toBeInTheDocument();
  });

  it("recovers when checked again", async () => {
    let down = true;
    backend({
      ...LIST,
      "GET /api/health": () => (down ? answer({}, 500) : answer(HEALTH)),
    });
    render(<App />);
    await screen.findByText(/Backend: not connected/);

    down = false;
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));

    expect(await screen.findByText("Backend: connected")).toBeInTheDocument();
  });
});

describe("navigation", () => {
  it("reads addresses and refuses odd ids", () => {
    expect(parseRoute("")).toEqual({ name: "engagements" });
    expect(parseRoute("#/")).toEqual({ name: "engagements" });
    expect(parseRoute(`#/engagements/${ID}`)).toEqual({ name: "engagement", id: ID });
    for (const bad of ["#/engagements/..", "#/engagements/1/x", "#/engagements/%2F", "#/other"]) {
      expect(parseRoute(bad)).toEqual({ name: "not-found" });
    }
  });

  it("moves from the list to an engagement and back", async () => {
    backend({
      "GET /api/engagements": () => answer([ENGAGEMENT]),
      [`GET /api/engagements/${ID}`]: () => answer(ENGAGEMENT),
    });
    render(<App />);

    fireEvent.click(await screen.findByRole("link", { name: /DEMO-1/ }));

    expect(await screen.findByRole("heading", { name: "Made-up Client" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("link", { name: /All engagements/ }));
    expect(await screen.findByRole("heading", { name: "Engagements" })).toBeInTheDocument();
  });

  it("says when an address has no screen", async () => {
    backend({});
    window.location.hash = "#/nowhere";

    render(<App />);

    expect(screen.getByText(/no screen at this address/)).toBeInTheDocument();
    await screen.findByText("Backend: connected");
  });
});
