import type { Evidence } from "./evidence";

// A sharp, enlarged page has many of them, and five pages would use too much memory.
const MAX_PIXELS = 4_000_000;

/** The size of a page in points, as our own reader measures it. */
export interface PageSize {
  width: number;
  height: number;
}

export function heightAt(width: number, size: PageSize): number {
  return Math.floor((width * size.height) / size.width);
}

/** As sharp as the screen allows, unless the page is too large for that. */
export function sharpness(width: number, size: PageSize): number {
  return Math.min(
    window.devicePixelRatio,
    Math.sqrt(MAX_PIXELS / (width * heightAt(width, size))),
  );
}

export function visibleSize(view: number[], rotate: number): PageSize {
  const [left = 0, bottom = 0, right = 0, top = 0] = view;
  const [width, height] = [right - left, top - bottom];
  return rotate % 180 === 0
    ? { width, height }
    : { width: height, height: width };
}

/** Marks places on a page of this size. */
export function Highlights({
  size,
  evidence,
  isPart = false,
}: {
  size: PageSize | undefined;
  evidence: Evidence[];
  /** In a section's window, not in the whole certificate. */
  isPart?: boolean;
}) {
  if (!size) return null;
  const percent = (part: number, whole: number) => `${(part / whole) * 100}%`;
  return evidence.map(({ box }) => (
    <div
      key={`${box.left} ${box.top}`}
      data-evidence={isPart ? undefined : true}
      data-mark
      className="pointer-events-none absolute z-10 -m-1 box-content rounded-sm border-2 border-teal bg-teal/20 p-0.5 mix-blend-multiply"
      style={{
        left: percent(box.left, size.width),
        top: percent(box.top, size.height),
        width: percent(box.right - box.left, size.width),
        height: percent(box.bottom - box.top, size.height),
      }}
    />
  ));
}
