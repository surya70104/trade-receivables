"""What a reviewer should look at first, gathered from the paper (DEC-39, lens six). It lists
what the app can see. It is not a complete list of significant matters or judgments: those are
the auditor's, and are typed in the conclusion section."""

from __future__ import annotations

from typing import Any

# Where a confirmation stands -> why a reviewer should look at it.
CONFIRMATION_MATTERS: dict[str, str] = {
    "misstatement": "a misstatement is recorded",
    "difference": "a different amount is not investigated",
    "difference_explained": "a different amount was judged not to be a misstatement",
    "unreliable": "a reply was judged not reliable",
    "check_reply": "doubt about a reply is not resolved",
    "refused": "management refused the request",
    "alternative_done": "other procedures were judged enough instead of a reply",
    "alternative_insufficient": "other procedures did not give enough evidence",
    "no_response": "there is no reply",
    "undelivered": "the request came back undelivered",
}
YEAR = {"current": "Current year", "prior": "Previous year"}


def review_attention(content: dict[str, Any]) -> list[str]:
    found: list[str] = []
    for year in content["tie_out"]["years"]:
        for check in year["checks"]:
            if check["result"] == "failed":
                found.append(f"{YEAR[year['kind']]}: total check {check['code']} failed.")
    for other in content["exceptions"]["other"]:
        if other["code"] == "E09" and other["explained"]:
            found.append(
                f"{YEAR[other['period']]}: the book difference rests on the reason recorded."
            )
    for customer in content["confirmations"]["customers"]:
        confirmation = customer["confirmation"]
        why = CONFIRMATION_MATTERS.get(confirmation["status"])
        if why:
            found.append(f"Confirmation {customer['party_code']}: {why}.")
        if confirmation.get("necessary_reply_missing"):
            found.append(
                f"Confirmation {customer['party_code']}: a reply marked necessary is missing."
            )
    for card in content["procedures"]:
        current = card["current"]
        if not current["withdrawn"] and current["outcome"] == "exception":
            found.append(f"Procedure card {card['number']} records an exception.")
    follow_up = sum(
        1
        for flag in content["exceptions"]["items"]
        if flag["response"] and flag["response"]["status"] == "follow_up"
    )
    if follow_up:
        found.append(f"Warnings about bills marked follow-up needed: {follow_up}.")
    return found
