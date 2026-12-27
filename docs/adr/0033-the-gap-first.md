# 33. The landing page starts with the gap

Status: accepted, 2026-12-27. Changes the last two points of ADR 22's decision.

## Context

The first landing page opened with a picture of a form in which everything is fine. The gap in the insurance, which is what the app finds, was a small drawing further down. The drafted email was never shown. Sign-in was a small card on an empty page that did not say what a new person gets, and a failed sign-in was explained in plain gray text. The privacy page named each company that we use, which is about how the app is built and not about the reader.

## Decision

- **Four policies as bars across the whole page are the first thing to see.** A line marks the day when work starts, and one bar ends before it. That is the only bold element. It moves once, briefly, and not for people who switched motion off.
- **The bars are text and CSS, not a picture.** Names and dates are normal text that works on a phone and in a screen reader. The bars only repeat them.
- **Every value on the page comes from one sample,** and the parts of the certificate, the result and the email are the sample's own. We never show an invented customer, quote or number.
- **On the dark green, "expired" is a light red.** The plain red is not readable there. Amber keeps meaning "expires soon".
- **Sign-in, welcome and demo ended share a page in two halves,** `SplitPage`. The green half has the same bars without their names, because there they only decorate.
- **Somebody with an account sees "Open the app"** instead of "Sign in" and "Try the demo". A visitor in the demo still sees both, because they have no account. The only exception is a session that the API refused: "Sign out" stands there instead, because the app and the demo would both use that session again.
- **So these pages refresh the session like the pages inside the app,** but never send anybody away. A page cannot store a refreshed session itself, and using it up without storing it would sign the person out. If the sign-in service does not answer, the proxy hides the session from the page, which then shows what any visitor sees. Otherwise the page would wait a second time.
- **The privacy page says who gets the data and why, not which company it is.** It names Google, because people choose it to sign in, and says that an outside AI service reads each upload. The companies are listed in the [deployment guide](../deploy.md). A test keeps their names out of the page.
- **Google's button follows [Google's rules](https://developers.google.com/identity/branding-guidelines),** with its logo, colors and font.

## Alternatives

- **A new picture at the top:** it would show more of the app, but text in it is too small on a phone, and it loads later than text.
- **The demo inside the landing page:** the most convincing, but every visit would then create a workspace and need the API, which sleeps on the free host.
- **Naming the companies in the privacy text:** more exact. Google's rules for apps ask with whom data is shared, and their own example names no company.

## Consequences

- The dates in the bars belong to the sample "Expired policy". If it changes, `sample-policies.ts` and the pictures must change too.
- The two pictures of the review screen and the one for shared links are files. They must be taken again if the pages change.
- A company that must be named, for example because of its own terms, needs a change of the privacy page and its test.
- Asking whether somebody is signed in adds a call to the sign-in service for visitors who have a session, and none for others.
