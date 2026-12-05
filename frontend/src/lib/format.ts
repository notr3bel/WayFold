/**
 * Format integer minor currency units (cents) into a localized currency string
 * without using floating-point arithmetic for financial totals.
 */
export function formatCurrencyCents(cents: number, currency = "USD"): string {
  const negative = cents < 0;
  const absCents = Math.abs(cents);
  const whole = Math.floor(absCents / 100);
  const frac = absCents % 100;
  const formattedWhole = whole.toLocaleString("en-US");
  const symbol = currency === "USD" ? "$" : `${currency} `;
  return `${negative ? "-" : ""}${symbol}${formattedWhole}.${String(frac).padStart(2, "0")}`;
}

/**
 * Format basis points (e.g. 9145 -> 91.45%) using integer math.
 */
export function formatBps(bps: number): string {
  const whole = Math.floor(bps / 100);
  const frac = bps % 100;
  return `${whole}.${String(frac).padStart(2, "0")}%`;
}

const IST_DATE_TIME_FORMATTER = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "Asia/Kolkata",
  hourCycle: "h23",
});

const UTC_DATE_TIME_FORMATTER = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "UTC",
  hourCycle: "h23",
});

const SHORT_DATE_UTC_FORMATTER = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  timeZone: "UTC",
});

const NAIVE_ISO_DATETIME_RE = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/;

function parseTimestamp(value: string | Date | null | undefined): Date | null {
  if (value === null || value === undefined) return null;
  if (typeof value === "string") {
    const trimmed = value.trim();
    if (trimmed === "") return null;
    const normalized = NAIVE_ISO_DATETIME_RE.test(trimmed)
      ? `${trimmed.replace(" ", "T")}Z`
      : trimmed;
    const date = new Date(normalized);
    return Number.isNaN(date.getTime()) ? null : date;
  }
  const date = new Date(value.getTime());
  return Number.isNaN(date.getTime()) ? null : date;
}

/**
 * Format an ISO-8601 instant or Date in Indian Standard Time (Asia/Kolkata)
 * using a consistent 24-hour presentation independent of browser timezone.
 */
export function formatIstDateTime(iso: string | Date | null | undefined): string {
  if (iso === null || iso === undefined) return "—";
  if (typeof iso === "string" && iso.trim() === "") return "—";
  const date = parseTimestamp(iso);
  if (!date) return typeof iso === "string" ? iso : "—";
  return `${IST_DATE_TIME_FORMATTER.format(date)} IST`;
}

/**
 * Format an ISO-8601 instant or Date explicitly in UTC for technical inspection
 * and benchmark provenance fields.
 */
export function formatUtcDateTime(iso: string | Date | null | undefined): string {
  if (iso === null || iso === undefined) return "—";
  if (typeof iso === "string" && iso.trim() === "") return "—";
  const date = parseTimestamp(iso);
  if (!date) return typeof iso === "string" ? iso : "—";
  return `${UTC_DATE_TIME_FORMATTER.format(date)} UTC`;
}

/**
 * Format a date-only reporting bucket (YYYY-MM-DD) in UTC so the calendar
 * date never shifts across client timezones.
 */
export function formatShortDate(iso: string): string {
  const date = parseTimestamp(iso);
  if (!date) return iso;
  return SHORT_DATE_UTC_FORMATTER.format(date);
}
