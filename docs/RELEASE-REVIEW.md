# Stage 8: testing, safety and release review

Date: 1 December 2026. **Result: not ready for real use.** The module works as a provisional
test version with made-up data. Reasons are under "What blocks real use".

This is the builder's own review, helped by a second AI agent that read the code without
seeing the builder's conclusions. **It is not a review or approval by a chartered accountant,
an engagement partner, a reviewer or NFRA, and no outside security specialist has tested it.**

## 1. Testing

| Test | Result |
|---|---|
| Backend automated tests | 453 passed (448 before the checks in section 6) |
| Screen automated tests | 130 passed (128 before the checks in section 6) |
| Code style, types and screen build | Passed |
| Known-vulnerability check, screen libraries (`npm audit`) | None reported |
| Known-vulnerability check, Python libraries (`pip-audit`) | None reported |
| Search of Git history for key-like text and `.env` files | None found |

**Stress test** (temporary database; 20,000 made-up bills, the most one upload accepts; 2,000
customers). Totals, bill counts and the paper's current-year register agreed with figures
worked out separately by the test script. All total checks except the book-balance one (C3,
given an arbitrary balance) passed. Times on this computer, before the stage 8 fixes:

| Step | Time |
|---|---|
| Upload | 8 s |
| A list or ageing screen | under 3 s (total checks about 7 s) |
| Open the working paper (14 MB sent to the screen) | 20 s |
| Save a conclusion, sign, approve | about 19 s each |
| Signed PDF (997 pages) | 38 s |

The working paper is slow at this size, and saving waits while it is read.

**Browser:** stage 7 screens were tried by hand-driven browser steps. A real file chosen in the
browser for evidence was not tried (the file was sent directly to the app). A file saved by
Microsoft Excel has never been tried.

## 2. Safety review

### Found and fixed

| Severity | Problem | Fix |
|---|---|---|
| High | A bill dated near the year 9999 was accepted, then crashed exceptions, the paper and signing for good (bills cannot be deleted) | Dates must be 1900 to 2100, also for year-ends; date arithmetic can no longer overflow |
| Medium | A page from another program on this computer (another local port) could read and add data | Cross-origin reading off; changes accepted only from the app's own two addresses |
| Medium | An AI draft could overwrite a conclusion saved while the AI was writing, or quote old totals | The draft is saved only if the paper is unchanged |
| Medium | No limit on request size | Requests over 6 MB are refused before they are read |
| Medium | Histories and evidence could grow without end | Ceilings: 100 versions per card, 100 steps per confirmation, 100 responses per flag, 200 versions of scope or conclusion, 100 signature records, 200 MB of evidence per engagement |
| Low | The app account could change saved engagements, years, customers, uploads and bills | Migration 0007 removes those rights; the app refuses to start with another account |
| Low | The paper could mix two moments if something was saved while it was read | Saving now waits while the paper is read |
| Hardening | A signed copy was not compared with its fingerprint | It is now compared and refused if different |
| Hardening | Built-in API pages loaded scripts from an outside website | Turned off |

### Known and not fixed

- **No sign-in.** Anyone who can use this computer or reach these local ports can read and add
  records, and signatures are only typed names. This is a recorded decision (DEC-28).
- A screen left open can save a procedure card or text over a newer one. The older version
  stays in history, but the screen gives no warning.
- Evidence files are not scanned for viruses.
- Data and evidence are not encrypted by the app. Backups and retention are not designed.
- This computer's PostgreSQL server accepts network connections on port 5432 (it is shared with
  other software and was not changed). Whether other computers can sign in depends on its own
  settings and the firewall, which were not checked.
- The database owner account can still change or delete anything.
- The app runs as a development setup, not a deployment.

## 3. Review through the four named lenses

The link says the paper's procedures, exceptions and AI-drafted conclusion are checked
through six lenses and names four. **Two are unnamed, so the six-lens review is not complete**
(requirement L-16, question Q-03). The link does not say what each lens checks; the questions
below are the builder's own. Nothing here was checked against the full text of any auditing
standard except SA 505. Points marked **decide** were not changed, because they need a CA or
the owner.

### ICAI-standard wording

- The paper claims no compliance and says the wording is unconfirmed.
- It cites only SA 505 and Schedule III Division II, as requirement L-11 asks.
- **Decide:** whether it should name the audit assertions each test and confirmation covers,
  and refer to other auditing standards (for example on audit documentation).
