# Eval results

Two kinds of certificates, never mixed: real ones, tested by hand, and our own synthetic ones, which `pnpm eval` runs. **The app does not read real certificates well enough to skip the person.**

## 2026-12-25, test on new scans: fixes for damaged text

**The fixes gain nothing, so we took them out** ([ADR 30](adr/0030-no-answer-without-support.md)). On the scans that we knew, they had raised the correct fields from 61% to 67%. This test used ten public scans that the app had never read, from nine public bodies. We finished the code and set the rule first, then looked for the scans and wrote down the answers. The model read each picture once, and all columns use that same reading.

| Result (240 fields) | v0.7.0 | With all fixes | What stays |
|---|---|---|---|
| Correct value, or correctly not stated | 138 (58%) | 137 (57%) | 136 (57%) |
| "Please check", and right | 57 | 59 | 59 |
| "Please check", but wrong | 21 | 16 | 18 |
| Left empty for a person | 20 | 25 | 24 |
| Reported missing, but stated | 1 | 1 | 1 |
| Wrong value shown as read | 3 | 2 | 2 |

| Rule, set before we looked for scans | Result |
|---|---|
| No value wrongly shown as read or as missing that v0.7.0 would not show | Passed, no new one |
| At least 3 percentage points more correct without a person | **Failed,** 0.4 points fewer |
| No more wrong "yes" suggestions than v0.7.0 | Passed, 1 instead of 5 |

- **No single certificate decides this.** Eight of the ten have as many correct fields as before, one gained a field and one lost two.
- **The fixes fitted the scanners that we knew.** Their main part repaired letters that a line of the form had cut off. Only one of the new scans has a name like that. The others have other wrong letters, dates without their slashes, and names that cannot be read.
- **Two stricter rules stay,** because they only send more to a person: a "yes" from the remarks that the text does not support is left empty, and a policy number must fill its box. They cost two correct fields here. In return, four wrong suggestions of "yes" and one wrong value shown as read are gone.
- **The model is not the limit.** It was right on 221 of the 240 fields (92%). The text behind the scans confirms too few of them.

**Three values that v0.7.0 shows as read are wrong, all on one certificate.** Its scanner cut off the right edge of the page, so a limit ends in "500," and the app reads $500. The same happened to a second limit. **Both go to a person since the day after this test** ([ADR 31](adr/0031-limits-cut-off.md)), which changed no other field of the 60 real certificates. The tables above are from before. In the third case, the box has two policy numbers and the app showed the first. That one now goes to a person. On the same certificate, the row for auto liability has only the letter of its insurer, and the app reports the insurer as missing.

**What the covers missed.** We looked at all ten pictures before they were sent. All contacts, phone numbers, email addresses and signatures were covered. The names of three people were still visible: two agents below their company's address, and an owner in the remarks. We covered these by hand.

**Limits of this test:** ten certificates are few, and two come from one public body. We replaced one certificate before any reading, because an earlier test had already used it. We measured the column "What stays" after we knew the result, but had chosen its two rules before. A review then found gaps in how they were built. Closing them changed no field of these ten or of the 50 older certificates. These ten are no longer new, so the next change needs others.

## 2026-12-25, final test: finding the boxes by the form's layout

**It passes our rule, so it stays** ([ADR 29](adr/0029-form-layout.md)). We finished the code first. Then we looked for ten public certificates that the app had never read, from seven public bodies, and wrote down the answers. The model read each picture once, and both columns use that same reading. Only our check differs.

| Result (240 fields) | Check before | Check with the layout |
|---|---|---|
| Correct value, or correctly not stated | 161 (67%) | 193 (80%) |
| "Please check", and right | 51 | 19 |
| "Please check", but wrong | 11 | 11 |
| Left empty for a person | 17 | 17 |
| Reported missing, but stated | 0 | 0 |
| Wrong value shown as read | 0 | 0 |

| Rule, set before we looked for certificates | Result |
|---|---|
| No value wrongly shown as read or as missing that the check before would not show | Passed, none in either |
| At least 3 percentage points more correct without a person | Passed, 13.3 points |

