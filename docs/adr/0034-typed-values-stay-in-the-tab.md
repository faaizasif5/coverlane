# 34. Typed values stay in the tab, and only there

Status: accepted, 2026-12-28

## Context

A person can type for minutes on the review page. Opening another page, going back or reloading lost all of it without a word. What they type comes from a certificate, so it can name companies and policies.

## Decision

- **Typed values wait in the memory of the tab** while a person moves around in the app: the fields and ticks of a check, a changed email, and the search of the vendor list. `KeepTyped` in the layout of the app holds them, so leaving the app or signing out removes them.
- **Nothing is stored on the computer or sent to our server.** The search is not in the address either, because names would then end up in server logs.
- **The browser asks before a reload or closing the tab,** but only if fields or an email were changed and not sent yet. The text of that question is the browser's own.
- **The pages of a check forget what was typed for a step that is over,** not the forms. The answer to a form can get lost although the step is done, and somebody else can have done it.
- **A number on the Overview leads to all the vendors it counts,** so it drops an earlier search.

## Alternatives

- **The browser's storage:** it would survive a reload, but leave data from certificates on a shared computer.
- **Drafts in our database:** these would survive everything and work on another computer. They need a table, rules for deleting them and an answer to two people who type at once. A review takes minutes, so this can wait.
- **Only a warning:** a person who wants to look something up on another page would still have to choose between that and their work.

## Consequences

- A reload still loses the values if the person says so, and so does a crash of the browser.
- Some browsers never ask, such as Safari on iPhones. A reload then loses the values without a word.
- If somebody else finishes the step first, the browser still asks until this tab opens a page of that check.
- A new form that takes more than a moment should use `useKept`, with a name that holds the ID of what it is about.
