# Requirements register

Version 0.1 (Stage 1), 30 November 2026.

**Status values:** open → approved → built → tested → accepted.

- **open**: something is unanswered or unapproved. The part that depends on it is not built.
- **approved**: nothing blocks it; it may be built in its stage.

A link requirement marked *approved* means the feature is required and no listed item blocks it.
It does not mean a CA has approved any accounting or audit rule. No link requirement is
complete yet. The basic upload (P-08) and the customer summary API (part of L-05 and L-06,
using provisional P-18) are built and tested, not yet accepted. L-05 and L-06 still need their
screens, and showing the summary with the ageing totals.

## A. Requirements from the link

Source: the CORAA product page named in [SPECIFICATION.md](SPECIFICATION.md), in our own words.

| ID | Requirement | Stage | Status | Blocked by |
|---|---|---|---|---|
| L-01 | Age one bill register two ways, operational and statutory, from the same data; neither view is derived from the other | 4 | open | Q-01 |
| L-02 | Operational view for follow-up, with bands from 0-30 days out to over 3 years, based on bill date | 4 | open | P-01, P-02 |
| L-03 | Statutory Schedule III Division II view, five ageing buckets, for the Notes to Accounts | 4 | open | Q-01, R-01 to R-11 |
| L-04 | Both views tie to the same trade receivables closing balance | 4 | open | R-07, P-05, P-06 |
| L-05 | Current year and prior year shown side by side | 4, 5 | approved | — |
| L-06 | Party-wise summary by debtor, drilling down to bills, above and alongside the bucket totals | 4, 5 | approved | — |
| L-07 | A bill with no date is never guessed into a bucket; it is listed as an exception with its ledger and party, for the auditor to follow up or judge | 4, 5 | open | P-05 |
| L-08 | A party that cannot be classified against the Party Master is flagged separately, never silently netted into a bucket | 4, 5 | open | Q-06 |
| L-09 | Exceptions are carried into the paper's own Exceptions section, separate from the register | 7 | approved | — |
| L-10 | SA 505 confirmation status is tracked against the same party list as the ageing | 6 | open | R-12 to R-20, P-09 |
| L-11 | The paper cites SA 505 for external confirmation and the Schedule III ageing requirement | 7 | open | Q-13 |
| L-12 | Nine-section paper. The page names: header and scope; conclusion; procedure cards for every test run; exceptions; underlying register; AI-drafted conclusion. The stated aim is that a reviewer finds evidence in the same place every time | 7 | open | Q-02 |
| L-13 | AI-drafted conclusion that the auditor signs | 7 | open | Q-04, Q-07 |
| L-14 | Present ageing, concentration by party and balances over 3 years as evidence | 4, 5 | open | L-01, P-01 |
| L-15 | The module does not decide provision, write-off or section 41(1) review; the auditor's judgment is recorded in the conclusion section | 7 | approved | — |
| L-16 | Six-lens review of the paper's shape and wording before it reaches an engagement. The page names: ICAI-standard wording, NFRA-inspection scrutiny, engagement-partner read, reviewer pass | 8 | open | Q-03 |
| L-17 | The page says this paper and its AR Ageing paper share bill data and never disagree on a figure | — | open | Q-10 |

Not module features, so not listed: the page's marketing claims (such as build time), offers,
demo invitation, menus and footer.

## B. Rules from standards (all need CA confirmation)

**ICAI-D2:** ICAI Guidance Note on Division II (Ind AS) Schedule III, revised January 2022,
copy hosted by CAalley: <https://mail.caalley.com/gn/68982clcgc55147-gnd2.pdf>.
Page numbers are the printed ones.

