import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";

// The name typed at the top of the screen. Tests that need it empty clear it themselves.
beforeEach(() => {
  window.localStorage.setItem("oak_actor", "Asha Made-up");
});

afterEach(() => {
  cleanup();
  window.localStorage.clear();
  vi.unstubAllGlobals();
  window.location.hash = "";
});
