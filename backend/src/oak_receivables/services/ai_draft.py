"""An optional AI draft of the conclusion (requirement L-13; DEC-28).

OFF unless OAK_ANTHROPIC_API_KEY is set. What is sent is built by ``figures`` from a short,
fixed list: dates, totals, counts and the module's own fixed labels. It never includes the
client's name, the engagement reference, customer names or codes, bill numbers, notes, the
scope, file names or anyone's name.

The answer is saved as a draft marked as AI text. The auditor must read it, may edit it, and
is the one who signs. The AI decides and signs nothing."""

from __future__ import annotations

import json
from collections import Counter
from typing import Any

import anthropic

from oak_receivables.errors import AiUnavailable
from oak_receivables.schemas.paper import AiState

MODEL = "claude-opus-5-5"
MAX_TOKENS = 16_000
TIMEOUT_SECONDS = 120.0
MAX_DRAFT_CHARACTERS = 20_000

INSTRUCTIONS = """\
You draft the conclusion of an audit working paper on trade receivables (amounts customers \
owe). A human auditor will check, edit and sign it. You receive only totals and counts.

Rules:
- Use only the figures given. Do not invent facts, reasons, evidence or work done.
- Plain English, plain text without Markdown, at most 250 words. Amounts are in Indian rupees.
- Say clearly what is unfinished or does not agree, using the open items given.
- Do not give an audit opinion. Do not say that any standard or law has been complied with.
- Do not decide or suggest any loss allowance, provision, write-off or tax treatment.
- The audit rules behind these figures are test rules not confirmed by a chartered \
accountant; say so in one sentence.
- Where a judgment is needed, write that the auditor must decide it."""


def figures(content: dict[str, Any]) -> dict[str, Any]:
    """Exactly what may leave this computer. Each value is picked by name, so a new field in
    the paper is never sent unless it is added here."""

    def cell(value: dict[str, Any]) -> dict[str, Any]:
        return {"bills": value["bills"], "amount": value["amount"]}

    cards = [c for c in content["procedures"] if not c["current"]["withdrawn"]]
    flags = content["exceptions"]["items"]
    summary = content["confirmations"]["summary"]
    shares = [
        c["current"]["share_percent"]
        for c in content["ageing"]["top_customers"][:5]
        if c["current"]["share_percent"] is not None
    ]
    return {
        "years": [
            {
                "year": year["kind"],
                "reporting_date": year["reporting_date"],
                "bills": year["bills"],
                "checks": [
                    {
                        "check": check["title"],
                        "result": check["result"],
                        "difference": check["difference"],
                    }
                    for check in year["checks"]
                ],
                "book_comparison": {
                    key: year["book_comparison"][key]
                    for key in (
                        "book_balance",
                        "positive_bills",
                        "credit_bills",
                        "net_of_all_bills",
                        "positive_minus_book",
                    )
                },
            }
            for year in content["tie_out"]["years"]
        ],
        "age_from_bill_date": [
            {
                "year": year["kind"],
                "totals": {k: cell(v) for k, v in year["totals"].items()},
            }
            for year in content["ageing"]["operational"]["years"]
        ],
        "schedule_iii_totals": [
            {
                "year": year["kind"],
                "information_complete": year["information_complete"],
                "tables": {
                    table["key"]: {k: cell(v) for k, v in table["column_totals"].items()}
                    for table in year["tables"]
                },
                "credit_balances_outside_tables": cell(year["credit_balances_outside_tables"]),
            }
            for year in content["ageing"]["statutory"]["years"]
        ],
        "largest_customer_shares_percent": shares,
        "exception_flags": {
            "count_by_code": content["exceptions"]["counts"],
            "responses": dict(
                Counter(f["response"]["status"] if f["response"] else "none" for f in flags)
            ),
            # These are not counted as pending matters.
            "information_without_response": sum(
                1 for f in flags if not f["response"] and f["severity"] == "information"
            ),
        },
        "confirmations": {
            "customers": summary["customers"],
            "chosen": summary["chosen"],
            "needing_work": summary["needs_work"],
            "by_status": summary["by_status"],
            "chosen_percent_of_positive_balances": summary["chosen_percent"],
        },
        "procedure_cards_by_outcome": dict(Counter(c["current"]["outcome"] for c in cards)),
        "open_items": content["open_items"],
    }


def ai_state(api_key: str | None) -> AiState:
    return AiState(
        available=api_key is not None,
        model=MODEL,
        reason=None
        if api_key is not None
        else "The AI draft is off: no Claude API key is set. You can write the conclusion "
        "yourself.",
    )


def make_client(api_key: str) -> anthropic.Anthropic:
    # Only this key is used, never other credentials found on the computer.
    return anthropic.Anthropic(api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=1)


def request_draft(api_key: str, data: dict[str, Any]) -> tuple[str, str]:
    """Returns (draft, model that answered). The key never appears in an error message."""
    try:
        response = make_client(api_key).beta.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            thinking={"type": "adaptive"},
            output_config={"effort": "medium"},
            # If the model declines, the service may answer with another Claude model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=INSTRUCTIONS,
            messages=[{"role": "user", "content": json.dumps(data, sort_keys=True)}],
        )
    except anthropic.AuthenticationError:
        raise AiUnavailable("The Claude API key was not accepted.") from None
    except anthropic.PermissionDeniedError:
        raise AiUnavailable("This Claude API key is not allowed to make this request.") from None
    except anthropic.NotFoundError:
        raise AiUnavailable("The Claude model was not found for this account.") from None
    except anthropic.RateLimitError:
        raise AiUnavailable("The Claude API is limiting requests. Try again later.") from None
    except anthropic.APIStatusError as error:
        raise AiUnavailable(
            f"The Claude API refused the request (status {error.status_code}). Check the "
            "account's billing and try again later."
        ) from None
    except anthropic.APIConnectionError:
        raise AiUnavailable("The Claude API could not be reached.") from None
    # Check why it stopped before reading the answer.
    if response.stop_reason == "refusal":
        raise AiUnavailable("The AI declined to write this draft. Write it yourself.")
    if response.stop_reason != "end_turn":
        raise AiUnavailable("The AI did not finish the draft, so nothing was saved.")
    draft = "".join(block.text for block in response.content if block.type == "text").strip()
    draft = draft.replace("\x00", "")
    if not draft or len(draft) > MAX_DRAFT_CHARACTERS:
        raise AiUnavailable("The AI's answer could not be used, so nothing was saved.")
    return draft, response.model
