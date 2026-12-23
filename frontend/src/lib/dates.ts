/** Formats a date without a time, such as 2027-06-30. */
export function formatDate(date: string): string {
  // A date without a time is read as UTC, so it must be shown in UTC too.
  return new Date(date).toLocaleDateString("en-US", {
    dateStyle: "medium",
    timeZone: "UTC",
  });
}