- **Decide:** whether terms such as "tie-out", "flag" and "Compared with" are suitable.
- The objective is the builder's plain draft.
- The AI is instructed not to give an opinion, claim compliance or decide provisions. **No real
  AI draft has been produced, so its wording has not been reviewed at all.**

### NFRA-inspection-style scrutiny

Questions an inspector might ask that the paper cannot fully answer:

- **Who** prepared and reviewed it? Only typed, unchecked names.
- **When** was each test performed? A card records when it was saved, not the date of the work.
  **Decide:** add a "date performed" field.
- **Why** were these customers chosen for confirmation, and is that enough? No reason or sample
  basis is recorded. **Decide:** add one.
- What is the **overall evaluation** of the confirmation results (SA 505 paragraph 16)? It has
  no field of its own; the auditor would have to write it in the conclusion.
- Materiality and assessed risk are not recorded. **Decide** whether they belong here.
- Evidence files are listed with fingerprints but are not inside the PDF.
- In its favour: history is kept, the signed copy is saved unchanged, unfinished items are
  stated, and AI text is labelled.

### Engagement-partner read

- **Fixed:** unfinished items appeared only on the last page; they are now also on page 1.
- Signing is allowed with unfinished items, even failed checks, after a tick. **Decide** whether
  some items should block signing.
- Schedule III tables with only zeroes take much of a small paper. **Decide** whether to shorten
  them without losing a required row.
- A long list of flags has no summary by type in the PDF. **Decide** whether to add one.

### Reviewer pass

- A reviewer can approve or return with a note, and cannot approve a changed paper.
- The reviewer cannot comment on a section or a card, only give one note.
- The reviewer is not asked to acknowledge unfinished items separately.
- Nothing proves the reviewer is a different person.

## 4. What blocks real use

1. No CA has confirmed the ageing, exception, check, share or confirmation rules, the paper's
   wording, or that the copies of the standards used are current.
2. Two of the six review lenses are unnamed.
3. There is no sign-in, so access and signatures are not controlled.
4. The AI draft has never been tried with the real service, and who may approve sending a real
   client's totals to it is undecided.
5. No test with real-world files, including one saved by Microsoft Excel.
6. No backup, retention, encryption or deployment design.
7. The link says "bill-date ageing" for both views; the Schedule III view ages from the due
   date. Unconfirmed (question Q-01).

## 5. Not built

