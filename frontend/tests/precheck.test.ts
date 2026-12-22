import { describe, expect, it } from "vitest";

// Compliance pre-check panel: surfaces blocked reasons from the backend 400 body.
export function summarizePrecheck(detail: unknown): string {
  const d = detail as { ok?: boolean; blocked?: { reason: string }[] } | null;
  if (!d) return "no result";
  if (d.ok) return "pass";
  const reasons = (d.blocked ?? []).map((b) => b.reason).join(", ");
  return `blocked: ${reasons}`;
}

describe("pre-check panel", () => {
  it("summarizes blocked reasons", () => {
    expect(summarizePrecheck({ ok: false, blocked: [{ reason: "no_consent" }] })).toBe(
      "blocked: no_consent"
    );
  });
  it("handles passes", () => {
    expect(summarizePrecheck({ ok: true })).toBe("pass");
  });
});
