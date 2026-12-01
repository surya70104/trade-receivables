"""What stops the preparer signing, and the reviewer approving (stage A6, DEC-31).

Only blocks with a clear basis are here. SA 505 states each confirmation one as something the
auditor "shall" do, and it has not been recorded; the book one follows the owner's instruction
to record reasons for differences. Everything else the paper shows as unfinished is a pending
matter: it needs a written evaluation but does not block, because no approved rule says it
must. DEC-35: a reply found unreliable blocks. DEC-34: a positive request still awaiting a
reply blocks. DEC-33 adds: a follow-up
does not end a non-response, other procedures that were not
enough block, and a necessary reply that was not obtained blocks. The app has no step for
deciding the effect on the audit opinion under SA 705. PROVISIONAL."""

from __future__ import annotations

from typing import Any

NO_BILLS = "No bills have been uploaded."
NO_CONCLUSION = "No conclusion has been saved."

# Where a confirmation stands -> what is still required.
CONFIRMATION_BLOCKS: dict[str, str] = {
    "check_reply": "doubt about the reply is not resolved (SA 505 paragraph 10)",
    "unreliable": (
        "the reply is not reliable and no other audit procedure that gave enough evidence is "
        "recorded (SA 505 paragraphs 11 and 12)"
    ),
    "no_response": (
        "there is no reply and no other audit procedure is recorded (SA 505 paragraph 12)"
    ),
    "undelivered": (
        "the request came back undelivered and no other audit procedure is recorded (SA 505 "
        "paragraphs 6(d) and 12)"
    ),
    "difference": "the different amount is not investigated (SA 505 paragraph 14)",
    "refused": (
        "management refused and no alternative audit procedure is recorded (SA 505 paragraph 8(c))"
    ),
    "alternative_insufficient": (
        "the other audit procedures did not give enough evidence (SA 505 paragraphs 12 and 16)"
    ),
}
UNANSWERED = (
    "there is still no usable reply and no other audit procedure that gave enough evidence; "
    "waiting or a follow-up is not evidence (SA 505 paragraph 12)"
)
NECESSARY_MISSING = (
    "a reply you marked as necessary has not been obtained, and other procedures cannot "
    "replace it; determine the effect on the audit and the opinion under SA 705 (SA 505 "
    "paragraph 13)"
)


def blockers(content: dict[str, Any]) -> list[str]:
    found: list[str] = []
    if not any(content["register"].values()):
        found.append(NO_BILLS)
    if content["conclusion"] is None:
        found.append(NO_CONCLUSION)
    # .get: a copy signed before these existed lists none of them.
    for other in content["exceptions"].get("other", []):
        if other["code"] == "E09" and not other["explained"]:
            year = "current year" if other["period"] == "current" else "previous year"
            found.append(
                f"The bills differ from the book balance for the {year} and no reason is recorded."
            )
    for customer in content.get("confirmations", {}).get("customers", []):
        confirmation = customer["confirmation"]
        reason = CONFIRMATION_BLOCKS.get(confirmation["status"])
        if reason is None and confirmation.get("unanswered"):
            reason = UNANSWERED
        reasons = [reason] if reason else []
        if confirmation.get("necessary_reply_missing"):
            reasons.append(NECESSARY_MISSING)
        found.extend(f"Confirmation {customer['party_code']}: {r}." for r in reasons)
    return found
