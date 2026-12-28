---
paths:
  - "frontend/**/*.{ts,tsx,css}"
---

# Frontend

- Take API types from `src/lib/api/schema.d.ts`. Never write them by hand or edit that file.
- Take the name, tagline and logo from `src/lib/brand.ts`. Never hardcode them.
- Use the color tokens in `globals.css` (ADR 22). For small text, use `link` and the `-text` colors, because the plain ones are too light.
- Green means that something was done. Never use it for "no issues found".
- Pages outside the app use `PublicPage` or `SplitPage` (ADR 33). Pages inside the app use `Page`, and vendor states use `StandingBadge`.
- Every view that loads data has loading, empty and error states.
- Forms use `SubmitButton`, never a `disabled` button while they work, because the keyboard would lose its place. What takes longer to type uses `useKept` (ADR 34).
- Dates are typed through `DateInput` (ADR 22), never `<input type="date">`.
- Show the sentences of the rules through `withReadableDates`.
- Status never relies on color alone. Everything works by keyboard and at 375 px wide.
- Say "issues found" or "no issues found, please review". Never say a vendor is safe, covered or compliant.
- Label cached and synthetic results clearly. No fake testimonials, customers or usage numbers.
