# Decision log

Decisions are numbered and dated. To change one, add a new decision that replaces it; do not
edit the old one. "Owner" is the person building this module for the firm. These are scope and
working decisions, not CA approval of any accounting or audit rule.

## DEC-01: The link is the requirement source (30 Nov 2026)

The firm was given the CORAA product page in place of a requirements document, and its module
features are what must be built. Missing details are settled under the labels in
SPECIFICATION.md section 3; nothing is built as a rule on an assumption. Decided by: owner.

## DEC-02: Web application, same stack as other Oak Audit modules (30 Nov 2026)

The owner stated all modules use the same stack. The stack was read from the Working Paper
Binder only: Python 3.11, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, PostgreSQL 16, React 19,
TypeScript, Vite, Tailwind 4, Node 22.

## DEC-03: Standalone project (30 Nov 2026)

Code lives in this folder with its own Git repository, virtual environment, environment file,
database and database roles, following the Binder's pattern. It connects to other modules only
through APIs. Other modules are not changed without the owner's approval.

## DEC-04: Schedule III Division II (30 Nov 2026)

The link names Division II. Division I is not in scope.

## DEC-05: Data comes in through Excel upload here (30 Nov 2026)

The owner's modules are not linked to Workbench. The module provides an Excel template and
upload; the link does not specify an import method. Direct Tally import is not in this version.
A Workbench connection may be added later, so receiving data is kept separate from validation
and calculation.

## DEC-06: The AI-drafted conclusion is in Pass 1, Stage 7 (30 Nov 2026)

The link includes an AI-drafted conclusion that the auditor signs, so it is a requirement. This
replaces earlier proposals to leave it out or defer it to Pass 2. How it works is open (Q-04,
P-11). Its handling by the Binder is open (Q-11).

## DEC-07: Two passes, ten stages (30 Nov 2026)

Pass 1 is stages 1-8 (a module that works on its own); Pass 2 is stages 9-10 (Binder and
Financial Spine connections). The plan is in SPECIFICATION.md section 6.

## DEC-08: Working method (30 Nov 2026)

Each stage: explain, build, test, commit when tests pass, explain the changes, then wait for
the owner's go-ahead. Work is committed on the `main` branch. Nothing is pushed unless the owner
asks. The owner may ask for any file or line to be explained. Decided by: owner.

## DEC-09: Ports and database names are not chosen yet (30 Nov 2026)

They are chosen in Stage 2 after checking for clashes. The Binder uses ports 8001 and 3001, and
its notes give 8000 and 3000 for the Financial Spine.

## DEC-10: Ports and database names (30 Nov 2026, replaces DEC-09)

- Backend on port 8020, frontend on port 3020. Neither was in use when checked, and neither
  matches the Binder (8001, 3001), its test servers (8010, 8012) or the Spine (8000, 3000).
  The ports of other Oak Audit modules were not checked.
- Databases `oak_receivables` and `oak_receivables_test`; roles `oak_receivables_owner`
  (migrations) and `oak_receivables_app` (running app). The settings refuse any other database
  name. Nothing is created until Stage 3, where whether the names are free is checked first.

## DEC-11: Database address is optional until Stage 3 and never shown (30 Nov 2026)

The app starts without a database address. Settings errors and printed settings do not show the
address, because it contains a password. This differs from the Binder's settings, which require
the address.

## DEC-12: Storage design for Stage 3 (30 Nov 2026)

The owner replied "start stage 3" after being shown the proposed tables (engagement, period,
party, upload, bill, book balance), their basic fields, and the database and role names. This
approves them as a storage design choice only. It is not CA approval of any audit or accounting
rule, and it does not settle the upload template (P-08) or which balance the checks use (P-06).

- Customer classification waits for Q-06.
- Due date, transaction date, disputed, credit quality, secured, current or non-current and
  unbilled fields wait for CA confirmation of the Schedule III rules.
- Amounts are exact decimals. More than two decimal places is refused, not rounded.
- Money columns accept debit, credit and zero amounts.

## DEC-13: A bill keeps its customer code even when no customer matches (30 Nov 2026)

The proposal said a bill cannot point to a missing customer. Requiring every bill to match a
saved customer would stop an unmatched bill being saved, although L-08 requires it to be
flagged. So each bill keeps the code as uploaded; the link to a saved customer may be empty.
When set, it must be a customer of the same engagement with the same code. For the same reason
bill date may be empty (L-07) and bill numbers need not be unique, so problems can be reported
instead of rejected. Ledger and bill number may also be empty at storage level; upload
validation rules are decided in Stage 4.

## DEC-14: The running app cannot delete rows (30 Nov 2026)

The app role may read, add and change rows. It may not delete them or change table structure.
A later stage that needs deletion must add that right in its own migration. What happens when a
file is uploaded again is decided in Stage 4.

## DEC-15: Stage 4A scope and upload rules (30 Nov 2026)

The owner replied "ok.build 4A" after being shown these. Design choices, not CA approval.

- P-08 is split: the owner approves the basic columns and file handling; the audit and
  accounting columns (now P-17) wait for a CA. This first template may change.
- Stage 4 is built in parts (4A to 4E), each tested and committed separately.
- Bill columns: period, customer code, ledger, bill number, bill date, amount. Customer
  columns: code, name.
- The whole file is refused, with row errors, for: an unreadable amount or date; more than 2
  decimals; a missing required column, customer code or amount; a formula in a data cell.
- Saved for later reporting: blank bill date, blank ledger or bill number, duplicate bill
  number, a customer code that is not in the customer list.
