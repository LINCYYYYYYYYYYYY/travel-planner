import { describe, expect, it } from "vitest";
import { hoursLabel, inr, inrRange } from "./money";

describe("inr", () => {
  it("groups the Indian way", () => {
    expect(inr(950)).toBe("₹950");
    expect(inr(12500)).toBe("₹12,500");
    expect(inr(1234567)).toBe("₹12,34,567");
  });
  it("handles negatives", () => expect(inr(-1500)).toBe("-₹1,500"));
});
describe("inrRange", () => {
  it("collapses equal ends", () => expect(inrRange(500, 500)).toBe("₹500"));
  it("shows both ends", () => expect(inrRange(500, 1500)).toBe("₹500 to ₹1,500"));
});
describe("hoursLabel", () => {
  it("formats", () => {
    expect(hoursLabel(5)).toBe("5 h");
    expect(hoursLabel(5.5)).toBe("5 h 30 m");
  });
});
