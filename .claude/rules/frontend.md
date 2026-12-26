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
- Status never relies on color alone. Everything works by keyboard and at 375 px wide.
- Say "issues found" or "no issues found, please review". Never say a vendor is safe, covered or compliant.
- Label cached and synthetic results clearly. No fake testimonials, customers or usage numbers.
