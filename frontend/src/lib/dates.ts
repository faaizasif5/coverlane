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