| ID | Rule | Source | Status |
|---|---|---|---|
| R-01 | Six rows: undisputed and disputed, each split into considered good, significant increase in credit risk, and credit impaired | ICAI-D2 pp. 32, 45-46 | open |
| R-02 | Ageing columns from the due date of payment: less than 6 months; 6 months to 1 year; 1-2 years; 2-3 years; more than 3 years; with a total | ICAI-D2 pp. 32, 46 | open |
| R-03 | Unbilled dues are disclosed separately; the guidance adds Unbilled and Not due columns before the ageing columns so the total ties to the financial statements | ICAI-D2 pp. 33, 37, 46 | open |
| R-04 | Separate ageing schedules for current and non-current trade receivables | ICAI-D2 p. 47 | open |
| R-05 | The due date follows the terms agreed between buyer and supplier. If none was agreed, in writing or orally, age from the transaction date, when the right to payment became unconditional | ICAI-D2 pp. 33, 37-38 | open |
| R-06 | "Disputed" means disagreement shown by positive evidence; dispute and credit risk are assessed independently | ICAI-D2 p. 38 | open |
| R-07 | For each credit category, disputed plus undisputed amounts match the separate sub-classification disclosure | ICAI-D2 p. 37 | open |
| R-08 | Sub-classification: considered good secured; considered good unsecured; significant increase in credit risk; credit impaired | ICAI-D2 pp. 32, 45 | open |
| R-09 | The loss allowance is presented as one deduction from the total carrying amount, except for purchased or originated credit-impaired receivables | ICAI-D2 p. 37 | open |
| R-10 | The significant-increase and credit-impaired disclosures relate in particular to receivables assessed individually; credit impaired follows Ind AS 109; a footnote on individually assessed amounts is recommended | ICAI-D2 pp. 36-37 | open |
| R-11 | Debts due from directors, other officers, and director-linked firms or private companies are disclosed separately | ICAI-D2 pp. 32, 45, 47 | open |

Page numbers were checked by searching the document's text for key phrases. CA review must
confirm both the pages and the interpretation.

**SA 505:** ICAI Standard on Auditing 505, External Confirmations, effective for periods
beginning on or after 1 April 2010, copy hosted by CAalley:
<https://caalley.com/eqc/18135sa505_rev.pdf>. Summaries below; the standard's wording governs.

| ID | Rule | Paragraph | Status |
|---|---|---|---|
| R-12 | The auditor keeps control: what is confirmed, who is asked, request design (replies come directly to the auditor), sending and follow-ups | 7 | open |
| R-13 | If management refuses a request: ask why and seek evidence, assess the risk implications (including fraud), and perform alternative procedures | 8 | open |
| R-14 | If the refusal is unreasonable, or alternatives do not give relevant and reliable evidence: communicate with those charged with governance and determine the effect on the audit and opinion | 9 | open |
| R-15 | Resolve doubts about a reply's reliability; if a reply is unreliable, evaluate the effect on risk assessment and other procedures | 10-11 | open |
| R-16 | Perform alternative procedures for each non-response. A non-response includes a missing or incomplete reply to a positive request, or a request returned undelivered | 6, 12 | open |
| R-17 | Where a reply to a positive request is necessary, alternatives are not enough; if it is not obtained, determine the effect on the audit and opinion under SA 705 | 13 | open |
| R-18 | Investigate exceptions to decide whether they indicate misstatement | 14 | open |
| R-19 | Negative confirmations are not the sole substantive procedure unless all four conditions hold: low assessed risk with evidence that controls operate; many small, similar items; very low expected exception rate; no known reason for recipients to disregard requests | 15 | open |
| R-20 | Evaluate whether the results give relevant and reliable evidence or more work is needed | 16 | open |

## C. Design proposals (only P-08 and, provisionally, P-18 are approved)

