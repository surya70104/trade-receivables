import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { App } from "../src/App";

const HEALTH = {
  status: "ok",
  module: "trade-receivables",
  version: "0.1.0",
  database: "not_configured",
};

const answer = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

describe("backend connection", () => {
  it("shows connected when the health check succeeds", async () => {
    const fetchMock = vi.fn().mockResolvedValue(answer(HEALTH));
    vi.stubGlobal("fetch", fetchMock);

    render(<App />);

    expect(await screen.findByText("Connected (version 0.1.0)")).toBeInTheDocument();
    expect(screen.getByText("Database: not set up yet")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith("/api/health");
  });

  it.each([
    ["connected", "Database: connected"],
    ["unreachable", /Database: cannot be reached/],
  ])("shows a %s database", async (database, shown) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(answer({ ...HEALTH, database })));

    render(<App />);

    expect(await screen.findByText(shown)).toBeInTheDocument();
  });

  it.each([
    ["the backend returns an error", () => Promise.resolve(answer({}, 500))],
    ["the backend cannot be reached", () => Promise.reject(new Error("network down"))],
    [
      "the database answer is unknown",
      () => Promise.resolve(answer({ ...HEALTH, database: "maybe" })),
    ],
    [
      "a different app answers",
      () => Promise.resolve(answer({ ...HEALTH, module: "working-paper-binder" })),
    ],
  ])("shows not connected when %s", async (_name, reply) => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(reply));

    render(<App />);

    expect(await screen.findByText(/Not connected/)).toBeInTheDocument();
  });

  it("recovers when checked again", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValueOnce(new Error("down")).mockResolvedValue(answer(HEALTH)),
    );

    render(<App />);
    await screen.findByText(/Not connected/);
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));

    expect(await screen.findByText("Connected (version 0.1.0)")).toBeInTheDocument();
  });
});