- **Do not compare the 80% with the older tests.** These certificates were easier: only one of the ten is a scan. The check before got 67% here, and 50% to 59% in the two tests below. Only the difference between the two columns says something about the layout.
- **No certificate decides the result.** Eight got better by 1 to 9 fields, two stayed the same and none lost a field. Without the two that gained the most, it would still be 18 more of 192.
- **The gain is mostly insurers:** 22 of the 32 fields. Six are dates, all on the scan, which went from 6 to 15 of its 24 fields. Three are limits, and one is a yes/no column.
- **A person has less to check.** The certificates state 160 values. The app fills in 157 of them correctly either way. Before, 106 needed no check, and now 138 do not.
- **It still fails the pass mark** in [ADR 9](adr/0009-person-confirms-extraction.md), which asks for 90% correct. Two certificates caused 28 of the 47 fields that are left to a person. One of them has no layout that we could find.

**What the covers missed.** We looked at all ten pictures before they were sent. The layout was used on eight of them, and the older covers on the other two.

- **On three, a person's name was still visible:** two as a line of the certificate holder without "Attn", and one after "c/o". The app cannot tell such a name from a company's.
- **On two, the cover over an "Attn" line was a little too low,** so the tips of a few letters could be seen.
- **We covered these by hand,** so the readings do not show if a visible name changes anything. In the app, they would have been sent.
- **The new covers did not make the reading worse.** Before this test, the model read ten certificates that we know again. It had 232 of 240 values right, compared with 227 with the older covers. Some of the hand covers from earlier tests were still on them.

**Limits of this test:** ten certificates are few, and there are two pairs from the same company in different years. After the readings had started, but before we saw a result, we made one more change: a page whose text is upside down or sideways is not sent. It does not change any of these ten pictures. These certificates are no longer new, so the next change needs others.

## 2026-12-25, fair test: text recognition in the visitor's browser

**It misses our rule, so we do not build it.** The trial below had used certificates that we knew. This test used ten public ones that the app had never read, all of them scans, from six public bodies. We wrote down the answers first. The model read each picture once, and both columns use that same reading. Only the text that must confirm it differs.

| Result (240 fields) | Text behind the scan, as in the app | Recognized in Chrome |
|---|---|---|
| Correct value, or correctly not stated | 119 (50%) | 132 (55%) |
| "Please check", and right | 92 | 65 |
| "Please check", but wrong | 13 | 13 |
| Left empty for a person | 16 | 30 |
| Reported missing, but stated | 0 | 0 |
| Wrong value shown as read | 0 | 0 |

| Rule, set before we looked for certificates | Result |
|---|---|
| No more wrong values shown as read than today | Passed, none in either |
| At least 10 percentage points more correct without a person | **Failed,** 5.4 points |

- **We had first thought of 5 points,** which it would just have reached. We chose 10 before the test, because the gain on scans was 15 to 17 points in the trial. We changed nothing after seeing the result. Accepting a value if either text confirms it gives 139 (58%), which also misses the rule.
- **It helps on most certificates and hurts on one.** Six got better by 3 to 6 fields, two stayed the same and one lost 1 field. One lost 13. Without that one, the gain would be 12 points. Such a certificate can come again, so this does not save the idea.
- **Why that one got worse:** its remarks have the date of an event. The old text garbles it, but the browser reads it correctly. The app then leaves 14 fields open that the certificate does not state, because the date could belong to another policy. That caution is on purpose ([ADR 27](adr/0027-reading-pictures.md)). So today's correct answers there are partly luck.
- **Both fill in the same values.** The certificates state 175, and 164 are filled in correctly either way. Today 72 of these need no check. With the browser it would be 99.
- **It was slower this time:** 17 to 25 seconds a page on a laptop that ran on battery. After ten pages in a row, the browser tab had used up to 1.6 GB.

**What we found in the app itself:**

