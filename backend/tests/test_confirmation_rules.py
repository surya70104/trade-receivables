"""The SA 505 rules on their own, without a database."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, get_args

import pytest
from hypothesis import given
from hypothesis import strategies as st

from oak_receivables.services import confirmation_rules as rules
from oak_receivables.services.confirmation_rules import Action, State, Status, Step, evaluate

BOOK = Decimal("40000.00")
SENT = Step("sent", reply_necessary=False)
NECESSARY = Step("sent", reply_necessary=True)
NO_REPLY = Step("no_reply")


def reply(amount: str = "40000.00", *, direct: bool = True) -> Step:
    return Step("reply", amount=Decimal(amount), direct=direct)


def did(action: Action, outcome: str) -> Step:
    return Step(action, outcome=outcome)


def after(*steps: Step) -> State:
    return evaluate(BOOK, steps)


def test_a_chosen_customer_has_not_been_asked_yet() -> None:
    state = after()

    assert (state.status, state.needs_work, state.alerts) == ("selected", True, ())
    assert state.allowed == ("sent", "refused", "withdrawn")


def test_a_matching_reply_agrees_and_needs_nothing_more() -> None:
    state = after(SENT, reply())

    assert (state.status, state.difference, state.needs_work) == ("agrees", Decimal("0"), False)


def test_any_difference_even_one_paisa_is_investigated_not_assumed_wrong() -> None:
    state = after(SENT, reply("39999.99"))

    assert (state.status, state.difference) == ("difference", Decimal("-0.01"))
    assert state.alerts == (rules.DIFFERENCE,)
    explained = after(SENT, reply("35000.00"), did("investigated", "not_misstatement"))
    assert (explained.status, explained.needs_work) == ("difference_explained", False)
    wrong = after(SENT, reply("35000.00"), did("investigated", "misstatement"))
    assert (wrong.status, wrong.needs_work) == ("misstatement", True)


def test_no_reply_calls_for_other_procedures() -> None:
    waiting = after(SENT, NO_REPLY)

    assert (waiting.status, waiting.alerts) == ("no_response", (rules.NON_RESPONSE,))
    assert "alternative" in waiting.allowed
    done = after(SENT, NO_REPLY, did("alternative", "sufficient"))
    assert (done.status, done.needs_work) == ("alternative_done", False)
    short = after(SENT, NO_REPLY, did("alternative", "not_sufficient"))
    assert (short.status, short.alerts) == ("alternative_insufficient", (rules.MORE_EVIDENCE,))


def test_when_a_reply_is_necessary_other_procedures_do_not_replace_it() -> None:
    state = after(NECESSARY, NO_REPLY, did("alternative", "sufficient"))

    assert state.status == "alternative_done"
    assert state.alerts == (rules.NECESSARY_NOT_OBTAINED,)
    assert state.needs_work
    # A reply that arrives later removes the problem.
    late = after(NECESSARY, NO_REPLY, did("alternative", "sufficient"), reply())
    assert (late.status, late.alerts) == ("agrees", ())


def test_a_reply_that_did_not_come_straight_to_the_auditor_is_checked_first() -> None:
    state = after(SENT, reply(direct=False))

    assert (state.status, state.alerts) == ("check_reply", (rules.DOUBT,))
    assert after(SENT, reply(direct=False), did("reliability", "reliable")).status == "agrees"
    other = after(SENT, reply("1.00", direct=False), did("reliability", "reliable"))
    assert other.status == "difference"


def test_an_unreliable_reply_is_not_relied_on() -> None:
    state = after(NECESSARY, reply(), did("reliability", "unreliable"))

    assert state.status == "unreliable"
    assert state.alerts == (rules.UNRELIABLE, rules.NECESSARY_NOT_OBTAINED)
    standing_in = after(
        NECESSARY, reply(), did("reliability", "unreliable"), did("alternative", "sufficient")
    )
    assert standing_in.alerts == (rules.NECESSARY_NOT_OBTAINED,)


def test_finding_a_reply_reliable_keeps_what_was_concluded_about_it() -> None:
    reliable = did("reliability", "reliable")
    explained = (SENT, reply("35000.00"), did("investigated", "not_misstatement"))

    assert after(*explained, reliable).status == "difference_explained"
    wrong = (SENT, reply("35000.00"), did("investigated", "misstatement"))
    assert after(*wrong, reliable).status == "misstatement"
    # A reply first doubted and then found reliable is compared again.
    doubted = after(SENT, reply("35000.00"), did("reliability", "unreliable"), reliable)
    assert doubted.status == "difference"


def test_a_reasonable_refusal_needs_other_procedures() -> None:
    refused = Step("refused", outcome="reasonable", reply_necessary=False)

    state = after(refused)

    assert (state.status, state.alerts) == ("refused", (rules.REFUSAL_RISK,))
    assert state.allowed == ("alternative", "sent")
    done = after(refused, did("alternative", "sufficient"))
    assert (done.alerts, done.needs_work) == ((), False)
    # No reply can be recorded while no request has gone.
    assert "reply" not in done.allowed


def test_an_unreasonable_or_unresolved_refusal_goes_to_those_charged_with_governance() -> None:
    unreasonable = Step("refused", outcome="unreasonable", reply_necessary=False)
    reasonable = Step("refused", outcome="reasonable", reply_necessary=False)

    for state in (
        after(unreasonable),
        after(unreasonable, did("alternative", "sufficient")),
        after(reasonable, did("alternative", "not_sufficient")),
    ):
        assert state.alerts == (rules.REFUSAL,)
        assert state.needs_work
    # If a request is sent after all, the refusal no longer stands.
    assert after(unreasonable, SENT).alerts == (rules.AWAITING,)


def test_a_customer_taken_off_the_list_can_come_back() -> None:
    gone = after(Step("withdrawn"))

    assert (gone.status, gone.needs_work) == ("withdrawn", False)
    assert after(Step("withdrawn"), SENT).status == "waiting"


def test_a_follow_up_is_waiting_again() -> None:
    assert after(SENT, NO_REPLY, Step("follow_up")).status == "waiting"


FOLLOW_UP = Step("follow_up")
NEGATIVE = Step("sent", reply_necessary=False, request_type="negative")
UNDELIVERED = Step("undelivered")
SUFFICIENT = did("alternative", "sufficient")


@pytest.mark.parametrize(
    "steps",
    [
        (SENT,),
        (SENT, FOLLOW_UP),
        (SENT, NO_REPLY, FOLLOW_UP),
        (SENT, NO_REPLY, FOLLOW_UP, NO_REPLY),
        (SENT, NO_REPLY, did("alternative", "not_sufficient")),
        (SENT, FOLLOW_UP, reply(direct=False)),
        (SENT, FOLLOW_UP, reply(direct=False), did("reliability", "unreliable")),
        # A reply that later proves unreliable does not end the earlier non-response.
        (SENT, NO_REPLY, reply(), did("reliability", "unreliable")),
        (SENT, UNDELIVERED, SENT),
        # A negative request afterwards cannot stand in for the unanswered positive one.
        (SENT, UNDELIVERED, NEGATIVE),
        (SENT, UNDELIVERED, NEGATIVE, NO_REPLY),
        (NEGATIVE, UNDELIVERED),
    ],
)
def test_a_non_response_stays_open_until_it_is_dealt_with(steps: tuple[Step, ...]) -> None:
    assert after(*steps).unanswered


@pytest.mark.parametrize(
    "steps",
    [
        (),
        (SENT, reply()),
        (SENT, FOLLOW_UP, reply()),
        (NEGATIVE,),
        (SENT, NO_REPLY, SUFFICIENT),
        (SENT, FOLLOW_UP, NO_REPLY, SUFFICIENT),
        (SENT, FOLLOW_UP, reply(direct=False), did("reliability", "reliable")),
        (SENT, NO_REPLY, reply(), did("reliability", "unreliable"), did("reliability", "reliable")),
        (NEGATIVE, NO_REPLY),
        (NEGATIVE, FOLLOW_UP, NO_REPLY),
        (NEGATIVE, UNDELIVERED, NEGATIVE, NO_REPLY),
        (Step("withdrawn"),),
    ],
)
def test_nothing_is_left_open_once_it_is_dealt_with(steps: tuple[Step, ...]) -> None:
    assert not after(*steps).unanswered


def test_an_awaited_reply_says_that_sign_off_is_blocked() -> None:
    assert after(SENT).alerts == (rules.AWAITING,)
    assert after(SENT, FOLLOW_UP).alerts == (rules.AWAITING,)
    assert after(NEGATIVE).alerts == ()
    assert after(NEGATIVE, FOLLOW_UP).alerts == ()


@pytest.mark.parametrize(
    "steps",
    [
        (NECESSARY,),
        (NECESSARY, NO_REPLY, SUFFICIENT),
        (NECESSARY, reply(direct=False)),
        (NECESSARY, reply(), did("reliability", "unreliable")),
        (Step("refused", outcome="reasonable", reply_necessary=True), SUFFICIENT),
        (NECESSARY, UNDELIVERED, NEGATIVE, NO_REPLY),
    ],
)
def test_a_necessary_reply_is_missing_until_a_usable_one_arrives(steps: tuple[Step, ...]) -> None:
    assert after(*steps).necessary_reply_missing
    assert not after(*steps, reply()).necessary_reply_missing


def test_every_status_and_action_is_covered_by_the_rules() -> None:
    assert set(rules.ALLOWED) == set(get_args(Status))
    used = {action for actions in rules.ALLOWED.values() for action in actions}
    assert used == set(get_args(Action))


@given(st.data())
def test_any_allowed_path_stays_consistent(data: Any) -> None:
    steps: list[Step] = []
    for _ in range(data.draw(st.integers(0, 12))):
        action = data.draw(st.sampled_from(after(*steps).allowed))
        outcomes = rules.OUTCOMES.get(action)
        steps.append(
            Step(
                action,
                outcome=data.draw(st.sampled_from(outcomes)) if outcomes else None,
                amount=data.draw(st.sampled_from([BOOK, Decimal("1.00")]))
                if action == "reply"
                else None,
                direct=data.draw(st.booleans()) if action == "reply" else None,
                reply_necessary=data.draw(st.booleans())
                if action in rules.ASKS_NECESSARY
                else None,
            )
        )

    state = after(*steps)

    assert state.allowed
    if state.status == "agrees":
        assert state.replied_amount == BOOK
    if state.status in ("difference", "difference_explained", "misstatement"):
        assert state.replied_amount not in (None, BOOK)
    if not state.needs_work:
        assert state.status in rules.FINISHED and not state.alerts