- A second upload for an engagement that has data is refused. Replacement is not designed.
- Only .xlsx; file and unpacked sizes are limited; formulas are not run.
- Until sign-in exists (Stage 7), use only made-up or fully anonymised data.

## DEC-16: Choices made while building 4A, for the owner to review (30 Nov 2026)

These were NOT in the list the owner approved. They are built so the file can be read
without guessing. They stand until the owner changes them.

Template and file:
- A column that is not in the template, or a repeated heading, or data under no heading,
  refuses the file, so nothing is silently ignored. Columns may be in any order.
- Both sheets must exist. A file with no bill rows is refused. Blank rows are skipped.
- Period (current or prior) and customer name are required. A customer code may appear only
  once in the customer list (the database already requires this).
- "prior" bills are refused when the engagement has no prior year.
- Customer codes are matched exactly after removing outer spaces; capitals matter.
- Dates: Excel date cells, or text as YYYY-MM-DD. No time of day, nothing before 1900.
- Amounts as text: digits, optional minus, up to 2 decimals; no commas or symbols.
  Number cells are read to Excel's 15 significant digits; at 10,000,000,000,000 or more
  they must be typed as text.
- Limits: 5 MB file, 50 MB unpacked, 500 internal parts, 20,000 bills, 20,000 customers,
  50,000 rows and 50 columns per sheet, 200 characters per text value, 200 errors listed.
- Excel error cells and password-protected files are refused.

Engagement and API:
- The prior year is optional; if given, it must end before the current year.
- The engagement reference is unique. A book balance can be changed; no history of earlier
  values is kept yet.
- Bill lists are ordered by customer code, bill date (undated last), then bill number.
- While there is no sign-in, the app answers only to the names 127.0.0.1 and localhost and
  refuses changes sent by other websites. This must be revisited before any deployment.
- The uploaded file itself is not kept; only its name and upload time are recorded.

## DEC-17: Stage 4B customer summary (30 Nov 2026)

The owner replied "build it" after being shown this plan. Design choices, not CA approval.

- Group by customer code, including codes not in the customer list (marked as such).
- Include all uploaded bills, including undated bills and credits.
- Show positive amounts, credits, net total and bill count, for both years. A customer with
  bills in one year shows zero for the other. Without a prior year, none is shown.
- Customers with no bills in either year are not listed.
- Order: largest current-year net total, then customer code.
- Share (**provisional until a CA confirms it**, P-18): the customer's positive net total as a
  percentage of all positive customer net totals, with 2 decimals. A zero or negative net
  total has no share; with no positive totals there are no shares.
- The bills behind a total can be listed by customer code and year.
- No new tables; figures are calculated from the saved bills when asked for.

## DEC-18: Choices made while building 4B, for the owner to review (30 Nov 2026)

These were not spelled out in the approved plan.

- Shares round halves upward.
- A page holds 100 customers unless asked otherwise, at most 500. Year totals and shares
  always cover every customer.
- The answer includes the positive net total that shares are measured against, and says that
  the share rule is provisional.
- Customer codes with equal totals are ordered by character code, so capitals come before
  small letters.

## DEC-19: Stage 4C to 4E as a provisional test version (30 Nov 2026)

The owner has no CA reviewer. Offered "build the test version" or "wait", after the corrected
rules and two AI reviews, the owner replied "do what is best". The builder chose to build the
test version. This replaces, for Stage 4 only, the rule that unapproved audit rules are not
built (DEC-01, SPECIFICATION section 3).

