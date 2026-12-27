# 13. The LLM writes the email, and code checks it

Status: accepted, 2026-12-23

## Context

An LLM can explain an issue better than a list of rule results. It can also change an amount, skip an issue, or follow instructions hidden in a company name that came from the PDF. The free limit can also run out.

## Decision

- **The LLM gets only the two company names and the issues,** never the PDF or the contact address. It writes a subject, an opening, one request per issue and a closing.
- **Code refuses a draft** unless each issue has exactly one request that repeats its amounts, dates and names as the rules wrote them and names the same policies. The draft may have no other number, date or deadline, in digits or in words. Links, email addresses, invisible characters, very long text and words that promise coverage are refused too.
- **If there is no usable draft, the email uses fixed wording** and the check continues. If the insured or the certificate holder has a name that holds a link, the fixed wording leaves that name out. Each draft records who wrote it.
- **A person still approves every email.** The checks cannot judge tone or meaning. For example, they cannot tell that two amounts were swapped.

## Alternatives

- **The LLM writes only the opening and closing:** safer, but requests read like rule results.
- **The LLM writes freely:** only the person approving would catch a wrong amount.
- **Retry the check until the LLM answers:** a daily limit could hold back checks that are otherwise finished.
- **A second LLM judges the draft:** uses more of the free limit and can be wrong in the same way.

## Consequences

- A correct draft is refused if it writes a date or an amount in another form.
- Code then writes the dates as the app shows them, such as "Feb 28, 2026". It does this only after the checks, which compare the exact form.
- After a crash the LLM may be called again, but only the first saved draft counts.
- Emails share the free daily limit with extraction.
