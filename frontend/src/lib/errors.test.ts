import { describe, expect, it } from "vitest";
import { errorMessage } from "./errors";

describe("errorMessage", () => {
  it("reads a string detail", () => expect(errorMessage({ detail: "Busy" })).toBe("Busy"));
  it("joins validation messages", () =>
    expect(errorMessage({ detail: [{ msg: "a" }, { msg: "b" }] })).toBe("a. b"));
  it("falls back for unknown bodies", () => expect(errorMessage(null)).toBe("Something went wrong. Try again."));
});