- It is NOT CA approval. AI reviews (including this builder's) are not CA approval either.
- Results that use these rules are marked "Provisional: not confirmed by a CA".
- Use only made-up or anonymised data. Not for a real audit.
- A CA's answers may require changes and retesting. Standard-based rules stay "open".

Operational ageing (4C): age in days = reporting date minus bill date; day limits 30, 60, 90,
180, 365 can be changed (1 to 10 increasing values up to 729); then up to 2 calendar years,
2-3 years and over 3 years, exactly 2 or 3 years staying in the younger band; separate columns
for undated, dated after year-end and unbilled; credits included as negative amounts. Day
limits count days, so after a leap day a bill exactly one calendar year old is 366 days old
and falls in the next band. Where a month is shorter, adding months gives its last day.

## DEC-20: Stage 4D Schedule III ageing, provisional (30 Nov 2026)

Built under DEC-19. Not CA-approved.

- Template version 2 adds bill columns (due date, no due date agreed, transaction date,
  current or non-current, unbilled, disputed, credit quality, secured) and customer columns
  (classification as free text, director related). Every column must be present; audit cells
  may be blank, meaning "not given". Old template files are refused.
- Start date: the due date; the transaction date only when "No due date agreed" is Yes. The
  bill date is never used. Yes together with a due date, a missing date, or a transaction date
  after the year-end gives Undated.
- Due on or after the year-end: Not due. Less than 6 months; exactly 6 months to exactly 12
  months is "6 months to 1 year"; exactly 24 and 36 months stay in the younger column.
  (The limits at exactly 1 and 2 years are replaced by DEC-32.)
- Columns include Undated and "Unbilled status not given". Rows are the six statutory rows and
  one for dispute status or credit quality not given. Separate tables for current,
  non-current and not given.
- Credit balances are outside the tables; their total and the net of all bills are shown.
  Zero amounts stay in the tables.
- Sub-classification and director-related totals cover the amounts in the tables.
- Missing or conflicting information gives "Not ready for disclosure". With none, the result
  is still provisional. Loss allowance and related disclosures are not calculated.
- A billed item with a due date but no bill date is aged from the due date here, while the
  operational view shows it as Undated and it is flagged. The link says undated bills are
  never put in a bucket (L-07); a CA must confirm this treatment.
- A bill marked unbilled that also has a bill date goes to Unbilled and is reported as
  conflicting.

## DEC-21: Stage 4E exceptions and checks, provisional (30 Nov 2026)

Built under DEC-19. Not CA-approved.

- Flags E01-E08 as in P-07. They are calculated when asked for and never change an amount.
  Saved responses to exceptions come with Stage 5. One bill can have several flags.
- E01, E06 and E08 apply unless a bill is explicitly marked unbilled.
- E06 uses the bill date, not the Schedule III starting date.
- Duplicate means the same year, customer code and non-blank bill number; each copy is flagged.
- C1, C2, C4, C5 and C6 allow no difference. The allowed difference applies only to C3, the
  book balance. A year without bills, or C3 without a book balance, is "not checked".
- C3 compares positive bills with the book balance, assumed gross. Net figures and both
  differences are always shown.
- Agreement between views does not show that the data or rules are correct. C6 compares
  figures from the same calculation and is a weak check.
- Not built: comparison with a separate sub-classification note, loss allowance and related
  disclosures, and any AR Ageing comparison.


## DEC-22: Stage 5A screens (30 Nov 2026)

The owner replied "build 5a" after the plan and the description of 5A. This approves these
screens, not any audit rule.

- Two screens: the engagement list with a create form, and the engagement home with book
  balances, template download, upload, and the result or the row errors. Connection status is
  on both.
- Page addresses and form handling follow the Working Paper Binder. No new libraries.
- Money is formatted as text with Indian digit grouping and is never converted to a number.
  Amounts are sent exactly as typed.
- The upload summary is shown only right after the upload; the saved data stays.
- Both screens carry a warning to use only made-up or anonymised data.
- Added while building: connection status is its own component.

## DEC-23: Connection status removed from the screens (30 Nov 2026)

The owner asked to remove the connection status and its "Check again" button. This replaces
the part of DEC-22 that put connection status on both screens. The link does not ask for it.
Screens still show an error when loading or saving fails. The backend health check stays at
`/api/health`. The test-data warning stays.


## DEC-24: Stage 5B screens (30 Nov 2026)

The owner replied "build it" after the description of 5B. This approves the screens, not any
audit rule.

- A bills screen (year, exact customer code filter, 100 per page) and a customer summary
  (both years side by side, bill counts that open the bills behind them, 100 per page). The
  engagement screen links to both.
- Unknown customers are marked. The share is marked provisional.
- All figures come from the backend; the screens add up nothing.
- Added while building: an optional "Show audit columns" view, where blank is shown as "not
  given"; the year, filter and page are kept in the page address.
- Showing customer totals above the ageing totals belongs to 5C.

## DEC-25: Stage 5C screens (30 Nov 2026)

The owner said "build 5c and update that file too" after the Stage 5 plan. This approves the
screens, not any audit rule; both screens are marked provisional.

- Operational ageing: customer totals first, then ageing totals for all customers, then each
  customer by age; year buttons; 100 customers per page; links to each customer's bills.
- Day ranges can be changed or put back to standard on that screen. The allowed book
  difference is sent back unchanged, because saving settings replaces both.
- Schedule III: disclosure status and missing information, the three tables, how the tables
  and credit balances relate to all bills, sub-classification and director-related totals.
- A dash means no bills; bills that add up to nothing show zero. The screens add up nothing.
- The allowed book difference gets its screen with the checks in 5D.

## DEC-26: Stage 5D screens and exception responses (30 Nov 2026)

The owner said "build 5d" after the Stage 5 plan. This approves the screens and the response
rules, which are design choices, not audit rules.

- A response is a note (1 to 2000 characters) with "Follow-up needed" or "Reviewed". Both are
  required; neither is preselected. Before a response, a flag shows "No response".
- A changed response is added as a new row. The app role can only add and read responses, so
  earlier ones cannot be changed or deleted by the app. A database administrator still could.
- A response is accepted only for a flag the bill has, in the same engagement.
- A response does not remove the flag or change amounts, checks or Schedule III status.
- The time is saved. No name is recorded because there is no sign-in yet.
- Exceptions screen: filters by year and type, 100 per page. Checks screen: every check and
  book comparison for each year, and the allowed book difference (saving it keeps the day
  ranges).
- New table in migration 0004.

## DEC-27: Stage 6 built as a provisional test version (30 Nov 2026)

The owner said "build it" after being told that the fields, statuses and closing rules were
still proposals (P-09) and that without a CA only a provisional test version was possible.
The requirements below come from SA 505 (the copy listed in REQUIREMENTS section B, re-read
for this stage; the web link returned "not found" on 30 Nov 2026, so the text extracted
earlier the same day was used; whether the copy is current is still open, Q-13). The standard
does not name app statuses or screens: those are builder choices for the owner and a CA to
review.

Choices:

- Customers are the current year's customer codes on the saved bills, listed or not.
- The figure to confirm is the customer's net total (positive and credit bills), saved when
  the customer is chosen. A reply differs if it is not exactly equal; no tolerance.
- Positive requests only. Negative requests are not offered (R-19 is therefore not built).
  Blank-form requests are not recorded separately.
- Nothing is sent and no address or contact is stored. Recording a request or follow-up as
  sent needs a tick that the auditor controls it (paragraph 7).
- The auditor says, when recording a request or a refusal, whether a positive reply is
  necessary (paragraph 13).
- A reply not received in writing straight from the customer must be checked for reliability
  first. Spoken answers are not recorded as replies (A15).
- "No reply" also covers incomplete and undelivered (definition in paragraph 6).
- One note holds management's reasons, the evidence about them and the risk effect
  (paragraph 8). The app does not check what the note covers.
- Entries are add-only (the app role can only add and read). A wrong reply amount is
  corrected by recording the reply again. Other wrong entries cannot be undone. A customer
  chosen by mistake can be removed only before a request is recorded.
- Dates cannot be in the future; follow-ups, replies and "no reply" cannot be dated before the
  latest request. Other date orders are not checked.
- "Still needing work" means any status except Agrees, Difference not a misstatement, Other
  checks done and Removed, or any status that still has a warning.
- The overall evaluation of all results (paragraph 16) is left to the working paper (stage 7).
  This stage shows statuses and how much of the positive balances is chosen.
- New tables in migration 0005.

## DEC-28: Stage 7 built as a provisional test version (1 Dec 2026)

**Owner's choices** (in chat, 30 Nov and 1 Dec 2026):

- AI draft with Claude, switched on later by the owner's own API key.
- PDF export.
- No username or password. The owner first accepted the recommended sign-in, then said the
  module is part of Workbench, that Workbench is not theirs to build or change, and that they
  build only modules from the given documents and links. After the builder proposed typed
  names without a password, the owner said "build it".
- "Build it and update database if needed and then run and then send local host".

The requirements recorded from the link need the auditor to sign; none of them asks for a
username or password. How users will be identified once the module is attached elsewhere is
for whoever connects it. No Workbench code or connection is built.

**Builder choices** for the owner and a CA to review:

- Signatures are typed names, always shown as "Name typed, identity not checked". They do not
  prove who signed. The reviewer's name must differ from the preparer's (ignoring case and
  spacing); the app cannot check that two people typed them.
- Nine sections in the order of proposal P-10. The objective and standards wording is a plain
  draft and claims no compliance.
- Procedure cards: test name, objective, work done, finding, result (no exception,
  exception, not completed), who did it. Changes add versions; a card can be marked removed.
- Evidence: PDF, PNG, JPG, XLSX, DOCX, CSV or TXT up to 5 MB, 20 per card, kept in the
  database with a SHA-256 fingerprint. Only the start of a file is checked. No virus scan. A
  file cannot be removed.
- Signing needs uploaded bills and a saved conclusion, a tick for responsibility, and a tick
  for any unfinished items (these warn and do not block). It also needs the fingerprint of
  the version that was read. The whole paper is saved as signed.
- A reviewer approves or returns. Approval is refused if anything in the paper changed after
  signing; a return is still possible. Later changes do not alter the signed copy and are
  shown as "changed".
- The PDF is made from the saved copy when signed, otherwise from current data marked
  "DRAFT - NOT SIGNED". It lists evidence files but does not contain them. It uses Arial;
  unprintable characters become "?" with a warning, and scripts needing letter shaping (for
  example Devanagari) are not supported.
- AI draft: model claude-opus-5-5 through the official library, with the service's default
  fallback to another Claude model if a request is declined. It runs only when
  OAK_ANTHROPIC_API_KEY is set and the user ticks to send. Only dates, totals, counts, the
  module's fixed labels and the largest five share percentages are sent: no names, codes,
  references, bill numbers, notes, scope or files. The screen can show the exact data. The
  draft is labelled as AI text until the auditor saves an edit; the auditor may also sign it
  unchanged, and the paper then says so. **Tested only with a stand-in; no real call has been
  made.** Who may approve sending client figures to an outside service (part of Q-04) is
  still open for real client data.
- Earlier records (exception responses, confirmation entries) still record no name.
- New tables in migration 0006, add-only for the app role.

## DEC-29: Stage 8 testing, safety fixes and four-lens review (1 Dec 2026)

The owner said "build stage 8". Results are in [RELEASE-REVIEW.md](RELEASE-REVIEW.md). The
module is **not** declared ready for real use, and the six-lens review (L-16) is not complete:
two lenses are unnamed.

Builder choices: dates accepted only from 1900 to 2100; request limit 6 MB; ceilings on
histories and evidence; changes accepted only from the screen's own address; built-in API
pages turned off; the app must use the limited account; migration 0007 removes the app
account's right to change engagements, years, customers, uploads and bills (it keeps the
right on the engagement's creation time, which row locking needs); unfinished items also
printed on page 1 of the PDF. Review points that need professional judgment were listed, not
changed.

## DEC-30: Pass 1 checked against the link again; connections dropped (1 Dec 2026)

**Owner:** change only this module's folder and work from the link. "We shouldn't create any
connection between them." So the stages 9 and 10 in the earlier plan (Working Paper Binder
and Financial Spine) are not to be built. Then: "1st complete pass1".

