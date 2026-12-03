import { describe, expect, it } from "vitest";
import { productionApiUrlProblem } from "../production";

describe("production API URL", () => {
  it("requires an https origin and rejects an empty or local fallback", () => {
    expect(productionApiUrlProblem("https://api.example.com", true)).toBeNull();
    expect(productionApiUrlProblem("https://api.example.com/", true)).toBeNull();
    expect(productionApiUrlProblem("", true)).toBe("VITE_API_URL is required in production and must be the https API origin.");
    expect(productionApiUrlProblem(undefined, true)).toBe("VITE_API_URL is required in production and must be the https API origin.");
    expect(productionApiUrlProblem("http://localhost:8000", true)).toBe(
      "VITE_API_URL must be an https backend origin in production, not localhost.",
    );
    expect(productionApiUrlProblem("https://localhost/api", true)).toBe(
      "VITE_API_URL must be an https backend origin in production, not localhost.",
    );
    expect(productionApiUrlProblem("https://127.0.0.1", true)).toBe(
      "VITE_API_URL must be an https backend origin in production, not localhost.",
    );
    expect(productionApiUrlProblem("not a url", true)).toBe("VITE_API_URL must be an absolute https URL in production.");
    expect(productionApiUrlProblem("", false)).toBeNull();
    expect(productionApiUrlProblem("http://localhost:8000", false)).toBeNull();
  });
});
