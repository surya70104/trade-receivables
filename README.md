# OAK Audit: Trade Receivables

An audit module for checking and documenting trade receivables: ageing, party summary,
exceptions, SA 505 confirmations and a signed working paper.

**Status:** Stages 4 to 7 are built as a **provisional test version**: upload, customer
summary, both ageing views, exceptions, total checks, SA 505 confirmation tracking, procedure
cards with evidence, the nine-section working paper, typed sign-off, PDF export and an
optional AI draft of the conclusion (off without a key; never tried with the real service).
Final testing and release review (stage 8) and the connections (stages 9 and 10) are not done.
**The rules and wording are not confirmed by a CA and must not be used for a real audit.**
Stage 7 needs database update 0006.

**Use only made-up or fully anonymised data: there is no sign-in, and signatures are typed
names. Run it on this computer
only.**

## Documents

| File | Contents |
|---|---|
| [docs/SPECIFICATION.md](docs/SPECIFICATION.md) | Purpose, requirement source, scope, stack, plan and completion criteria |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | Every requirement, standard-based rule, design proposal and open question, with status |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Numbered decisions |

## Layout

| Folder | Contents |
|---|---|
| `backend/src/oak_receivables/` | FastAPI app: `api` (routes), `schemas` (request and response shapes), `models` (tables), `services` (rules and calculations, from Stage 4) |
| `backend/alembic/` | Database migrations |
| `backend/tests/` | Backend tests |
| `frontend/src/` | React screens; `api.ts` makes all backend calls |
| `frontend/tests/` | Frontend tests |
| `scripts/db/` | One-time database check and creation scripts |
| `docs/` | Specification, requirements and decisions |

## Ports

| Part | Address |
|---|---|
| Backend API | <http://127.0.0.1:8020> (health check: `/api/health`) |
| Frontend | <http://127.0.0.1:3020> |

## First-time setup (Windows PowerShell)

Needs Python 3.11 and Node 22 (through fnm). Packages are installed inside this folder only.
Run from the module folder.

```powershell
py -3.11 -m venv backend\.venv
```

```powershell
backend\.venv\Scripts\python.exe -m pip install -e "backend[dev]"
```

```powershell
fnm exec --using=22 -- cmd /c "npm --prefix frontend ci"
```

The app starts without a `.env` file and then reports that the database is not set up.

## Database setup (once)

Needs PostgreSQL 13 or later (built with 16). Run from the module folder. Each `psql` command
asks for the `postgres` administrator password. Never share passwords or put them in a
committed file.

1. Check that the names are free. This changes nothing. Every `already_exists` must be `f`.

```powershell
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -h localhost -p 5432 -U postgres -d postgres -f scripts\db\01_check_names.sql
```

2. Create the two roles and two databases. It stops without changes if a name exists.

```powershell
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -h localhost -p 5432 -U postgres -d postgres -f scripts\db\02_create.sql
```

3. Set a different password for each role, using letters and numbers only. Typing is hidden.

```powershell
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -h localhost -p 5432 -U postgres -d postgres -c "\password oak_receivables_owner"
```

```powershell
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -h localhost -p 5432 -U postgres -d postgres -c "\password oak_receivables_app"
```

4. Create your settings file, then replace `CHANGE_ME_OWNER` and `CHANGE_ME_APP` in it with
   those passwords and save.

```powershell
if (-not (Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
```

```powershell
notepad backend\.env
```

5. Run the tests. They create the tables in the **test** database. None should be skipped.

```powershell
backend\.venv\Scripts\python.exe -m pytest backend -c backend\pyproject.toml -rs
```

6. After the tests pass, create the tables in the main database.

```powershell
backend\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
```

After updating the code, bring an existing database up to date (see step 6 above):

```powershell
backend\.venv\Scripts\python.exe -m alembic -c backend\alembic.ini upgrade head
```

## Use the screens

Start both parts (see Run) and open <http://127.0.0.1:3020>. Create or open an engagement, enter
book balances, download the template, and upload the filled file. Under **Saved data** on the engagement screen are **View bills**, **Customer
summary**, **Operational ageing**, **Schedule III ageing**, **Exceptions**, **Total
checks**, **Confirmations**, **Procedure cards** and **Working paper**.

**AI draft (optional, paid):** add your own Claude API key as `OAK_ANTHROPIC_API_KEY` in
`backend\.env` and restart the backend. Never share the key. Without it the conclusion is
typed by hand.

## Try the upload (API)

Start both parts (see Run), then open <http://127.0.0.1:8020/docs>. For each request press
**Try it out**, fill it in and press **Execute**.

1. `POST /api/engagements`: create an engagement; copy the `id` from the answer.
2. `GET /api/upload-template`: download the blank template and fill it in.
3. `POST /api/engagements/{engagement_id}/uploads`: choose your file.
4. `GET /api/engagements/{engagement_id}/bills`: see the saved bills.
5. `PUT /api/engagements/{engagement_id}/periods/{kind}/book-balance`: enter a book balance
   as text, for example `"174450.85"`.

6. `GET /api/engagements/{engagement_id}/party-summary`: see each customer's totals. To see
   the bills behind one, use step 4 with that `party_code` and year.

7. `GET .../operational-ageing`, `.../statutory-ageing`, `.../exceptions` and `.../checks` under
   `/api/engagements/{engagement_id}`: the provisional ageing, flags and checks.
8. `GET` or `PUT .../settings`: operational day limits and the book-balance allowed difference.

Download a fresh template: files made from the earlier template are refused.

An engagement accepts one successful upload. The app cannot delete data.

## Run

Use two terminals. Backend:

```powershell
backend\.venv\Scripts\python.exe -m uvicorn oak_receivables.main:create_app --factory --reload --port 8020
```

Frontend:

```powershell
fnm exec --using=22 -- cmd /c "npm --prefix frontend run dev"
```

Then open <http://127.0.0.1:3020>. Press Ctrl+C in each terminal to stop.

## Tests and checks

From `backend\`:

| Task | Command |
|---|---|
| Tests (database tests are skipped without the test addresses in `.env`) | `.venv\Scripts\python.exe -m pytest -rs` |
| Lint | `.venv\Scripts\python.exe -m ruff check .` |
| Format check | `.venv\Scripts\python.exe -m ruff format --check .` |
| Type check | `.venv\Scripts\python.exe -m mypy` |

From `frontend\`:

| Task | Command |
|---|---|
| Tests | `fnm exec --using=22 -- cmd /c "npm test"` |
| Type check | `fnm exec --using=22 -- cmd /c "npm run typecheck"` |
| Production build | `fnm exec --using=22 -- cmd /c "npm run build"` |

## Client data and secrets

Never commit client data, passwords, keys or `.env` files. `.gitignore` excludes common
data and secret files, but it cannot catch everything: check `git status` before each commit.
Test data must be made up or fully anonymised.
