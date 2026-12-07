# Trade Receivables: user guide

**Test version.** The rules and wording are not confirmed by a chartered accountant. Use only
made-up or fully anonymised data. There is no sign-in: names are typed and not checked.

Amounts customers owe the company are called **trade receivables**.

## Before you start

1. The app must be running (see "Run" in the project's `README.md`).
2. Open <http://127.0.0.1:3020> on the same computer.

Most records **cannot be edited or deleted** once saved: exception responses, confirmation
steps, procedure card versions, evidence files, scope and conclusion versions, and signatures.
You add a new version or a new step instead. Check before you save.

## The steps

### 1. Create the engagement

An engagement is one audit job. Enter the engagement reference, the client name, the current
year-end and, if there is one, the previous year-end.

Then enter the **book balance** for each year: the trade receivables total in the company's
accounts, before any loss allowance. Without it, one total check cannot run.

### Planning and completion sections

The engagement screen is grouped in three phases: **1 Planning**, **2 Execution** and
**3 Completion and conclusion**. Planning has five sections (engagement acceptance, engagement
letter, understanding the entity, materiality, risks and planned response); completion has
two (receipts after the year-end, management representation).

Open a section, answer the questions and press **Save as in progress** or **Save and mark
done**. Marking done needs every required answer; unanswered ones are marked "Answer needed".
Every save is kept, with the typed name and time. Materiality and the risk assessment are now
entered here; the working paper shows them.

### 2. Upload the bills

1. Press **Download Excel template**.
2. Fill the **Bills** and **Customers** sheets. Read the instructions sheet. Paste values only.
3. Choose the file and press **Upload**.

If any row has an error, **nothing is saved** and the problem rows are listed. An engagement
accepts **one successful upload**; replacing it is not supported. One file can hold up to
20,000 bills and be up to 5 MB.

### 3. Review the figures (Execution, steps 2.2 to 2.10)

| Screen | What it tells you |
|---|---|
| View bills | Every saved bill |
| Customer summary | Totals and share for each customer |
| Operational ageing | Age counted from the bill date, for follow-up; the totals show both years side by side |
| Schedule III ageing | Age for the year-end disclosure, from the due date, or the transaction date if you said no due date was agreed |
| Exceptions | Items to look into. A flag is not by itself an error |
| Total checks | Whether totals agree: Passed, Failed or Not checked |

**Change history** (on the engagement screen, press **Show change history**) lists earlier
book balances and settings with the time each was saved. No name is recorded.

**Comparison from the bill date:** below the Schedule III tables, the same bills are also
counted from the bill date. It is **not for disclosure**.

**Download shared bill data** (engagement screen) saves a file with every bill, the totals
and a fingerprint, for another paper to read. It is not connected to any other module.

**Schedule III age groups** go by calendar dates, not by counting days. A bill that is exactly
6 months old is in "6 months to 1 year"; exactly 1 year, in "1-2 years"; exactly 2 years, in
"2-3 years". Exactly 3 years stays in "2-3 years"; one day later it is "More than 3 years".
Where a month is shorter, its last day counts (from 29 Feb 2024, one year is 28 Feb 2025).
These groups are provisional.

**Book difference:** the standard allowed difference is Rs 0.00. You can save your own for
an engagement. Under the book balance comparison you can record **why** the figures differ.
The check still shows Failed; the difference is then also shown as explained. If either
amount changes, the reason no longer applies.

**Two warnings are not about one bill:** E09 (bills differ from the book balance; record a
reason) and E10 (a customer's different figure is not yet investigated). A missing due date
(E08) is marked **Information** and does not count as unfinished.

A passed check shows that totals agree. It does not show that the data or the rules are right.

**Exceptions:** press **Add response**, choose "Follow-up needed" or "Reviewed" and write a
note. The flag stays.

### 4. Confirmations

The auditor asks customers to confirm what they owe. **The app sends nothing.** You send the
request yourself and record what happens.

1. Press **Choose for confirmation** beside a customer. Say **why** you chose them and **how**
   (the selection method). This is recorded once.
2. Press **Record next step**. Only the steps that fit are offered.
3. When you record the request as sent, choose **positive** (reply in every case) or
   **negative** (reply only if they disagree). A negative request can be the only substantive
   procedure only if you confirm all four conditions of SA 505 paragraph 15. No answer to it
   shows as **No disagreement received**, which is not a confirmation.
4. Follow the yellow warnings. A different amount must be investigated. No reply, or a
   request **returned undelivered**, needs other checks. A spoken answer is not a
   confirmation.

### 5. Procedure cards

Make one card for each audit test: its name, objective, work done, **date of the test**,
**evidence examined**, the **standard the test follows** (write None if none), result, finding (required for an exception) and your name. You can attach proof files (PDF, PNG, JPG, XLSX, DOCX, CSV or
TXT, up to 5 MB each, 20 per card). Files are **not scanned for viruses** and cannot be
removed. A card can be marked as removed; it stays in the history and the paper.

### 6. Working paper

1. In section 1 type the **accounting framework** and **report date**. Write the **scope** and
   the **conclusion**. Save each with your name.
2. Read **Unfinished items** in section 9.
3. Press **Download draft PDF** and read it.

**AI draft (optional):** it uses an AI **on this computer** (Ollama must be running; see
`README.md`). Tick the box, type your name and press **Write AI draft**. It can take a few
minutes. The draft has two parts:

- **Overview:** the AI rewords short statements such as "the bills do not match the book
  balance". It is given no numbers. **It can be wrong: check it.**
- **Figures and pending matters:** written by the app from your saved data, not by the AI.

If the AI's overview fails the app's checks five times, nothing is saved: try again or write
the conclusion yourself. Press **See what would be sent to the AI** to see what it is given.

**For the reviewer (section 9):** the app lists matters it can see that need a look. It is
not complete. Below it, record **significant matters and judgments**, **discussions** about
them (what, with whom, when) and **information that disagrees with the conclusion**. Write
"None" where there is nothing. On approval, the reviewer must write **what they reviewed**.

### 7. Sign and review

- **Items that block signing** are listed first. They are: no bills or no conclusion; a book
  difference with no reason; and a chosen customer whose doubtful reply, missing or
  undelivered reply, different amount or management refusal has not been dealt with. A reply
  found **unreliable** blocks until other checks are enough or a usable reply arrives. A
  **positive request still waiting for a reply** blocks too, and a **follow-up alone** does
  not remove the block: you need a usable reply, or other checks that
  are **enough**. Other checks marked **not enough** block too. If you marked a reply as
  **necessary** and have not obtained it, signing stays blocked even with other checks; the app
  has no step yet for deciding the effect on the audit opinion (SA 705).
- **Pending matters** do not block, but you must tick that you have seen them **and write
  your evaluation**. The reviewer must then write a note to approve.
- **Preparer:** tick the boxes, type your name, press **Sign as preparer**. The app saves a
  copy of the paper as signed.
- **Reviewer:** read the signed PDF, type a **different** name, then **Approve** or **Return
  to preparer** (a return needs a reason).
- **Download signed PDF** gives the saved copy.

A typed name **does not prove who signed**.

If anything changes after signing, the screen says so. The signed copy does not change, but a
changed paper cannot be approved until the preparer signs it again.

## Messages you may see

| Message | What to do |
|---|---|
| "The paper has changed since you opened it" | Press **Reload paper**, read it again, then sign |
| "This step does not fit where the confirmation stands now" | Reload the page and try again |
| "Cannot reach the backend" or "status 502" | The app has stopped or is starting. Start it, then press **Try again** |
| "This engagement already has uploaded data" | Make a new engagement for a different file |

## Limits

Dates from 1900 to 2100. Per item: 100 versions of a procedure card, 100 steps for a
confirmation, 100 responses for a flag, 200 versions of the scope or of the conclusion
and 100 signature records. 200 MB of evidence per engagement. With very large files (about
20,000 bills) the working paper and PDF take from 20 to 40 seconds.

## What the module does not do

- Calculate a loss allowance, or decide a provision, write-off or tax matter. (You can type a loss allowance and related-party records; the app only shows them.)
- Send confirmation requests, or record "reply only if you disagree" requests.
- Check who is using it, or enforce preparer, reviewer or signing-authority permissions.
  Names are typed in the box at the top and kept with every action, but not checked. Anyone using this computer can do every action. This needs a future security decision.
- Connect to any other module or application.
- Print Indian scripts such as Devanagari correctly in the PDF.

## Sign-off, locking and records added in migration 0015

- Type your name in the box at the top. It is kept with each save.
- Sign-off is blocked while the bill total does not agree to the book balance.
- After the reviewer approves, a different quality reviewer signs. The engagement is then read-only until unlocked with a name and a reason.
- Materiality, performance materiality, risk assessment and SA 705 impact are typed in the paper.
- "Loss allowance and related parties" records what management's records show. Nothing is calculated.
