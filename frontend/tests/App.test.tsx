import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { App } from "../src/App";
import { parseRoute } from "../src/router";
import { ENGAGEMENT, ID, answer, backend } from "./backend";

describe("top of the screen", () => {
  it("keeps the test-data warning and has no connection status or button", async () => {
    const server = backend({ "GET /api/engagements": () => answer([]) });

    render(<App />);
    await screen.findByText(/No engagements yet/);

    expect(screen.getByText(/only made-up or fully anonymised data/)).toBeInTheDocument();
    expect(screen.queryByText(/Backend:|Database:/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Check again" })).not.toBeInTheDocument();
    expect(server.calls.map((c) => c.key)).toEqual(["GET /api/engagements"]);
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

  it("says when an address has no screen", () => {
    backend({});
    window.location.hash = "#/nowhere";

    render(<App />);

    expect(screen.getByText(/no screen at this address/)).toBeInTheDocument();
  });
});
