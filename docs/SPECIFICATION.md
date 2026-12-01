# Trade Receivables module: specification

Version 0.1 (Stage 1), 30 November 2026. Not yet approved by a chartered accountant (CA) or by
the people who sent the reference link.

## 1. What the module is for

An auditor uses it to check and document trade receivables: money customers owe for goods sold
or services given. The result is a working paper showing what was checked, what was found and
what the auditor concluded.

## 2. Where requirements come from

The firm was given a web link in place of a requirements document:

- CORAA, "Trade Receivables Working Paper" product page:
  <https://coraa.ai/products/ai-agents/working-papers/trade-receivables>
  (page text read on 30 November 2026; images, screen graphics and linked pages not reviewed).

It is a product page, not a full specification. It names features but does not give screens,
input columns, formulas or most detailed rules. We build the features for Oak Audit with our own
name, design and wording.

[REQUIREMENTS.md](REQUIREMENTS.md) is the single list of requirements, standard-based rules,
design proposals and open questions. This file does not repeat them.

## 3. The rule for building

No requirement is built as a rule on an assumption.

| Type | What makes it acceptable |
|---|---|
| Link | The page says it. This shows what was requested, not that an accounting or audit rule is correct. |
| Standard | Source, edition and page or paragraph are recorded. A CA confirms it is current and applies. |
| Design choice | The link and standards do not settle it. The right person approves it in writing. |
| Open | No confirmed answer yet. The part that depends on it is not built. |

If sources conflict, both are recorded, a CA decides the accounting or audit treatment, and the
people who sent the link are told. A new question stops only the part that depends on it.

**Exception for Stage 4 (DEC-19):** unconfirmed rules were built as a provisional test
version. Their results are marked provisional, only made-up or anonymised data may be used,
and the completion criteria in section 8 still require CA approval.

## 4. Agreed scope

The decisions and their history are in [DECISIONS.md](DECISIONS.md).

- A web application in its own folder, repository, database and database roles.
- Same technology stack as the other Oak Audit modules (checked against the Working Paper
  Binder only).
- Schedule III **Division II** (Ind AS), as the link states. Division I is not in scope.
- Data comes in through an **Excel upload into this module**. No other module is needed to use it.
- The working paper includes an **AI-drafted conclusion that the auditor signs**.

Not in scope of this version:

- Deciding provisions, write-offs or tax treatment (the link leaves these to the auditor).
- Calculating loss allowances (proposed exclusion, see P-16; the link puts provision in a
  separate AR Ageing paper).
- A Workbench connection (possible later addition) and direct Tally import.

## 5. Technology

| Layer | Technology |
|---|---|
| Backend | Python 3.11, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, pydantic-settings |
| Database | PostgreSQL 16 |
| Frontend | React 19, TypeScript, Vite, Tailwind 4; Node 22 through fnm |
| Tests and checks | pytest, Hypothesis, Vitest, Ruff, mypy (strict) |

Reading Excel files will need one more library, chosen in Stage 4.

## 6. Plan: 2 passes, 10 stages

| Pass | Stage | Content | Main layers |
|---|---|---|---|
| 1 | 1 | Git, folders, specification, requirements list, decision log | Documents |
| 1 | 2 | Backend and frontend setup, health check, test tools, ports | Backend, frontend, database settings |
| 1 | 3 | Database tables, rules and migrations | Database, backend |
| 1 | 4 | Excel template and upload, validation, ageing, customer totals, exceptions, checks | Backend, database |
| 1 | 5 | Setup, upload, bill list, ageing, drill-down, exception and check screens | Frontend, backend, database |
| 1 | 6 | SA 505 confirmation tracking | All |
| 1 | 7 | Procedure cards, evidence, nine-section paper, AI draft, review, sign-off, export | All |
| 1 | 8 | End-to-end testing with anonymised data, security, guides, six-lens release review | All |
| 2 | 9 | Send the finished paper to the Working Paper Binder (Binder changes need approval) | Backend, frontend |
| 2 | 10 | Get the book balance from the Financial Spine, if it can provide it | Backend, frontend |

## 7. How each stage runs

1. Explain what will be built.
2. Build it.
3. Test it. If a test fails, fix and test again without committing.
4. When the tests pass, commit on this computer. Nothing is pushed.
5. Explain the changed files and test results.
6. Wait for the go-ahead before the next stage.

## 8. When the module is 100% complete

1. Every module feature in the link is on the requirements list.
2. All details needed to build them are settled and approved; no required item is open.
3. Every requirement on the approved list is built.
4. Every requirement has been checked and has passed, with automated tests where possible.
5. A CA has approved the accounting and audit rules, and the final six-lens review is done.
6. The owner, and the people who sent the link if they are accepting it, have approved the result.

If the Pass 2 connections are required, they must be done too. A required item that is blocked
stays on the list; it is removed only with approval from whoever sets the requirements.
Completion does not guarantee that the software has no errors.

## Update, 1 December 2026

The owner decided that no connection to another module is to be built (DEC-30). Any stage in
this document for connecting to the Working Paper Binder or the Financial Spine is withdrawn.