The link's page text was read again and compared with the code. Gaps found in work already
reported as built, and fixed:

| Requirement | Gap | Fix |
|---|---|---|
| L-05 | The ageing screens and PDF showed one year at a time | Both years side by side |
| L-06 | The paper had only the ten largest customers, after the ageing | Every customer, both years, above the ageing totals (the largest ten are still listed for concentration) |
| L-07 | Exceptions did not show the ledger | Ledger and customer on the screen and in the PDF |
| L-11 | Standards were cited mainly in section 2 | Also cited in sections 5 and 6 |
| L-12 | Tests the module runs had no procedure card | One automatic card for each, stating what ran and its result, with no conclusion |

Builder choices: how "side by side" is laid out (for Schedule III, a comparison of each
table's age totals; the detailed rows stay one year at a time), and the six automatic cards.
Paper layout number 2; copies signed earlier still print. A signed paper shows as changed
after this update, because the paper now holds more.

**Found and not changed:**

- The link calls both ageing views "bill-date ageing". The Schedule III view here ages from
  the due date, following the ICAI guidance note (question Q-01). The link sender or a CA
  must confirm.
- The link's "How it works" heading says "Every trace logged". Earlier book balances and
  settings are overwritten without a history.
- The AR Ageing sharing (L-17) and two review lenses (L-16) remain open.

## DEC-31: Pass A changes after the accounting-rule review (1 Dec 2026)

**Owner's instruction (in chat):** build Pass A, stages A1 to A6 of
[CHANGE-PLAN.md](CHANGE-PLAN.md), in one cycle, with tests after each stage. This replaces,
for these six stages, the specification's wait between stages (section 7). The specification
stays the main authority. The review answers name no reviewer or date: **every rule stays
provisional.** Excluded by the owner: a conclusion box on procedure cards, loss-allowance and
related-party fields, sign-in and role enforcement, Division I, and any unapproved accounting
or audit decision. The saved own allowed difference of 1.00 is not overwritten.

**A1.** Standard allowed difference 0.00. Saving day ranges no longer saves the standard
difference as the engagement's own. A reason for a difference is recorded with the two amounts
it explains; check C3 keeps its result and is also shown as explained.

**Schedule III age boundaries, unchanged, as this module interprets them** (not CA-confirmed):
exactly 6 months is "6 months to 1 year"; exactly 1 year stays in "6 months to 1 year";
exactly 2 years stays in "1-2 years"; exactly 3 years stays in "2-3 years" (owner's
instruction). An earlier review answer put exactly 1, 2 and 3 years in the older column; the
later instruction did not adopt that, and the conflict is open. A CA should confirm against
the column headings, including "More than 3 years".
**Replaced for exactly 1 and 2 years by DEC-32.**

**Limitation: no sign-in and no role enforcement.** The review asks for separate preparer,
reviewer and signing-authority permissions. They are **not enforced**: names are typed and
unchecked, and anyone using this computer can do every action. This needs a future security
decision.

**A2.** E08 (no due date) is information: it stays listed and can be answered, but an
unanswered one is not an unfinished item. E09 (book-to-bill mismatch, each year where C3
fails) and E10 (current-year confirmation whose different amount is not investigated) are
shown apart from bill flags. They take no response of their own: a reason (A1) explains E09,
and the investigation clears E10. No other flag from the review was added, because none has an
agreed trigger.

**A3.** Every new procedure card version needs the date of the test (not in the future) and
the evidence examined. Choosing a customer needs why it was chosen and the selection method,
both in the auditor's own words. A choice made earlier shows "not recorded" and can be
recorded once. Missing ones are pending matters. **No conclusion box was added** to the card:
the owner allowed it only if the original specification required it, and it does not.

**A4.** The type is chosen when a request is recorded as sent. A negative request records
whether it is the only substantive procedure for the risk; if it is, all four conditions of
SA 505 paragraph 15 must be confirmed (the database also enforces this). The app cannot check
whether other procedures really exist or whether the conditions are true. No answer to a
negative request shows as "No disagreement received (not a confirmation)" (A23). It counts as
finished work, but not as agreement or a confirmed balance. "Returned undelivered" is its own
step and counts as a non-response needing other procedures (6(d), 12); applying this to a
negative request too is a reading of 6(d). Paragraph 13 is not asked for negative requests.
Requests saved earlier read as positive, the only type that existed.

**A5.** The accounting framework (up to 200 characters) and the report date are typed, with a
name, and saved as versions. Neither is preset or worked out; the report date is not assumed
to be a signing date. Section 1 also shows the preparer, the reviewer and the pending
matters. Preparer and reviewer are printed from the signature records beside the saved copy,
because the reviewer signs after the copy is saved. A missing framework or report date is a
pending matter.

**A6.** Signing is blocked only by: no bills; no conclusion; a book difference beyond the
allowed one with no applying reason; and, for a chosen confirmation, unresolved doubt about a
reply (SA 505 paragraph 10), no reply or undelivered with no other procedure (6(d), 12), an
uninvestigated different amount (14), or a refusal with no alternative procedure (8(c)). A
reviewer cannot approve while a block applies. Everything else the paper lists is a pending
matter: signing needs the tick **and** the preparer's written evaluation, and approval needs a
review note.

**Not made blocks**, because they were marked as unapproved choices in the plan: an
unreliable reply with no further procedure; other procedures recorded as not enough; a
request chosen but not sent, or still waiting; and a failure of the module's own checks C1,
C2, C4, C5 or C6. Also not blocks, because no rule says how they are resolved: unanswered
flags, a recorded misstatement, paragraphs 9 and 13, unfinished procedure cards and missing
information. **Consequences to decide:** recording a follow-up after "no reply" returns the
request to "waiting", and recording other procedures as "not enough" also ends the paragraph
12 block, although the evidence is still missing; both then rest on the written evaluation.
**Both are closed by DEC-33.**

## DEC-32: Schedule III age boundaries (1 Dec 2026)

**Owner's instruction (in chat), applied to the Schedule III ageing only.** It names no CA
reviewer or date, so the ageing stays **provisional**.

| Age at the reporting date | Column |
|---|---|
| Less than 6 months | Less than 6 months |
| Exactly 6 months, up to the day before 1 year | 6 months to 1 year |
| Exactly 1 year, up to the day before 2 years | 1-2 years |
| Exactly 2 years, up to the day before 3 years | 2-3 years |
| Exactly 3 years | 2-3 years |
| More than 3 years | More than 3 years |

**What changed:** exactly 1 year moves from "6 months to 1 year" to "1-2 years", and exactly
2 years moves from "1-2 years" to "2-3 years". The other limits are unchanged. This replaces
those two limits in DEC-20, DEC-31 and proposal P-03, and settles the conflict DEC-31 recorded:
exactly 1 and 2 years follow the earlier review answer, and exactly 3 years stays in "2-3
years".

**Calendar anniversaries, never a count of days.** An age is reached on the same day of the
month, that many months after the starting date. Where that month is shorter, its last day is
the anniversary: from 29 Feb 2024, one year is reached on 28 Feb 2025; from 31 Aug 2025, six
months on 28 Feb 2026. So 365 days is not always one year. This month-end reading is the
module's interpretation.

**Not changed:** the starting date (due date, or transaction date when no due date was agreed,
question Q-01); "Not due" for a bill due on or after the reporting date; Undated and Unbilled;
the operational ageing (its own limits, P-01); and flag E06 (bill date more than 3 years
before the year-end). The backend alone places bills; the screens and the PDF show its result.

No saved data changes: columns are worked out each time a report is made. A copy of the paper
signed before this change keeps the figures it was signed with.

## DEC-33: Stronger sign-off blocks; age rules in the paper (1 Dec 2026)

**Source:** answers the owner passed on from a CA (no reviewer name or date recorded, at the
owner's wish), then the owner's instruction "build". **Still provisional.** Checked against the
saved copy of ICAI SA 505: paragraphs 12 (other procedures for each non-response), 13 (they
cannot replace a necessary reply) and A7 (a follow-up is another request).

**Signing and approval are now also blocked when:**

1. **A non-response is still open.** It opens when a positive request is followed up, gets no
   reply, or comes back undelivered, or a negative one comes back undelivered. Only a usable
   reply or other procedures recorded as enough end it. If that reply is later found
   unreliable, it opens again. A negative request sent afterwards does not end an open
   positive one.
2. **Other procedures are recorded as not enough** (paragraphs 12 and 16).
3. **A reply marked as necessary has not been obtained** (paragraph 13), whatever other
   procedures are recorded. Sending a negative request no longer clears that mark.

**Consequences.** The app has no step for deciding the effect on the audit and the opinion
under SA 705 (the CA suggested an escalation workflow; it is not defined or built). So while
block 3 applies, the paper cannot be signed. The "necessary" answer is asked again only when a
request is sent or a refusal is recorded.

**Still not blocks:** a customer chosen but not asked; a request sent and still waiting with no
follow-up, no-reply or return recorded; an unreliable first reply where no non-response was
open (a necessary one still blocks).

**Age rules in the paper:** section 1 now states the starting date, the limits (DEC-32) and the
calendar-anniversary and leap-year reading, on screen and in the PDF (paper layout 4; copies
signed earlier still print).

**Due date, no change.** The CA first suggested using the company's normal credit period when
no due date was agreed, then withdrew it. The saved Guidance Note copy (page 37) says to use
the transaction date.

**Not built from the same answers:** loss-allowance, related-party and director detail
fields; a block for any book difference even with a recorded reason (it conflicts with the
earlier instruction); further report sections; a block for old or disputed balances with no
allowance. Several citations in the answers were not checked.

## DEC-34: A request still awaiting a reply blocks sign-off (1 Dec 2026)

**Owner's instruction (in chat):** build it if it is necessary. **The builder's judgment** that
it is: SA 505 paragraph 12 requires other procedures for each non-response, a positive request
with no reply has none yet, and without this block, recording nothing after sending allowed
signing while recording a follow-up did not. **Provisional; no CA has confirmed it.**

A positive request blocks signing and approval while it is waiting, from the moment it is
recorded as sent. From "waiting", other procedures are recorded after "no reply". This replaces "a request sent and still waiting" in
DEC-33's list of non-blocks. A negative request that is waiting does not block: it asks for a
reply only if the customer disagrees. A customer chosen but not yet asked still does not block.

**Gap closed later by DEC-35:** where only "sent" was recorded, then a reply that did not come
straight to the auditor was found unreliable, nothing blocks (unless the reply was marked
necessary). After a follow-up, no reply or a return, the same steps stay blocked.

## DEC-35: An unreliable reply blocks sign-off (1 Dec 2026)

**Owner's instruction (in chat):** build it if it is necessary. **The builder's judgment**,
supported by the CA's listed blocker for unverified replies. SA 505 paragraph 11 does not say
to block: it requires evaluating the effect on the assessed risks and other procedures. The
reason for the block is that an unreliable reply is not reliable evidence. **Provisional.**

While a confirmation stands as "unreliable", signing and approval are blocked. A usable reply,
the same reply later found reliable (and any difference then investigated), or other
procedures recorded as enough ends it. A necessary reply still blocks without a usable one.
This replaces "an unreliable first reply" in the non-blocks of DEC-31 and DEC-33, and the gap
noted under DEC-34. Still not blocks: a customer chosen but not asked; a waiting negative
request; a recorded misstatement.

## DEC-36: History of balances and settings; one pending list in the PDF (1 Dec 2026)

**Owner's instruction (in chat):** "do it", for the work that needs no decision. Requirement:
the link's heading "Every trace logged" (found missing in DEC-30).

- Migration 0012 adds `book_balance_change` and `setting_change`. The app can add and read
  them only. No saved row is changed.
- Each change of a book balance or a setting is recorded with its time. Saving the same value
  again records nothing. A value saved before this update is copied into the history the first
  time it is changed, shown as "time not recorded". Values replaced before this update are
  gone.
- No name is recorded: the forms ask for none and there is no sign-in.
- At most 500 recorded changes for each year's balance and for each engagement's settings;
  after that, saving a new value is refused.
- The engagement screen shows the history when asked. It is not part of the working paper.
- The PDF printed pending matters twice at the start. The summary above section 1 is removed;
  section 1 lists them above the age rules and scope. The list in the conclusion section stays.

## DEC-37: The AI draft is written on this computer (1 Dec 2026)

**Owner's instruction (in chat):** a local AI model has to be used. The link asks for an
AI-drafted conclusion that the auditor signs and names no AI service. This replaces the AI
service choice in DEC-28; Claude stays available only if set (`OAK_AI_PROVIDER=claude`).

**Model:** `llama3.2:3b` through Ollama on `127.0.0.1:11434`, on the processor only (the
owner's choice). The address is fixed; no proxy or redirect is followed. Its licence (Meta's)
has not been reviewed for client work.

**What testing showed** (made-up figures): given the figures, one draft stated wrong amounts
and wrong labels. Given short statements and asked for a paragraph, all three attempts for an
"all clear" paper said work was unfinished.

**Design (the builder's choices, for the owner to accept):**

- The app writes every figure and pending matter from the saved data.
- The model gets only statements without numbers and rewrites each as one sentence, in order.
- A draft is refused if a line has a number or a forbidden claim, is not about its statement,
  turns "fine" into "a problem" or the reverse, turns "some" into "all", or if the number of
  lines differs. Up to five attempts; then nothing is saved.
- So the AI's part is small: it rewords. It does not judge, add reasons or conclude.

**Limits.** The checks compare words, not meaning. A wrong sentence can still pass. The few
test runs do not show how often. The auditor must check the draft. It stays marked as AI text
until the auditor saves their own. Not CA-approved.

**Faults found in the owner's first draft, and fixed:** a recorded misstatement was missing
(the app now states it itself, above the overview and in its list); "some warnings" was said
when none was answered; and 20 unanswered warnings and 14 pending ones appeared without
saying that the rest are for information only. All three came from what the app told the
model or wrote itself.

## DEC-38: A faster working paper with the same content (1 Dec 2026)

**Owner's instruction (in chat):** complete the module. Large papers were slow: building one
read the bills seven times, ran the total checks twice and repeated the same date sums. The
bills are now read once while a paper is built (the engagement is held still meanwhile, and
they are forgotten afterwards), the checks run once, and date sums are remembered. On a
made-up engagement of 20,000 bills the content fingerprint was identical before and after.

## DEC-39: The fifth and sixth review lenses (1 Dec 2026)

**Source:** the owner asked the people who sent the link about the two unnamed lenses; their
reply, passed on by the owner: research and implement the remaining two. **So the two below are
this project's researched choice. They are not CORAA's own two, which remain unpublished.**

**Research.** The Trade Receivables page, including its page code, names four. 18 other CORAA
working-paper pages do not use the word "lens". CORAA's SA 230 page and its engagement
quality review page stress those two subjects.

**Lens 5: SA 230, audit documentation.** Could an experienced auditor with no previous
connection understand the work, results, evidence, significant matters and judgments from the
paper? **Lens 6: engagement quality control review (SA 220).** Can an independent reviewer
evaluate the significant judgments and the conclusions?

Both differ from the four named lenses (ICAI wording, NFRA-style scrutiny, engagement
partner, reviewer pass).

**Sources, and their limit.** The requirements were read from ICAI Board of Studies study
chapters: <https://resource.cdn.icai.org/66599bos53774-cp3.pdf> (documentation) and
<https://resource.cdn.icai.org/74934bos60526-cp1.pdf> (quality control). They are study
material, **not the text of the standards**, which could not be retrieved. Whether a revised
SA 220 or the quality management standards now apply was not checked.

**Built from the findings** (migration 0013):

- Section 9 has three typed records: significant matters and judgments; discussions of
  significant matters (what, with whom, when); information that disagrees with the conclusion
  and how it was dealt with. Each is a pending matter until written ("None" is an answer).
  They are not given to any AI.
- Section 9 lists, for the reviewer, matters the app can see: failed checks, book differences
  resting on a reason, confirmations needing judgment, procedure cards with an exception, and
  warnings marked follow-up. It says it is not a complete list.
- Approval needs what the reviewer reviewed; it is saved with the review.
- The procedure card asks for evidence examined to name the bills or items tested.

No new sign-off block was added. Paper layout 5; copies signed earlier still print.

## DEC-40: Research on the three open points, and what was built (2 Dec 2026)

**Owner's instruction (in chat):** research AR Ageing sharing, the ageing date difference and
the two chosen review lenses, and build.

**Found on coraa.ai** (2,594 addresses in the site map; those with related words were read):

- `/products/ai-agents/working-papers/ar-ageing` redirects to the Trade Receivables page (a
  made-up address gives "not found"). No separate AR Ageing page or connection details were
  found. That it was merged is not stated. The Trade Receivables page still says the two share
  bill data.
- A blog post, "What a Modern Working Papers File Actually Needs"
  (<https://coraa.ai/blog/working-papers-repeatable-architecture-nine-balance-sheet-captions>,
  dated 27 June 2026), describes the six-lens review. **It still describes only four:** an
  ICAI-standard lens (does each procedure map to the standard it cites, and does the paper meet
  what that standard needs as evidence), an NFRA lens (is the conclusion supported, is the
  population complete, are exceptions visible), and reviewer and partner views. **Earlier
  searches missed this page.** The other two remain unpublished, so lenses 5 and 6 (DEC-39)
  cannot be confirmed as CORAA's.
- The same post describes the paper's shape: header, **conclusion stated early**, procedure
  cards that **each name their standard**, exceptions, register, AI-assisted conclusion. It
  names six sections and does not mention nine, unlike the product page.

**Ageing date.** The saved ICAI Guidance Note on Division II (revised January 2022) says
ageing runs from the due date, or from the transaction date where no due date is agreed. The
disclosure tables keep that rule. The link's "bill-date ageing in both views" is met by a
second, separate count of the same bills from the bill date, **marked as not for disclosure**.
It uses the same calendar limits; a bill with no date or dated after the year-end is not
guessed.

**AR Ageing.** Only this module's side is built: a read-only download of the shared bill data
(every bill, the paper's totals, and a SHA-256 fingerprint). No other module was changed or
read. Whether another paper agrees cannot be checked from here, so the sharing is not
complete.

**From the blog post's description:** each recorded test must name the standard it follows
(the auditor's words, "None" if none; not checked by the app); the module's own tests name one
only where one is followed (SA 505 for confirmations); a card naming none is a pending matter;
the conclusion is also printed and shown in section 1. The nine sections are unchanged.
Migration 0014; paper layout 6; copies signed earlier still print.

## DEC-41: A typed name and a time on every saved action (2 Dec 2026)

Every confirmation step, selection, exception response, book-balance change and setting
change now keeps the **typed name** of the person and the time. The name is typed once in a
box at the top of the screen and sent with each save. There is **no sign-in**, so the app
cannot check the name; the screens say so. Rows saved before this change show "name not
recorded". The change history card lists the name beside each entry. Migration 0015 (nullable
`recorded_by`; old rows stay valid).

## DEC-42: Materiality, risk assessment, SA 705 impact, hard reconciliation block (2 Dec 2026)

Materiality and performance materiality are typed rupee amounts, and the risk assessment is
typed text, all in the paper header and the PDF. They are pending matters until entered. The
app calculates none of them. A required **SA 705 audit report impact** text is needed when a
necessary confirmation has no reply and the alternative procedures are not enough. Sign-off is
**blocked, with no reason override**, whenever the bill total does not agree to the book
balance (the earlier rule that a written reason clears the difference is removed). A book
balance not yet entered stays a pending matter, not a block.

## DEC-43: Quality reviewer sign-off and file lock (2 Dec 2026)

After preparer and reviewer, a third and different typed name signs as quality reviewer, with
what was reviewed. Once the reviewer (or quality reviewer) has approved, the engagement is
**read-only**: balances, settings, confirmations, cards, scope, conclusion and materiality are
refused. Unlocking needs a name, a tick and a reason, is kept in the signature history, and
sends the paper back to the preparer. Signed copies stay.

## DEC-44: Loss allowance, related party and director interest (2 Dec 2026)

The auditor types the loss allowance per year (amount and source) and, per customer, whether
it is a related party (holding, subsidiary, associate, joint venture, key management
personnel, other) and whether a director is interested (Schedule III Division II). The app
**calculates no loss allowance and decides no related-party matter**. It shows the allowance
against the positive bills, totals the net of flagged customers, keeps every earlier entry,
and lists missing records as pending matters. None of this is sent to an AI. Layout 8.
Migration 0015 adds `loss_allowance` and `party_disclosure` (add-only).

The AI panel now says that live testing of the outside AI service is pending; only the local
AI has been tested. With no key or no local AI running, the draft is off and nothing else
changes.

## DEC-45: Planning and completion sections, and three phases on the engagement screen (4 Dec 2026)

The owner asked for engagement acceptance, the engagement letter and the other sections an
audit needs, laid out as planning, execution and completion. Seven sections are added, each a
form of questions that is saved as "in progress" or "done": engagement acceptance (SA 220,
SA 210, ICAI Code of Ethics), engagement letter (SA 210), understanding the entity (SA 315),
materiality (SA 320, SA 450), risks and planned response by assertion (SA 315, SA 330, SA 240),
receipts after the year-end (SA 500, SA 505, SA 560) and management representation (SA 580).

- "Done" needs every required answer; some answers are needed only after another answer (for
  example details of an integrity concern). Answers that cannot all be true are refused:
  performance materiality above materiality, a trivial threshold not below performance
  materiality, a letter signed before it was sent, receipts or a representation letter dated
  on or before the year-end.
- The app records and checks completeness only; it decides nothing. Benchmark x percentage is
  shown on screen for reference; the auditor types the materiality.
- Materiality, performance materiality and the overall risk assessment stay the working
  paper's own text records (DEC-42); the sections write them, and the paper shows them
  read-only with links.
- Every save is kept (add-only table `audit_section_record`, migration 0018). A section not
  marked done, or an acceptance decision to decline, is a pending matter. Nothing blocks
  sign-off.
- The working paper has 11 sections: "Planning" (3) and "Completion" (10) are added. A copy
  signed earlier prints in its own order. Layout 12.
- The engagement screen is grouped as 1 Planning (the five planning sections, book balances
  and the bills upload), 2 Execution and 3 Completion and conclusion.
- The book balance stays typed from the trial balance, separate from the bill register, so the
  book-to-bill check (C3) compares two sources. A trial balance upload is a possible later
  step.
- Wording follows the Standards on Auditing named; it is not confirmed by a CA.
