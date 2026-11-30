import { describe, expect, it } from "vitest";
import { errorMessage } from "./api";
import { moveItem, tripDays } from "./trip";

describe("tripDays", () => {
  it("includes both ends and crosses months", () => {
    expect(tripDays("2027-01-31", "2027-02-02")).toEqual(["2027-01-31", "2027-02-01", "2027-02-02"]);
  });
});

describe("moveItem", () => {
  it("swaps neighbours", () => expect(moveItem([1, 2, 3], 1, -1)).toEqual([2, 1, 3]));
  it("ignores moves past either end", () => expect(moveItem([1, 2], 1, 1)).toEqual([1, 2]));
});

describe("errorMessage", () => {
  it("reads both FastAPI error shapes", () => {
    expect(errorMessage({ detail: "Trip not found" })).toBe("Trip not found");
    expect(errorMessage({ detail: [{ msg: "Bad date" }] })).toBe("Bad date");
    expect(errorMessage(null)).toContain("Something went wrong");
  });
});
