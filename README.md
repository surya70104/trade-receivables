# OAK Audit: Trade Receivables

An audit module for checking and documenting trade receivables: ageing, party summary,
exceptions, SA 505 confirmations and a signed working paper.

**Status:** Stage 2 (project setup). The backend and frontend run and connect. There are no
audit features and no database yet.

## Documents

| File | Contents |
|---|---|
| [docs/SPECIFICATION.md](docs/SPECIFICATION.md) | Purpose, requirement source, scope, stack, plan and completion criteria |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | Every requirement, standard-based rule, design proposal and open question, with status |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Numbered decisions |

## Layout

| Folder | Contents |
|---|---|
| `backend/src/oak_receivables/` | FastAPI app: `api` (routes), `schemas` (request and response shapes), `models` (tables, from Stage 3), `services` (rules and calculations, from Stage 4) |
| `backend/alembic/` | Database migrations (none yet) |
| `backend/tests/` | Backend tests |
| `frontend/src/` | React screens; `api.ts` makes all backend calls |
| `frontend/tests/` | Frontend tests |
| `scripts/` | Setup and helper scripts (none yet) |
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

No `.env` file is needed yet.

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
| Tests | `.venv\Scripts\python.exe -m pytest` |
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
