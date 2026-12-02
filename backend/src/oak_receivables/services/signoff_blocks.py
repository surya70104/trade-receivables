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
}
UNANSWERED = (
    "there is still no usable reply and no other audit procedure that gave enough evidence; "
    "waiting or a follow-up is not evidence (SA 505 paragraph 12)"
)
# A necessary reply is missing, or other procedures did not give enough evidence: the
# effect on the audit report has to be written down (DEC-42).
SA705_NEEDED = (
    "a reply marked necessary is missing, or other procedures did not give enough evidence: "
    "write the SA 705 audit report impact (SA 505 paragraphs 13 and 16)"
)
NOT_RECONCILED = (
    "The bills do not reconcile to the book balance for the {year}. A recorded reason does "
    "not lift this: the figures must agree within the allowed difference."
)


def blockers(content: dict[str, Any]) -> list[str]:
    found: list[str] = []
    if not any(content["register"].values()):
        found.append(NO_BILLS)
    if content["conclusion"] is None:
        found.append(NO_CONCLUSION)
    # .get: a copy signed before these existed lists none of them.
    for other in content["exceptions"].get("other", []):
        if other["code"] == "E09":
            year = "current year" if other["period"] == "current" else "previous year"
            found.append(NOT_RECONCILED.format(year=year))
    for customer in content.get("confirmations", {}).get("customers", []):
        confirmation = customer["confirmation"]
        reason = CONFIRMATION_BLOCKS.get(confirmation["status"])
        # Once other procedures were not enough, the SA 705 impact is what is needed; it
        # is asked for below, so the plain no-reply block does not also stand.
        weak = confirmation["status"] == "alternative_insufficient"
        if reason is None and confirmation.get("unanswered") and not weak:
            reason = UNANSWERED
        if reason:
            found.append(f"Confirmation {customer['party_code']}: {reason}.")
    needs_705 = [
        customer["party_code"]
        for customer in content.get("confirmations", {}).get("customers", [])
        if customer["confirmation"].get("necessary_reply_missing")
        or customer["confirmation"]["status"] == "alternative_insufficient"
    ]
    if needs_705 and not content.get("sa705_impact"):
        found.append(f"Confirmation {', '.join(needs_705)}: {SA705_NEEDED}.")
    return found