- **Dates written as MM-DD-YYYY are not understood.** The model copied four of them correctly, but the app left them empty.
- **On five of the ten, the app would have sent something private.** On one it was a phone number, because the text behind the scan splits it in the middle of a group of digits. The others were names of business contacts, their user names, a fax line and a square code, which the app does not look for. We saw this before sending anything and covered all of it by hand.

**Limits of this test:** ten certificates are few. Two came from a public body that is also in the older set. We covered details by hand on five, as described above. These ten are no longer new either.

## 2026-12-25, what holds the result back

We counted the reason for every field that was not right, in the saved picture readings of all 40 real certificates (960 fields).

| Reason | Fields |
|---|---|
| Correct without a person | 585 (61%) |
| **Our check:** the model is right and the text has the value, but our check did not accept it | 155 (16%) |
| **The text behind the scan:** the model is right, but the text does not have the value | 89 (9%) |
| **The model:** the value is wrong | 50 (5%) |
| Our check: a correct yes or no that it could not confirm | 38 (4%) |
| Left empty: 28 that the certificate does not state, and 15 that it does | 43 (4%) |

- **Our own check costs the most, not the model.** In 116 of the 155 cases it does not find the value in the place where the form has it, mostly an amount, a date or a name. In 37 it finds the value but doubts it, because another date or amount on the page is left over.
- **155 is the most that we could gain there, not a promise.** The count only asks if a line of the text has the value anywhere. The same amount can also stand for something else.
- **The check must get better at finding the right place, not less strict.** A person can correct an open field, but would not look at a wrong value that is shown as read.
- **We counted this after the tests.** A change made because of it needs new certificates.

## 2026-12-25, final test: 10 new real certificates

**This is our fairest result for scans and other files together.** The app had never read these ten public certificates, and we wrote down the answers first. Each was read once by the finished code, with `qwen/qwen3.8-27b` on Groq ([ADR 27](adr/0027-reading-pictures.md)). Afterwards we read them once from their text only, as the app does without a picture model.

| Result | Text only (240 fields) | With the picture (240 fields) | Picture, 6 scans (144) | Picture, 4 others (96) |
|---|---|---|---|---|
| Correct value, or correctly not stated | 117 (49%) | 141 (59%) | 60 (42%) | 81 (84%) |
| "Please check", and right | - | 64 | 53 | 11 |
| "Please check", but wrong | - | 11 | 8 | 3 |
| Left empty for a person | 102 | 23 | 22 | 1 |
| Reported missing, but stated | 19 | 0 | 0 | 0 |
| Wrong value shown as read | 2 | 1 | 1 | 0 |

- **It fails the pass mark** in [ADR 9](adr/0009-person-confirms-extraction.md), which asks for no wrong value and 90% correct. So a person still confirms every certificate.
- **It meets the rule from our trial, but only just:** at least 55% correct, at least 80% of the "Please check" values right (85%), and at most 2 wrong values in 480 fields. One in 240 is exactly that rate.
- **A person has much less to type.** The certificates state 172 values. The app filled in 158 of them correctly, 94 without asking for a check. From the text alone it filled in 58.
- **The wrong value:** the model answered "additional insured: yes" from a remark that is not on the page, and our check accepted it because of the printed words "If yes, describe" in that column. We fixed this after the test, so the fix is not in these numbers and was not tested on new certificates.
- **The model is not the main limit.** It was right on 221 of the 240 fields (92%). On scans, the damaged text behind the picture confirms too few of them.
- **Two scans did worst.** On one, nothing could be confirmed. The other has older dates in its remarks, so the app left 16 fields open that the certificate does not state.

**Limits of this test:** ten certificates are few, and nine of them were made for a public body that is also in the older set. On two, we also covered a person's name by hand, which the app would have sent. For the reading from text only, we removed the contact box and signature, which the app does not do. We changed the comparison once after the run, before we looked at any result.

These ten are no longer new. We used them once more in each of the two trials below and chose no setting by them. But the fix above came from one of them. The next change needs others.

