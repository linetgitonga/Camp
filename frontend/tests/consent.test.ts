import { describe, expect, it } from "vitest";

// Consent import validation mirrors the backend gate client-side for fast feedback.
export function validateImportRow(row: Record<string, string>): string[] {
  const errors: string[] = [];
  if (!row.consent_source) errors.push("consent_source required");
  if (!row.consent_date) errors.push("consent_date required");
  if (!row.phone && !row.phone_e164) errors.push("phone required");
  return errors;
}

describe("consent import validation", () => {
  it("rejects rows without consent", () => {
    expect(validateImportRow({ phone: "+254700000001" })).toContain("consent_source required");
  });
  it("accepts complete rows", () => {
    expect(
      validateImportRow({
        phone: "+254700000001",
        consent_source: "party_hq_csv",
        consent_date: "2026-01-01",
      })
    ).toEqual([]);
  });
});