- Loss allowance (recorded as excluded).
- The shared-data link with an AR Ageing paper (requirement L-17, question Q-10).
- Replacing an upload; sending confirmation requests; negative confirmations.
- A history of earlier book balances and settings (the link's heading "Every trace
  logged").
- Connections to other modules: the owner decided none are to be built (DEC-30). They were
  stages of the earlier plan; the link's text names no Binder or Financial Spine.

## 6. Second check against the link (same day)

The link's page text was compared with the code again. Five requirements already reported as
built did not fully match it (current and prior year side by side; party summary with the
ageing totals; ledger on exceptions; procedure cards for the module's own tests; citations).
They are fixed and have tests; see decision DEC-30. The stress test and the earlier PDF page
count were measured before these additions.

## 7. After the Pass A changes (same day)

Automated tests: 557 backend and 149 screen tests passed. The four new migrations were
rehearsed on a restored backup: every earlier table's checksum, row count and both totals were
unchanged. Points in section 3 now answered: the test date, evidence examined and the reason
and method for choosing customers are recorded, and some items now block signing (decision
DEC-31). Still open: the overall evaluation of confirmations has no field of its own;
materiality and assessed risk are not recorded; page 1 of the PDF lists pending matters twice
(the summary and section 1). The stress test was not repeated after these changes.

Open after Pass A: loss-allowance and related-party fields (no agreed list); other proposed
flags (no agreed triggers); blocks without an approved rule (listed in DEC-31); CA
confirmation of the age boundaries (set by the owner's instruction, DEC-32); currency of the standards; role permissions; AR Ageing
sharing; two review lenses; a history of earlier book balances and settings.

**Later:** the two sign-off gaps are closed and section 1 states the ageing rules (DEC-33).
There is still no step for recording the effect on the audit opinion under SA 705.

**Later:** the history of balances and settings is built (DEC-36, migration 0012), and the PDF
no longer prints pending matters twice at the start.

**Later:** the AI draft now uses a model on this computer (DEC-37). It has been tried only with
made-up data; its error rate is unknown and its licence is not reviewed.

## 8. Final check against the link (1 Dec 2026)

The link's page text was read again and compared line by line.

**Built and tested with made-up data (all provisional):** two ageing views from one register;
operational bands to over 3 years; the five Schedule III buckets; current and previous year
side by side; customer summary with drill-down to bills; undated and unclassified bills shown
as exceptions with ledger and customer; agreement of both views with the same bill totals and
the entered book balance; nine sections, including cards for the module's own tests;
exceptions in their own section; confirmations on the same customer list, citing SA 505;
no provision, write-off or section 41(1) decision; history of entries; an AI-drafted
conclusion the auditor signs (local model, DEC-37).

**Not met:**

1. Six-lens review: four lenses are named; the other two are not. The builder's own review
   with the four (section 3, with later changes in sections 7 and 8) is not an expert review.
2. Data shared with the AR Ageing paper: that module is not part of this work.
3. "Bill-date ageing" in both views: the Schedule III view ages from the due date, or the
   transaction date, following the ICAI guidance note and the CA answers passed on.

Three of the nine section names are the builder's, because the page does not give them.

**The AI draft against the four named lenses** (builder's view): wording is plain and gives no
opinion, but is not checked as ICAI wording. For an inspector or partner, the model's part
only rewords states, adds no evidence or reasoning, and its error rate is unknown. A reviewer
sees it marked as AI text until the auditor saves their own; the labels inside the text stay
unless the auditor removes them.

**Speed, 20,000 made-up bills, on this computer** (DEC-38): working paper about 5 s (23 s
before), saving the conclusion 4.5 s (19 s), signing and approving about 10 s (23 s), total
checks 2.3 s, exceptions 3.4 s. The signed PDF is unchanged at about 37 s (1,065 pages).
The first view of some summary screens just after a large upload took up to 7 s.

**Screens tried by driving their own buttons and fields** (temporary database): choosing,
sending, doubtful reply, reliability, investigating a difference, refusal, other checks,
history, warning response, procedure card, attaching and downloading evidence, scope, report
date, conclusion, signing, returning, signing again, and refused uploads. No fault was found.
Not tried by hand: adding a reason to a choice made before reasons were recorded (automated
tests only). No file saved by Microsoft Excel has been tried.

## 9. Lenses five and six (1 Dec 2026, DEC-39)

The builder's own review, from ICAI study material. **It is not a review by a chartered
accountant, partner, quality reviewer or NFRA.** The two lenses are this project's choice.

### Lens 5: SA 230, would an experienced outsider understand the work?

| Point | Result |
|---|---|
| Work done, results and evidence | Procedure cards and confirmation entries record them |
| Which items were tested | **Added:** the card now asks; the app cannot check the answer |
| Who did the work, and when | Cards: name and test date. **Open:** confirmation steps and warning responses record a time but no name, and changes to balances and settings record no name |
| Who reviewed, when, how far | **Added:** what was reviewed, with name and time. Names are not checked |
| Discussions of significant matters | **Added:** a typed record |
| Information disagreeing with the conclusion | **Added:** a typed record |
| Significant matters and judgments | **Added:** a typed record |
| Assembling and locking the final file | **Open:** not built; signed copies are kept unchanged, but new entries stay possible |

### Lens 6: could a quality reviewer judge the significant judgments?

| Point | Result |
|---|---|
| Find the judgments and problem items | **Added:** a list for the reviewer and the auditor's own record |
| Selected documentation behind them | The paper holds cards and confirmation history; evidence files are listed, not printed |
| Record of discussion with the engagement partner | Can be typed under discussions; no field of its own |
| A separate quality reviewer's sign-off | **Open:** the app has a preparer and one reviewer only, with no sign-in |
| Financial statements, proposed audit report, independence, consultations | Outside this module |
| Whether a quality review is required for an engagement | The firm's decision; the app does not ask |

**Six lenses now applied by the builder:** the four named (sections 3, 7 and 8) and these two.
Open points from all six remain open.

## 10. After the research on the open points (DEC-40)

- **Link item "bill-date ageing in both views":** met as a marked comparison; the disclosure
  tables still count from the due date or transaction date.
- **AR Ageing sharing:** only this side is built (a download). Not complete: there is no other
  paper to connect to or test against.
- **Six lenses:** CORAA publishes four. Two remain this project's choice.
- Cards now name their standard and the conclusion appears early, as CORAA's post describes.
