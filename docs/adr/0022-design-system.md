# 22. One design system for the whole interface

Status: accepted, 2026-12-24. The last two points of the decision changed in ADR 33.

## Context

The first screens used one narrow column, the system font and one accent color. There was no menu, every box had the same weight, and warnings had no color of their own. The interface needed a clear structure before launch, without changing how anything works.

## Decision

- **All colors are variables in `globals.css`.** Forest is for the sidebar and main actions, teal for links and what is selected. Warning, error, success and information have three colors each: one for icons and bars, a pale one for backgrounds, and a darker one for text.
- **Text always reaches a contrast of 4.5, and borders of form fields reach 3.** The plain teal and amber do not (4.40 and 3.64 on white), which is why there are darker ones for text.
- **Green means that something was done,** such as saved, sent or fixed. "No issues found, please review" is teal, because green would look like an approval.
- **Status always has words and an icon** as well as a color.
- **A menu with three items:** Overview, Vendors and Settings. It shrinks to icons on a tablet, or when a page needs the width, and is behind a button on a phone.
- **Vendors is a page of its own** with search and a filter. Overview keeps the vendors grouped by urgency. Both use the list that the API already returned.
- **Searching happens in the browser,** and the text is not put in the address, so names do not end up in server logs.
- **Review progress counts answers, never a review.** "1 to fill in, 5 of 6 sections ready" is something the app knows. Whether a person compared a value with the document is not, so it never says "checked". The count and the confirmation use the same function, so they cannot disagree.
- **A small screen hides the document or the fields and keeps both loaded.** Nothing typed is lost, and the document is not loaded again.
- **An enlarged page is drawn with at most 4 million pixels.** Five sharp pages at 200% would otherwise use too much memory.
- **Date fields are our own `DateInput`,** always MM/DD/YYYY as on US certificates. A browser's date field follows the language of the browser, so 07/04 could mean April 7. The calendar is still the browser's, so this needs no library.
- **Durations are shown only for automatic steps.** The time before a person's step is waiting, not work.
- **Pages outside the app share one frame,** `PublicPage`, with a notice in every footer, now that this is an early version (ADR 36). On the dark top, `data-on-forest` changes the color variables, so buttons and texts need no second version.
- **The landing page shows the real review screen,** taken from a sample. A phone gets a picture of the phone view.

## Alternatives

- **One page for Overview and Vendors:** fewer pages, but a long list hides what is urgent.
- **A finished dashboard template:** faster, but it brings parts we do not need, such as charts and notifications.
- **Dark mode:** every color would need a second, checked version. Nobody has asked for it.

## Consequences

- `lucide-react` is a new dependency for icons (ISC license).
- Inter comes from Google's font service during the build and is then served by our own site.
- Filtering in the browser works for hundreds of vendors. Thousands would need paging in the API.
