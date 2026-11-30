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
