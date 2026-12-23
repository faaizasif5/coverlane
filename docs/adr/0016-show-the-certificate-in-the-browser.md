# 16. The browser draws the certificate and highlights the evidence

Status: accepted, 2026-12-23

## Context

A person confirms every certificate (ADR 9), so the document has to be next to its fields, with the place of each value marked. The PDF comes from outside and is not trusted.

## Decision

- **The browser draws the PDF** with `react-pdf` (MIT), which uses Mozilla's `pdfjs-dist` (Apache-2.0). Both are served from our own site, not from a public CDN.
- **PDF.js's image decoders, fonts and color profiles are copied to our site** before each start and build. Without them, it draws some scans as an empty page and reports no error.
- **At most 5 pages are drawn,** which is also the most our reader accepts. "Open PDF" shows the rest.
- **Highlights are boxes over the page.** Their positions come from the text we extracted, as a share of the page, so they fit at any size.
- **Positions are measured from the visible part of a page.** A PDF can hide its edges with a crop box. Text that is only there is not read, because nobody could see it to confirm it.
- **The file goes from Storage through the API and the Next.js server** (ADR 14). The API reads the path from the organization's own row and checks that the file has not changed since it was uploaded.
- **Links, forms and scripts in the PDF are not shown or run.**

## Alternatives

- **The browser's own PDF viewer:** nothing to add, but it cannot mark a place, and phones often do not show it inside a page.
- **Our server turns pages into images:** nothing from the PDF reaches the browser, but it takes memory and time on a small host, for files we do not trust.
- **A signed link to Storage:** less traffic for our servers, but anyone who gets the link can open the file.

## Consequences

- The browser downloads PDF.js, about 0.5 MB compressed, only on this screen.
- Checks made before this decision keep their old positions. They are off only for PDFs with a crop box.
- If a browser cannot draw a file, the person can still open it in a new tab and confirm the fields.
