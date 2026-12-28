/** Formats a date without a time, such as 2027-06-30. */
export function formatDate(date: string): string {
  // A date without a time is read as UTC, so it must be shown in UTC too.
  const text = new Date(date).toLocaleDateString("en-US", {
    dateStyle: "medium",
    timeZone: "UTC",
  });
  // A line never breaks at such a space.
  return text.replaceAll(" ", "\u00a0");
}

/** Shows the dates in a sentence of the rules, which write them as 2027-06-30. */
export function withReadableDates(reason: string): string {
  // A sentence about a name has no date of its own, and a name stays as it is.
  return reason.includes('"')
    ? reason
    : reason.replace(/\b\d{4}-\d{2}-\d{2}\b/g, formatDate);
}

/** Writes 2027-06-30 as 06/30/2027, as US certificates do. */
export function writeUsDate(date: string): string {
  const [year, month, day] = date.split("-");
  return `${month}/${day}/${year}`;
}

/** Reads a date that a person typed as 06/30/2027 or 2027-06-30, or null if it is no real day. */
export function readUsDate(typed: string): string | null {
  const text = typed.trim();
  const us = /^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$/.exec(text);
  const iso = us
    ? `${us[3]}-${us[1]?.padStart(2, "0")}-${us[2]?.padStart(2, "0")}`
    : text;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(iso)) return null;
  const day = new Date(iso);
  // February 30 would otherwise become a day in March.
  return !Number.isNaN(day.getTime()) && day.toISOString().startsWith(iso)
    ? iso
    : null;
}
