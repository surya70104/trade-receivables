"""Where one SA 505 confirmation stands, worked out from its entries (stage 6, DEC-27).

Pure rules: no database. Paragraph numbers refer to ICAI SA 505, External Confirmations.
The standard says what the auditor has to do. It does NOT name statuses or screen steps:
those are design choices of this module (proposal P-09) and are PROVISIONAL until a CA
confirms them.

A positive request asks for a reply in every case; a negative one only if the customer
disagrees. No answer to a negative request is never agreement: it is shown as no
disagreement received (paragraph A23)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

Action = Literal[
    "sent",
    "follow_up",
    "reply",
    "reliability",
    "no_reply",
    "investigated",
    "alternative",
    "refused",
    "withdrawn",
    "undelivered",
]

RequestType = Literal["positive", "negative"]

Status = Literal[
    "selected",
    "withdrawn",
    "waiting",
    "no_response",
    "check_reply",
    "agrees",
    "difference",
    "difference_explained",
    "misstatement",
    "unreliable",
    "refused",
    "alternative_done",
    "alternative_insufficient",
    "undelivered",
    "no_disagreement",
]

# The four conditions of paragraph 15, (a) to (d), for a negative request that is the
# only substantive procedure.
NEGATIVE_CONDITIONS: tuple[str, ...] = (
    "low_risk_and_controls",
    "many_small_similar",
    "low_exception_rate",
    "no_reason_to_disregard",
)

# The answers each action asks for. Actions that are not listed take none.
OUTCOMES: dict[str, tuple[str, ...]] = {
    "reliability": ("reliable", "unreliable"),
    "investigated": ("not_misstatement", "misstatement"),
    "alternative": ("sufficient", "not_sufficient"),
    "refused": ("reasonable", "unreasonable"),
}
# Sending a request (paragraph 7(d) includes follow-ups): the auditor confirms control.
SENDING: tuple[str, ...] = ("sent", "follow_up")
# Here the auditor says whether a positive reply is necessary (paragraph 13).
ASKS_NECESSARY: tuple[str, ...] = ("sent", "refused")

ALLOWED: dict[Status, tuple[Action, ...]] = {
    "selected": ("sent", "refused", "withdrawn"),
    "withdrawn": ("sent", "refused"),
    "waiting": ("reply", "follow_up", "no_reply", "undelivered"),
    "no_response": ("alternative", "reply", "follow_up", "undelivered"),
    "undelivered": ("alternative", "sent", "reply"),
    "no_disagreement": ("reply", "alternative", "undelivered"),
    "check_reply": ("reliability", "reply"),
    "agrees": ("reply", "reliability"),
    "difference": ("investigated", "reliability", "reply"),
    "difference_explained": ("investigated", "reliability", "reply"),
    "misstatement": ("investigated", "reliability", "reply"),
    "unreliable": ("alternative", "reply", "reliability"),
    "refused": ("alternative", "sent"),
    "alternative_done": ("alternative", "reply"),
    "alternative_insufficient": ("alternative", "reply"),
}
# After management refuses, a reply cannot arrive unless a request is then sent.
AFTER_REFUSAL: tuple[Action, ...] = ("alternative", "sent")

FINISHED: tuple[Status, ...] = (
    "withdrawn",
    "agrees",
    "difference_explained",
    "alternative_done",
    "no_disagreement",
)

NECESSARY_NOT_OBTAINED = (
    "You marked a positive reply as necessary and a usable one has not been obtained. Other "
    "procedures will not give the evidence required: determine the effect on the audit and "
    "the opinion under SA 705 (SA 505 paragraph 13)."
)
REFUSAL = (
    "Management's refusal is unreasonable, or the other procedures did not give enough "
    "evidence: communicate with those charged with governance, and determine the effect on "
    "the audit and the opinion (SA 505 paragraph 9)."
)
REFUSAL_RISK = (
    "Management refused: consider the effect on the assessed risks, including fraud, and on "
    "other audit procedures (SA 505 paragraph 8)."
)
NON_RESPONSE = "No reply: perform other audit procedures to get evidence (SA 505 paragraph 12)."
UNDELIVERED = (
    "Returned undelivered: this counts as a non-response. Perform other audit procedures "
    "(SA 505 paragraphs 6(d) and 12)."
)
AWAITING = (
    "No usable reply yet, so sign-off is blocked. A follow-up is not evidence. If no reply comes, "
    "record that, then the other procedures (SA 505 paragraph 12)."
)
DOUBT = "Get more evidence to resolve the doubt about this reply (SA 505 paragraph 10)."
UNRELIABLE = (
    "The reply is not reliable: consider the effect on the assessed risks, including fraud, "
    "and on other audit procedures (SA 505 paragraph 11)."
)
DIFFERENCE = (
    "The reply differs from the books: investigate whether this shows a misstatement "
    "(SA 505 paragraph 14). Not every difference is one."
)
MISSTATEMENT = (
    "A misstatement was recorded: evaluate it, including whether it indicates fraud "
    "(SA 505 paragraph A21, SA 240)."
)
MORE_EVIDENCE = (
    "The other procedures did not give enough evidence: more is needed (SA 505 "
    "paragraphs 12 and 16)."
)


@dataclass(frozen=True)
class Step:
    """One recorded entry, as far as the rules need it."""

    action: Action
    outcome: str | None = None
    amount: Decimal | None = None
    direct: bool | None = None
    reply_necessary: bool | None = None
    # On a sent request; None means positive.
    request_type: str | None = None


@dataclass(frozen=True)
class State:
    status: Status
    allowed: tuple[Action, ...]
    reply_necessary: bool | None
    # The latest amount the customer gave, and it minus the amount in the books.
    replied_amount: Decimal | None
    difference: Decimal | None
    alerts: tuple[str, ...]
    # The type of the latest request sent.
    request_type: RequestType | None = None
    # These two stop sign-off (DEC-33, DEC-34). A positive request has no usable reply, or a
    # negative one came back, and nothing has since dealt with it.
    unanswered: bool = False
    # A reply the auditor marked as necessary has not been obtained (paragraph 13).
    necessary_reply_missing: bool = False

    @property
    def needs_work(self) -> bool:
        return self.status not in FINISHED or bool(self.alerts)


def evaluate(book_amount: Decimal, steps: Sequence[Step]) -> State:
    """Replay the entries in the order they were recorded."""
    status: Status = "selected"
    necessary: bool | None = None
    replied: Decimal | None = None
    # Why no usable reply is relied on: what other procedures are standing in for.
    refused: str | None = None  # "reasonable" or "unreasonable" while a refusal stands
    usable_reply = False
    alternative: str | None = None
    request: RequestType | None = None
    # The type of request still without what it needs, if any.
    open_response: RequestType | None = None
    # What the latest usable reply dealt with; it comes back if that reply proves unreliable.
    answered: RequestType | None = None

    def compared() -> Status:
        return "agrees" if replied == book_amount else "difference"

    for step in steps:
        negative_request = step.action == "sent" and step.request_type == "negative"
        # Sending a negative request cannot take back that a positive reply is necessary.
        if step.reply_necessary is not None and not (negative_request and necessary):
            necessary = step.reply_necessary
        if step.action == "sent":
            status, refused, alternative = "waiting", None, None
            request = "negative" if step.request_type == "negative" else "positive"
            # A negative request sent again repairs only a negative one that came back.
            if request == "negative" and open_response == "negative":
                open_response = None
        elif step.action == "follow_up":
            status = "waiting"
            if request != "negative":
                open_response = "positive"
        elif step.action == "reply":
            replied, alternative = step.amount, None
            usable_reply = bool(step.direct)
            # A reply that did not come straight to the auditor raises doubt (A11).
            status = compared() if step.direct else "check_reply"
            if usable_reply:
                answered, open_response = open_response or answered, None
        elif step.action == "reliability":
            usable_reply = step.outcome == "reliable"
            if not usable_reply:
                status = "unreliable"
                open_response = open_response or answered
            else:
                answered, open_response = open_response or answered, None
                if status in ("check_reply", "unreliable"):
                    status = compared()
            # Otherwise the reply was already in use, so what was concluded about it stays.
        elif step.action == "no_reply":
            # Silence after a negative request confirms nothing.
            status = "no_disagreement" if request == "negative" else "no_response"
            if request != "negative":
                open_response = "positive"
        elif step.action == "undelivered":
            status = "undelivered"
            open_response = open_response or request or "positive"
        elif step.action == "investigated":
            status = "misstatement" if step.outcome == "misstatement" else "difference_explained"
        elif step.action == "alternative":
            alternative = step.outcome
            status = (
                "alternative_done" if step.outcome == "sufficient" else "alternative_insufficient"
            )
            if step.outcome == "sufficient":
                open_response = answered = None
        elif step.action == "refused":
            status, refused, alternative = "refused", step.outcome, None
        elif step.action == "withdrawn":
            status = "withdrawn"

    allowed = ALLOWED[status]
    if refused is not None:
        allowed = AFTER_REFUSAL

    alerts: list[str] = []
    if refused is not None:
        if refused == "unreasonable" or alternative == "not_sufficient":
            alerts.append(REFUSAL)
        elif status == "refused":
            alerts.append(REFUSAL_RISK)
    elif status == "no_response":
        alerts.append(NON_RESPONSE)
    elif status == "undelivered":
        alerts.append(UNDELIVERED)
    elif status == "alternative_insufficient":
        alerts.append(MORE_EVIDENCE)
    # A positive request asks for a reply, so one is awaited from the moment it goes.
    awaiting = status == "waiting" and request != "negative"
    if awaiting:
        alerts.append(AWAITING)
    if status == "check_reply":
        alerts.append(DOUBT)
    elif status == "unreliable":
        alerts.append(UNRELIABLE)
    elif status == "difference":
        alerts.append(DIFFERENCE)
    elif status == "misstatement":
        alerts.append(MISSTATEMENT)
    without_reply = status in (
        "no_response",
        "unreliable",
        "refused",
        "alternative_done",
        "alternative_insufficient",
        "undelivered",
    )
    if necessary and without_reply and not usable_reply:
        alerts.append(NECESSARY_NOT_OBTAINED)

    return State(
        status=status,
        allowed=allowed,
        reply_necessary=necessary,
        replied_amount=replied,
        difference=None if replied is None else replied - book_amount,
        alerts=tuple(alerts),
        request_type=request,
        unanswered=(awaiting or open_response is not None) and status != "withdrawn",
        necessary_reply_missing=bool(necessary) and not usable_reply and status != "withdrawn",
    )