| ID | Proposal | Approver | Stage | Status |
|---|---|---|---|---|
| P-01 | Operational bands in days: 0-30, 31-60, 61-90, 91-180, 181-365, 366 days to 2 years, 2-3 years, over 3 years | CA | 4 | open |
| P-02 | Age = reporting date minus bill date; year limits counted in calendar years | CA | 4 | open |
| P-03 | A statutory item exactly on a 6, 12 or 24 month limit goes to the older bucket; exactly 36 months stays in 2-3 years | CA | 4 | open |
| P-04 | A balance due on the reporting date is Not due | CA | 4 | open |
| P-05 | Items that cannot be aged show in a visible Undated column so totals still tie; they must be resolved before disclosure is final | CA | 4 | open |
| P-06 | Checks: each view equals the register total; the register equals gross receivables in the trial balance; the party summary equals the register; each row is in exactly one band per view; current plus non-current equals the total; disputed plus undisputed matches the sub-classification; tolerance ₹1 | CA | 4 | open |
| P-07 | Further exceptions: credit balance; duplicate party, bill number and period; bill date after reporting date or due date before bill date; balance over 3 years; missing classification fields; missing due date to be supported | CA | 4 | open |
| P-08 | Basic upload template and file handling. Bills: period, customer code, ledger, bill number, bill date, amount. Customers: code, name. Upload rules as in DEC-15 (split from the earlier proposal) | Owner (DEC-15) | 4 | tested |
| P-09 | Confirmation tracker fields, statuses and closing rules; requests are recorded, not emailed, in the first version | CA and owner | 6 | open |
| P-10 | Nine-section order: header and scope; objective and standards; tie-out; procedure cards; ageing and party analysis; confirmations; exceptions; register; conclusion | CA and link sender | 7 | open |
| P-11 | The auditor can edit the AI draft; it is labelled as a draft until the auditor signs | CA and owner | 7 | open |
| P-12 | Evidence files can be attached to procedure cards | CA and owner | 7 | open |
| P-13 | Preparer and reviewer sign-off with a record of who and when | CA and owner | 7 | open |
| P-14 | Operational bands are editable settings | CA and owner | 4 | open |
| P-15 | Screen designs follow the Working Paper Binder's patterns | Owner | 5 | open |
| P-16 | Loss-allowance calculation is excluded | Link sender | 4 | open |
| P-17 | Further template columns (split from P-08): due date, transaction date, whether amounts are gross, current or non-current, unbilled, disputed, credit quality, secured; customer classification, related party, director-linked debt, contact and address details | CA | 4 | open |
| P-18 | Customer share = the customer's positive net total ÷ all positive customer net totals × 100; no share for a zero or negative net total. **Provisional** | Owner (DEC-17); CA to confirm | 4 | tested |

## D. Open questions

| ID | Question | Who answers | Needed before |
|---|---|---|---|
| Q-01 | The page calls both views "bill-date ageing"; the ICAI note ages the statutory view from the due date, or transaction date. Confirm the treatment and tell the link sender | CA; link sender informed | Stage 4 |
| Q-02 | What are the unnamed paper sections, and what is the order? The page's six names may include the same conclusion twice | Link sender, CA | Stage 7 |
| Q-03 | What are the two unnamed review lenses? | Link sender | Stage 8 |
| Q-04 | Which AI service; what client data may it receive; how is the draft produced and limited? | Owner, CA, whoever approves client-data use | Stage 7 |
| Q-05 | Is there a sample bill and party file with client details removed? | Owner | Helpful before Stage 4 |
| Q-06 | What does "cannot classify against the Party Master" mean: party missing, classification missing, or both? Which classifications exist? | CA, link sender | Stage 4 |
| Q-07 | Who may prepare, review and sign? How do users sign in? | Owner, CA | Stage 7 |
| Q-08 | Which export format? | Owner | Stage 7 |
| Q-09 | The page mentions a section 41(1) review. Is it relevant to receivables, including under current income-tax law? Not verified | CA or tax reviewer | Stage 7 |
| Q-10 | Is an AR Ageing paper required? Does Oak Audit have one that must agree with this module? | Owner, link sender | Stage 4 |
| Q-11 | The Working Paper Binder's notes restrict automatically drafted conclusions (they refuse them from WorkMind but accept them from some other modules). How will this paper be passed to it? | Owner, CA | Stage 9 |
| Q-12 | Who is the CA reviewer, and who speaks for the people who sent the link? | Owner | As early as possible |
| Q-13 | Are the ICAI note and SA 505 copies current? The MCA notification of 24 March 2021 could not be retrieved; later amendments were not checked | CA | Stage 4 (ICAI), Stage 6 (SA 505) |
| Q-14 | Are the Pass 2 connections required for the module to count as complete? | Owner, link sender | Stage 8 |
