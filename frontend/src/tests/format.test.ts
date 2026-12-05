import { describe, expect, it } from "vitest";
import {
  formatCurrencyCents,
  formatIstDateTime,
  formatShortDate,
  formatUtcDateTime,
} from "@/lib/format";

describe("IST timestamp localization", () => {
  it("converts a standard UTC ISO timestamp to 24-hour IST format", () => {
    expect(formatIstDateTime("2026-12-05T15:59:00Z")).toBe("Dec 5, 2026, 21:29 IST");
  });

  it("handles midnight date rollover into IST accurately", () => {
    expect(formatIstDateTime("2026-12-05T20:00:00Z")).toBe("Dec 6, 2026, 01:30 IST");
    expect(formatIstDateTime("2026-12-05T18:30:00Z")).toBe("Dec 6, 2026, 00:00 IST");
  });

  it("handles year rollover into IST accurately", () => {
    expect(formatIstDateTime("2026-12-31T20:00:00Z")).toBe("Jan 1, 2027, 01:30 IST");
  });

  it("formats equivalent timezone-offset representations identically", () => {
    const expected = "Dec 5, 2026, 21:29 IST";
    expect(formatIstDateTime("2026-12-05T15:59:00Z")).toBe(expected);
    expect(formatIstDateTime("2026-12-05T15:59:00")).toBe(expected);
    expect(formatIstDateTime("2026-12-05T21:29:00+05:30")).toBe(expected);
    expect(formatIstDateTime("2026-12-05T10:59:00-05:00")).toBe(expected);
    expect(formatIstDateTime(new Date("2026-12-05T15:59:00Z"))).toBe(expected);
  });

  it("handles null, undefined, empty, and invalid timestamps gracefully", () => {
    expect(formatIstDateTime(null)).toBe("—");
    expect(formatIstDateTime(undefined)).toBe("—");
    expect(formatIstDateTime("")).toBe("—");
    expect(formatIstDateTime("   ")).toBe("—");
    expect(formatIstDateTime("not-a-timestamp")).toBe("not-a-timestamp");
    expect(formatIstDateTime(new Date("invalid"))).toBe("—");
  });

  it("produces IST independent of the host or browser timezone without mutating Date inputs", () => {
    const instant = new Date("2026-12-05T15:59:00Z");
    const originalMs = instant.getTime();
    const formatted = formatIstDateTime(instant);
    expect(formatted).toBe("Dec 5, 2026, 21:29 IST");
    expect(formatted.endsWith(" IST")).toBe(true);
    expect(formatted).not.toContain("UTC");
    expect(formatted).not.toContain("GMT+5:30");
    expect(instant.getTime()).toBe(originalMs);
  });

  it("preserves date-only reporting buckets and explicit technical UTC inspection formatting", () => {
    expect(formatShortDate("2026-12-05")).toBe("Dec 5");
    expect(formatShortDate("2026-12-31")).toBe("Dec 31");
    expect(formatUtcDateTime("2026-12-05T15:59:00Z")).toBe("Dec 5, 2026, 15:59 UTC");
  });

  it("preserves original ISO strings, chronological sorting, and currency formatting", () => {
    const records = [
      { id: "late", occurred_at: "2026-12-05T20:00:00Z" },
      { id: "early", occurred_at: "2026-12-05T15:59:00Z" },
    ];
    const snapshot = records.map((r) => ({ ...r }));
    const sorted = [...records].sort(
      (a, b) => new Date(a.occurred_at).getTime() - new Date(b.occurred_at).getTime()
    );

    expect(sorted.map((r) => formatIstDateTime(r.occurred_at))).toEqual([
      "Dec 5, 2026, 21:29 IST",
      "Dec 6, 2026, 01:30 IST",
    ]);
    expect(records).toEqual(snapshot);
    expect(formatCurrencyCents(18925700, "USD")).toBe("$189,257.00");
  });
});
