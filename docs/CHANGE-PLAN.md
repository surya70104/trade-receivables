# Plan: changes after the accounting-rule review

Date: 1 December 2026. **Status: Pass A (A1 to A6) built and tested the same day, after the
owner's instruction. Migrations 0008 to 0011 are rehearsed on a copy and are NOT applied to
the main database until the owner approves.** Where this plan and what was built differ,
section 6 applies.

The review answers and instructions were given in chat. They name no reviewer or date, so every
rule stays **provisional**. Following the specification (section 3), a rule that is still open is
not built, and a design choice needs written approval: approving this plan is that approval for
the choices marked **choice**.

"Pass A" and "Pass B" below are parts of this change, not the project's Pass 1 and 2.

## 1. What exists now (inspected)

- Database at migration **0007**. No signed paper. 2 engagements, 8 bills, 1 confirmation with
  4 entries, 1 procedure card with 2 versions, 0 exception responses.
- **Allowed difference:** the standard is 1.00 in code; an empty setting means "standard".
  One engagement has 1.00 **saved as its own value** and one uses the standard. Saving day
  ranges also saves the current difference, so a saved 1.00 may not have been chosen.
- **Schedule III ages:** due date, else transaction date when no due date was agreed. Exactly
  6 months is "6 months to 1 year"; exactly 1, 2 or 3 years stays in the younger column.
  Exactly 3 years is in "2-3 years" **already**.
- **Exceptions** (E01 to E08) each belong to one bill; saved responses require a bill.
- **Confirmations:** positive only; undelivered is part of "no reply"; one per customer and
  year; no selection reason or method.
- **Procedure cards:** title, objective, work done, result, finding, name. No test date or
  evidence-examined field.
- **Sign-off** is blocked only by no bills or no conclusion; other items need a tick.
- Division II only. No sign-in.

## 2. Conflicts and gaps to record

1. **Boundaries.** An earlier review answer put exactly 1, 2 and 3 years in the older column.
   The later instruction keeps exactly 3 years in "2-3 years" and changes no other boundary
   without a documented interpretation. So **no boundary changes**; the interpretation above
   and this conflict are recorded.
2. **Loss-allowance and related-party fields:** the instruction says "agreed" fields, but no
   field list has been given. See Pass B.
3. **Blockers:** "required procedures" and "critical matters" have no full definition. Only
   the blockers in stage A6 are proposed, each with its basis.
4. **Missing due date:** informational flag only. The Schedule III treatment is unchanged.

## 3. Pass A: clear changes

Each stage: build, run **all** backend and screen tests, report done, pending and failures,
commit only if they pass, then **wait for the go-ahead** (specification section 7).

### A1. Reconciliation, and records of decisions

- Standard allowed difference becomes **0.00**. Saved own values are not changed.
- Saving day ranges no longer turns the standard into a saved own value (**choice**).
- Record a **reason** for a difference between positive bills and the book balance: reason,
  name, time, and the two amounts it explains. Add-only. If either amount changes, the reason
  no longer applies. C3 still shows **Failed**; it also shows "explained" (**choice**).
- Document: the boundary interpretation, and **no sign-in or role enforcement** as a
  limitation needing a future security decision (review answer 14 asks for separate preparer,
  reviewer and signing-authority permissions; they are **not enforced**).
- Database: **0008**, new table `reconciliation_reason`.

### A2. Exception flags

- **E08** (no due date) is marked **information** and does not count as an unfinished item.
- **E09 book-to-bill mismatch:** one per year when the difference exceeds the allowed one. It
  is answered by the A1 reason.
- **E10 unexplained confirmation difference:** one per confirmation whose different amount is
  not investigated. It clears when the investigation is recorded.
- E09 and E10 are not tied to a bill, so they have no separate response; saved bill responses
  are unchanged (**choice**). Database: none beyond 0008.

### A3. Test details and customer selection

- Procedure card: **test date** (not in the future) and **evidence examined**, required for
  new versions. Preparer, procedure (work done) and result already exist. Review answer 12
  also asks for a **conclusion** per test: a required conclusion field is included
  (**choice**; say if not wanted).
- Confirmation: **why the customer was chosen** and **selection method**, required when
  choosing. For the existing one they show "not recorded" and can be added once.
- Database: **0009**, new empty-allowed columns `test_date`, `evidence_examined`,
  `conclusion` on `procedure_version`; new add-only table `confirmation_selection`.

### A4. Positive and negative confirmations; undelivered

- Request type is chosen when the request is recorded: positive or negative.
- **Negative (SA 505 paragraph 15):** record whether it is the only substantive procedure for
  the risk. If yes, it is allowed only when all four conditions are confirmed: (a) low assessed
  risk with evidence that relevant controls work; (b) many small, similar items; (c) very low
  expected exception rate; (d) no known reason for recipients to disregard it.
- No answer to a negative request is shown as **"No disagreement received"**, never as
  agreement or a confirmed balance (paragraph A23).
