import { describe, expect, it } from "vitest";
import { themeFor } from "./theme";

describe("themeFor", () => {
  it("maps Goa to beaches", () => expect(themeFor("Goa", "Goa").id).toBe("beach"));
  it("maps Ooty to hills", () => expect(themeFor("Ooty", "Tamil Nadu").id).toBe("hills"));
  it("maps Jaipur to desert forts", () => expect(themeFor("Jaipur", "Rajasthan").id).toBe("desert"));
  it("maps Kerala to backwaters", () => expect(themeFor("Kerala", "Kerala").id).toBe("backwaters"));
  it("maps Andaman to islands", () => expect(themeFor("Andaman and Nicobar", "").id).toBe("island"));
  it("falls back to city", () => expect(themeFor("Pune", "Maharashtra").id).toBe("city"));
  it("does not match inside other words", () => expect(themeFor("Goalpara", "Assam").id).toBe("city"));
});
