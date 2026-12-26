/** Returns where a day lies between these days, in percent, with some room on both sides. */
export function scaleFor(days: string[]): (day: string) => number {
  const times = days.map((day) => Date.parse(day));
  const first = Math.min(...times);
  const length = Math.max(...times) - first || 1;
  return (day) => 3 + ((Date.parse(day) - first) / length) * 94;
}