- **Undelivered** becomes its own step. It counts as a non-response needing other procedures
  (paragraphs 6(d) and 12). Applying this to an undelivered negative request too is a
  reading of 6(d) (**choice**).
- Agreements, disagreements, non-responses and refusals are already recorded.
- Database: **0010**, `request_type` and the four condition answers on `confirmation_entry`;
  the allowed step names are widened. Existing requests read as positive, the only type that
  existed.

### A5. Report section 1

- Add **accounting framework** (typed; no preset value) and **report date** (typed; its
  meaning is not assumed to be the signing date) (**choice**).
- Show company, years and reporting dates, **preparer**, **reviewer** and **pending matters**.
- The reviewer signs after the copy is saved, so the reviewer's name is printed from the
  review record beside the saved copy, not inside it. All names say identity not checked.
- Database: **0011**, two new allowed kinds in `paper_text`.

### A6. Sign-off controls

**Block the preparer's signature:**

| Block | Basis |
|---|---|
| No bills, or no conclusion | Existing (DEC-28) |
| Doubt about a reply not resolved | SA 505 paragraph 10 |
| Unreliable reply with no further procedure recorded | Reading of paragraphs 11 and 16 (**choice**) |
| Non-response or undelivered with no other procedure | Paragraph 12 |
| Other procedures recorded as not enough | Paragraph 16 (**choice** to block) |
| Refusal with no other procedure | Paragraph 8(c) |
| Different amount not investigated | Paragraph 14 |
| Chosen but not sent, or still waiting | The auditor chose the procedure and has not finished it (**choice**) |
| Book difference beyond the allowed one, with no reason | Instruction and review answer 6 |
| The module's own checks C1, C2, C4, C5 or C6 fail | Its figures disagree with each other (**choice**) |

**Stay as pending matters** (no supported rule yet): flags without a response; a recorded
misstatement; a necessary reply not obtained (paragraph 13) and refusal matters to take to
those charged with governance (paragraph 9), because the app has no agreed way to record how
they were resolved; procedure cards not completed, because no test is marked as required;
missing Schedule III information; no scope.

When pending matters exist, a tick is **no longer enough**: the preparer writes an
**evaluation**, and the reviewer must write a note to approve. The reviewer cannot approve if
a block applies. Database: none (the signature note column is used).

## 4. Pass B: waiting for definitions (not built)

| Item | Needed |
|---|---|
| Loss-allowance information fields (no calculation) | The field list. **Proposal:** for each year, recorded allowance amount, how it was determined, and the evidence supporting it |
| Related-party information fields | The field list. **Proposal:** for each customer, related party (yes, no, not given) and the relationship; the existing director field stays |
| Flags for missing allowance or related-party information, unbilled dues, post-year-end changes, missing confirmation evidence | What triggers each, and what data it uses |
| Blocking on misstatement, paragraphs 9 and 13, flags, or procedure cards | What counts as critical or required, how it is resolved, and who approves |
| Role permissions | A future sign-in and security decision |
| Currency of Schedule III, MCA amendments and SA 505 | Verification with effective dates before release |

Division I is not introduced. No other project is touched.

## 5. Database change plan

All changes **add** tables or columns, or **widen** a list of allowed values. None edits or
deletes saved rows. New record tables are select-and-insert only for the app account.

| Migration | Stage | Change | Effect on saved data |
|---|---|---|---|
| 0008 | A1 | Table `reconciliation_reason` | None |
| 0009 | A3 | 3 columns on `procedure_version`; table `confirmation_selection` | 2 card versions show "not recorded" |
| 0010 | A4 | Columns on `confirmation_entry`; wider step list | 4 entries unchanged |
| 0011 | A5 | Wider kinds in `paper_text` | None (0 rows) |

For each migration:

1. Test it on a temporary database, including applying it over rows like the saved ones.
2. Ask before applying it to the main database.
3. First save a backup of the main database in this project's `var\backups` folder (not
   committed).
4. Count rows and total bill amounts before and after.
5. If something fails, the migration runs in one transaction and changes nothing. After a
   successful migration, going back would drop what was newly recorded, so restore from the
   backup instead.

No stored allowed difference is rewritten: the engagement with its own 1.00 keeps it until
someone chooses the standard.

## 6. What was built differently from this plan

The owner's instruction approved only clearly defined and justified blocks and no conclusion
box unless the specification required it.

- **A3:** no conclusion field (the specification does not require one). Migration 0009 adds two
  columns, not three.
- **A6:** the blocks marked **choice** in the table above were not built: unreliable reply with
  no further procedure; other procedures recorded as not enough; chosen but not sent or still
  waiting; failure of checks C1, C2, C4, C5 or C6.

**Later change:** the age limits in sections 1 and 2 describe the module at the time of this
plan. Exactly 1 and 2 years were changed afterwards (decision DEC-32).
