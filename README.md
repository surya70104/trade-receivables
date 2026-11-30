# OAK Audit: Trade Receivables

An audit module for checking and documenting trade receivables: ageing, party summary,
exceptions, SA 505 confirmations and a signed working paper.

**Status:** Stage 1 (foundation). There is no application code yet.

## Documents

| File | Contents |
|---|---|
| [docs/SPECIFICATION.md](docs/SPECIFICATION.md) | Purpose, requirement source, scope, stack, plan and completion criteria |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | Every requirement, standard-based rule, design proposal and open question, with status |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Numbered decisions |

## Layout

| Folder | Contents |
|---|---|
| `backend/` | Python and FastAPI service (from Stage 2) |
| `frontend/` | React and TypeScript screens (from Stage 2) |
| `scripts/` | Setup and helper scripts |
| `docs/` | Specification, requirements and decisions |

## Client data and secrets

Never commit client data, passwords, keys or `.env` files. `.gitignore` excludes common
data and secret files, but it cannot catch everything: check `git status` before each commit.
Test data must be made up or fully anonymised.