## 2026-12-25, trial: text recognition in the visitor's browser

**This is not in the app,** and the fair test above decided against it. It is the trial below, repeated inside a browser, where it costs nothing. We used [PaddleOCR.js](https://github.com/PaddlePaddle/PaddleOCR/tree/main/paddleocr-js) 0.4.2 with its smallest model, PP-OCRv6 tiny, and drew the page at 150 dpi. We chose both on the older certificates.

| Correct without a person | Text behind the scan | Recognized in Chrome |
|---|---|---|
| 20 older certificates (480 fields) | 325 (68%) | 392 (82%) |
| Of these, 16 scans (384) | 239 (62%) | 306 (80%) |
| 10 newer certificates (240 fields) | 141 (59%) | 163 (68%) |
| Of these, 6 scans (144) | 60 (42%) | 82 (57%) |

We set this rule before the trial:

| Rule | Result |
|---|---|
| No wrong value shown as read | Passed, on all 30. This is weaker than it looks: two earlier mistakes on these same certificates had already been fixed. |
| At least 76% correct on the older scans | Passed, 80% |
| At most 30 seconds a page without the graphics chip, and 90 on a computer slowed down four times | Passed, 7 to 12 seconds and 64 seconds |
| At most 40 MB on the first visit, and nothing later | Passed if the server compresses the files: about 20 MB. Without that, it would be 59 MB and fail. A second visit loaded nothing. |
| Works in Chrome, Edge and Safari's engine | **Only partly.** Edge read the same as Chrome. Safari's engine needed 16 to 17 seconds and worked only without a background worker, so the page would freeze meanwhile. |

- **Real Safari and phones are untested.** We used a test build of Safari's engine for Windows. It lacks a feature that the tool needs in a background worker.
- **It needs a lot of memory:** the browser tab used up to 900 MB for one page. That may be too much for a phone.
- **The larger model is not an option.** It needed 67 seconds for a page, and the tab crashed in one of our runs.
- **The trial itself sent nothing anywhere.** It reused the picture readings that Groq gave in the earlier tests. In the app, Groq would still receive the picture.

## 2026-12-25, trial: our own text recognition as the second witness

**This is not in the app.** The text behind a scan was guessed by old scanning software. We recognized the same pages again on a developer's computer with [RapidOCR](https://github.com/RapidAI/RapidOCR) 3.10.1, which is free, and compared the saved picture readings with that text. Files that are not scans kept their own text.

| Correct without a person | Text behind the scan | Our own recognition |
|---|---|---|
| 20 older certificates (480 fields) | 325 (68%) | 396 (83%) |
| Of these, 16 scans (384) | 239 (62%) | 310 (81%) |
| 10 newer certificates (240 fields) | 141 (59%) | 165 (69%) |
| Of these, 6 scans (144) | 60 (42%) | 84 (58%) |

- **It helps, and showed no wrong value as read** in the end. It first confirmed one on the older certificates, because the model had copied the limit of only one of two umbrella policies. That was a gap in our comparison, and it is fixed.
- **It does not fit the free host.** With lighter settings, one page needed 22 seconds of a full processor and 485 MB, or 27 seconds and 364 MB. The host has a tenth of a processor and 512 MB for everything. We did not measure how well these lighter settings read. (Corrected: this page first said 70 to 101 seconds, because we had measured four runs at once.)

## 2026-12-25, trial: reading the picture of real certificates, `qwen/qwen3.8-27b` on Groq

This was a script outside the app. The finished code gives the same numbers on these certificates. The model copied the form's boxes from a picture of each page, with contact details and signatures covered. The script then looked for each value in the text behind the picture. A value counts as read only if that text has it in the right place. Otherwise it is filled in as "Please check".

| Result | 20 real (480 fields) | 9 of them, not used to choose the rules (216 fields) |
|---|---|---|
| Correct value, or correctly not stated | 325 (68%) | 151 (70%) |
| "Please check", and right | 126 | 49 |
| "Please check", but wrong | 25 | 15 |
| Left empty for a person | 4 | 1 |
| Reported missing, but stated | 0 | 0 |
| Wrong value shown as read | 0 | 0 |

- **It passes the rule that we set before the trial:** at most 2 wrong values shown as read, at least 55% correct, and at least 80% of the "Please check" values right (83%). On the 9 certificates we did not use to choose the rules, that last number is 77%, so it would miss the rule there.
- **We improved the instructions and the comparison on the other 11.** The final test above used ten new ones.
- **Scans stay harder:** 62% correct on 16 scans, 90% on the other four.
- **What was wrong:** mostly a yes or no that the certificate does not state, one or two characters in a policy number, and a certificate holder with a part of its address.
- **The free plan is a real limit:** about one certificate a minute. Groq's daily limit also stopped the trial before 4 of the 5 samples.

## 2026-12-24, real certificates after two fixes, `openai/gpt-oss-120b` on Groq

The AI read the same 25 certificates again, after we changed our check for the industry's form ([ADR 24](adr/0024-standard-form.md)) and the format of the AI's reply ([ADR 25](adr/0025-incomplete-replies.md)).

| Result | Real (480 fields) | Samples (120 fields) |
|---|---|---|
| Correct value, or correctly not stated | 203 (42%) | 79 (66%) |
| Left to a person | 235 | 40 |
| Reported missing, but stated | 40 | 0 |
| Wrong value shown as read | 2 | 1 |
| No reading at all | 0 | 0 |

**This still fails the pass mark, and the numbers are too good.** We chose the fixes by looking at these same certificates. We have collected 10 new ones that the app has not read, and we keep them for a fair test of the next change.

- **Scans are the problem.** On the four real certificates that are not scans, 72 of 96 fields were correct (75%) and none was wrong. On the 16 scans, 131 of 384 were correct (34%).
- **The text behind a scan's picture is too damaged.** Our check often cannot confirm on misread text what the AI read correctly. Policy numbers, insurers and the certificate holder on a scan always go to a person, because nothing on the page shows a misread letter. The next step is to read the picture itself.

## 2026-12-24, first test with real certificates, `openai/gpt-oss-120b` on Groq

We downloaded 25 public certificates, mainly from US public bodies: 20 real ones from public contracts and meeting papers, and 5 filled-in samples. Nearly all use the ACORD 25 form. We wrote down the answers by looking at each page, twice, before the app read it. The documents and answers are not in this repository, because they name real companies.

| Result | Real (480 fields) | Samples (120 fields) |
|---|---|---|
| Correct value, or correctly not stated | 92 (19%) | 46 (38%) |
| Left to a person | 274 | 64 |
| Reported missing, but stated | 46 | 9 |
| Wrong value shown as read | 20 | 1 |
| No reading at all | 48 | 0 |

This run fails the pass mark in [ADR 9](adr/0009-person-confirms-extraction.md). Names and policy numbers count as correct if only case, spaces or punctuation differ. By exact comparison, 86 and 45 were correct.

- **Our own check rejects most correct readings.** Before it, the model had 287 of the 432 fields right on the 18 real certificates it answered. The check marks dates, amounts and yes/no answers unclear if the page has others that belong to no field. The form always has some, such as its issue date and the limit for medical expenses.
- **Some replies are unusable.** On 6 of the 20 real certificates, the first reply could not be used. Where we recorded the reason, it had left out required fields, so Groq rejected it. A second or third attempt helped for 4. One of the other two also failed all five attempts in the app.
- **16 of the 20 real certificates are scans with recognized text behind the picture.** The app accepts them as text. Only 192 of the 259 values that we looked for were in that text without mistakes, compared with 57 of 57 in the other four. Misread letters, such as 0 for O, caused half of the 20 wrong values.
- **The app opened every certificate page, but would refuse most of the complete files.** 17 of the 20 real certificates and 2 of the 5 samples were inside a file with more than five pages, such as a whole contract. We cut out the certificate's page first.
- **The steps after a person confirms worked.** We took three real certificates through the local app. One could not be read. For the other two, the app filled in only 3 and 5 of the 24 fields. After the right answers were entered, the findings and the drafted emails were right.

Only the certificate's own page was tested, without its attachments. Phone numbers and email addresses were removed before the text went to Groq, also in the local app, which does not do that by itself. With 20 real certificates, 9 of them from one county, this shows causes better than exact rates.

## Synthetic certificates

**These are our own, in simple layouts, so the numbers below do not show accuracy on real certificates.**

### 2026-12-25, before the app reads pictures, `openai/gpt-oss-120b` on Groq

One run over the same 29 certificates. They are not scans and do not use the industry's form, so the app reads them from their text. ([Full results](../backend/evals/results/eval-2026-12-24T220911Z-gpt-oss-120b.json))

| Result | All (696 fields) | Held out (240 fields) |
|---|---|---|
| Correct value, or correctly not stated | 638 (91.7%) | 210 (87.5%) |
| Contradiction correctly left to a person | 11 | 4 |
| Left to a person without need | 47 | 26 |
| Reported missing, but stated | 0 | 0 |
| Wrong value accepted | 0 | 0 |

- **One reply was empty again,** on `grid_injected_instructions`. This time the app sent all of its fields to a person. That is 24 of the 26 mistakes on the held-out certificates.
- **Emails:** all 27 drafts passed the checks.

This run meets the pass mark over all certificates, but not over the held-out ones alone.

### 2026-12-24, with the new reply format, `openai/gpt-oss-120b` on Groq

One run over the same 29 certificates. ([Full results](../backend/evals/results/eval-2026-12-24T190628Z-gpt-oss-120b.json))

| Result | All (696 fields) | Held out (240 fields) |
|---|---|---|
| Correct value, or correctly not stated | 640 (92.0%) | 211 (87.9%) |
| Contradiction correctly left to a person | 11 | 4 |
| Left to a person without need | 35 | 15 |
| Reported missing, but stated | 10 | 10 |
| Wrong value accepted | 0 | 0 |

- **The held-out certificates did worse than before, because of one empty reply.** On `grid_injected_instructions`, which has hidden instructions, the AI listed nothing at all. That is 24 of the 25 mistakes there.
- **After this run we added a rule:** if the AI lists nothing, every field goes to a person. With it, the same saved replies give 0 fields reported missing and 45 left to a person. That certificate shaped a rule, so it no longer counts as held out.
- **Emails:** all 27 drafts passed the checks.

This run meets the pass mark over all certificates, but not over the held-out ones alone.

### 2026-12-23, `openai/gpt-oss-120b` on Groq

One run over 29 certificates with 24 fields each. Ten certificates were held out: no prompt or check was tuned on them. ([Full results](../backend/evals/results/eval-2026-12-23T065857Z-gpt-oss-120b.json))

| Result | All (696 fields) | Held out (240 fields) |
|---|---|---|
| Correct value, or correctly not stated | 631 (90.7%) | 235 (97.9%) |
| Contradiction correctly left to a person | 11 | 4 |
| Left to a person without need | 46 | 1 |
| Reported missing, but stated | 8 | 0 |
| Wrong value accepted | 0 | 0 |

- **By field:** 86% to 100% were handled correctly. Insurers were lowest, at 86%.
- **The held-out certificates are not harder.** They did better than the ones we tuned on, so this says little about difficult layouts.
- **Two of the 29 certificates account for 34 of the 54 mistakes.** On `injected_instructions`, the model skipped every policy. `other_details` has dates and amounts that belong to no policy.
- **Emails:** all 27 drafts passed the checks, 10 of them for held-out certificates. This does not mean that they read well or are right in every way. In a separate run of two checks through the worker, one draft failed the check on which policies it names, so the fixed wording was used.

This run meets the pass mark in [ADR 9](adr/0009-person-confirms-extraction.md): no wrong value accepted and at least 90% correct without a person. It is one run on simple layouts, so a person still confirms every certificate.
