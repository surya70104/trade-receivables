import { describe, expect, it } from "vitest";

import { formatDate, formatMoney } from "../src/format";

describe("money", () => {
  it.each([
    ["0.00", "₹0.00"],
    ["999.00", "₹999.00"],
    ["1000.5", "₹1,000.50"],
    ["174450.85", "₹1,74,450.85"],
    ["1234567.50", "₹12,34,567.50"],
    ["-1500.00", "-₹1,500.00"],
    ["100", "₹100.00"],
    // Too large for a JavaScript number to hold exactly.
    ["9999999999999999.99", "₹9,99,99,99,99,99,99,999.99"],
  ])("shows %s as %s", (value, shown) => {
    expect(formatMoney(value)).toBe(shown);
  });

  it.each(["", "abc", "1.005", "1e5", "1,000"])("leaves %j alone", (value) => {
    expect(formatMoney(value)).toBe(value);
  });
});

describe("dates", () => {
  it("shows the same day it was given", () => {
    expect(formatDate("2026-03-31")).toBe("31 Mar 2026");
    expect(formatDate("2025-01-01")).toBe("1 Jan 2025");
    expect(formatDate("2025-13-01")).toBe("2025-13-01");
  });
});
