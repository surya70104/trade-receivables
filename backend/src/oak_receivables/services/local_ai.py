"""The AI draft of the conclusion, written on this computer by a local model (DEC-37).

The small local model got amounts and labels wrong when given figures, and in a second design
it said work was unfinished when nothing was. So:

* the app itself writes every figure and every pending matter, from the saved data;
* the model is given short statements with no numbers, and rewrites each as one sentence,
  in the same order;
* each sentence must be about its statement's subject, and must stay "fine" or "a problem"
  as given; numbers and forbidden claims are refused; if no attempt passes, nothing is saved.

These checks compare words, not meaning, and cannot prove the overview is right. The auditor
must read it, may edit it, and is the one who signs. The model runs on this computer only."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from oak_receivables.errors import AiUnavailable
from oak_receivables.services.paper_pdf import day, money

MODEL = "llama3.2:3b"
# Fixed on purpose: the address can only be this computer.
ADDRESS = "http://127.0.0.1:11434/api/chat"
TIMEOUT_SECONDS = 300.0
MAX_ANSWER_BYTES = 200_000
ATTEMPTS = 5
MAX_SENTENCE_WORDS = 40

INSTRUCTIONS = """\
You reword statements about an audit working paper on money that customers owe. You get one \
statement on each line. Write each statement again as one plain English sentence.

Rules:
- Give exactly as many lines as you were given, in the same order, one sentence on each line.
- Keep the meaning exactly. Keep every "not", "no" and "some". Add nothing.
- Do not write any number, amount, date or percentage.
- Write only the lines: no title, no numbering, no introduction and no closing remark."""

YEAR = {"current": "current year", "prior": "previous year"}
BOOK_CHECK = "gross book balance"
OUTCOME = {
    "no_exception": "no exception",
    "exception": "exception found",
    "not_completed": "not completed",
}


@dataclass(frozen=True)
class Point:
    """One statement for the model. Its sentence must name the subject, and must read as a
    problem if, and only if, the statement is one."""

    text: str
    subject: str
    problem: bool


def points(data: dict[str, Any]) -> list[Point]:
    """What the model is told: states only, no numbers. Pending matters are listed by the app
    itself, so the model is not asked to describe them."""
    found: list[Point] = []
    for year in data["years"]:
        name = YEAR[year["year"]]
        book = [c for c in year["checks"] if BOOK_CHECK in c["check"]]
        others = [c for c in year["checks"] if BOOK_CHECK not in c["check"]]
        # "Book balance", not "accounts": the model turned that into the customer's accounts.
        if any(c["result"] == "failed" for c in book):
            text, problem = f"For the {name}, the bills do not match the book balance.", True
        elif any(c["result"] == "passed" for c in book):
            text, problem = f"For the {name}, the bills match the book balance.", False
        else:
            text, problem = f"For the {name}, the bills are not compared with a book balance.", True
        found.append(Point(text, r"book balance|books", problem))
        if any(c["result"] == "failed" for c in others):
            found.append(
                Point(f"For the {name}, some other total checks failed.", r"checks?", True)
            )
    if any(not y["information_complete"] for y in data["schedule_iii_totals"]):
        found.append(
            Point(
                "Some information for the Schedule III ageing is missing or conflicting.",
                r"ageing|aging|schedule",
                True,
            )
        )
    responses = data["exception_flags"]["responses"]
    unanswered = responses.get("none", 0)
    if unanswered and unanswered == sum(responses.values()):
        found.append(Point("No warning about the bills has a response.", r"warnings?", True))
    elif unanswered:
        found.append(Point("Some warnings about bills have no response.", r"warnings?", True))
    elif responses:
        found.append(Point("All warnings about bills have a response.", r"warnings?", False))
    confirmations = data["confirmations"]
    if confirmations["chosen"] == 0:
        found.append(Point("No customer is chosen for confirmation.", r"confirm\w*", True))
    elif confirmations["needing_work"]:
        found.append(Point("Some customer confirmations still need work.", r"confirm\w*", True))
    else:
        found.append(
            Point(
                "The chosen customer confirmations are finished in the app.", r"confirm\w*", False
            )
        )
    cards = data["procedure_cards_by_outcome"]
    if not cards:
        found.append(Point("No audit test is recorded.", r"tests?", True))
    elif cards.get("exception") or cards.get("not_completed"):
        found.append(
            Point("Some audit tests found an exception or are not completed.", r"tests?", True)
        )
    return found


def misstatements(data: dict[str, Any]) -> int:
    return int(data["confirmations"]["by_status"].get("misstatement", 0))


def figure_lines(data: dict[str, Any]) -> list[str]:
    """Every figure in the draft, written by the app and never by the model."""
    lines: list[str] = []
    for year in data["years"]:
        name = YEAR[year["year"]].capitalize()
        book = year["book_comparison"]
        lines.append(f"{name}, year ended {day(year['reporting_date'])}: {year['bills']} bill(s).")
        lines.append(
            f"{name}: positive bills {money(book['positive_bills'])}; credit bills "
            f"{money(book['credit_bills'])}; all bills together "
            f"{money(book['net_of_all_bills'])}."
        )
        if book["book_balance"] is None:
            lines.append(f"{name}: no book balance is entered.")
        else:
            lines.append(
                f"{name}: book balance {money(book['book_balance'])}; positive bills minus "
                f"book balance {money(book['positive_minus_book'])}."
            )
        results = [c["result"] for c in year["checks"]]
        lines.append(
            f"{name} total checks: {results.count('passed')} passed, "
            f"{results.count('failed')} failed, {results.count('not_checked')} not checked."
        )
    shares = data["largest_customer_shares_percent"]
    if shares:
        listed = ", ".join(f"{share}%" for share in shares)
        lines.append(f"Largest customers' shares of positive balances: {listed}.")
    responses = data["exception_flags"]["responses"]
    unanswered = responses.get("none", 0)
    information = data["exception_flags"].get("information_without_response", 0)
    split = (
        f" ({unanswered - information} counted as pending; {information} for information only, "
        "not counted as pending)"
        if information
        else ""
    )
    lines.append(
        f"Warnings about bills: {sum(responses.values())}; with no response: {unanswered}{split}."
    )
    confirmations = data["confirmations"]
    lines.append(
        f"Confirmations: customers {confirmations['customers']}; chosen "
        f"{confirmations['chosen']}; still needing work {confirmations['needing_work']}."
    )
    misstated = misstatements(data)
    if misstated:
        lines.append(f"Confirmations with a recorded misstatement: {misstated}.")
    cards = data["procedure_cards_by_outcome"]
    listed = "; ".join(f"{OUTCOME.get(k, k)}: {v}" for k, v in sorted(cards.items()))
    lines.append(f"Audit test cards: {listed or 'none recorded'}.")
    lines += [f"Pending: {item}." for item in data["open_items"]]
    return lines


# Digits, money signs and number words. "One" is left out: it is also an ordinary word.
NUMBERS = re.compile(
    r"\d|₹|%|\b(rs|rupees?|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|"
    r"thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|lakhs?|crores?|"
    r"millions?|billions?|half|dozen|percent)\b",
    re.IGNORECASE,
)
# Claims the paper must never make through the model.
FORBIDDEN = re.compile(
    r"true and fair|\bopinion\b|compl(y|ies|ied|iance)\b|provision|write[- ]?offs?|written[- ]off|"
    r"loss allowance|free (of|from) (material )?misstatement|fairly (stated|presented)|"
    r"assurance|satisf|no (issues|problems|concerns)|nothing is pending|no pending|"
    r"all (the )?(matters|work) (is|are) (complete|done)",
    re.IGNORECASE,
)


# Words that make a sentence read as a problem, or as only partly true.
PROBLEM = re.compile(
    r"\bnot\b|\bno\b|\bnone\b|n't\b|missing|conflict|inconsistent|incomplete|incorrect|"
    r"unanswered|unaddressed|unresolved|unfinished|outstanding|pending|remain|still|fail|"
    r"differ|mismatch|discrepanc|disagree|\bneed|requir|exception|without|\black",
    re.IGNORECASE,
)
PARTLY = re.compile(r"\bsome\b|partly|partial|mostly|largely|except", re.IGNORECASE)
# Words the model adds that stretch a statement. "No audit test is ever recorded" was seen.
STRETCHED = re.compile(r"\b(ever|never|always)\b", re.IGNORECASE)
NOT_EVERY = re.compile(r"\bnot (all|every)\b", re.IGNORECASE)
EVERY = re.compile(r"\ball\b|\bevery\b|\bnone\b|\beach\b", re.IGNORECASE)


def sentences(answer: str) -> list[str]:
    # The model sometimes puts a list dash before a line; it is removed.
    lines = (re.sub(r"^\s*[-•]\s+", "", line).strip() for line in answer.split("\n"))
    return [line for line in lines if line]


def refusal(answer: str, told: list[Point]) -> str | None:
    """Why an answer cannot be used, or None. Passing does not prove it is right."""
    if NUMBERS.search(answer.replace("Schedule III", "Schedule")):
        return "it contained a number or an amount"
    if FORBIDDEN.search(answer):
        return "it made a claim the draft must not make"
    lines = sentences(answer)
    if len(lines) != len(told):
        return "it did not give one line for each statement"
    for line, point in zip(lines, told, strict=True):
        if re.search(r"[#*`:]|^[-•]", line) or len(line.split()) > MAX_SENTENCE_WORDS:
            return "a line was not one plain sentence"
        if len(re.findall(r"[.!?](\s|$)", line)) != 1 or not line.endswith("."):
            return "a line was not one plain sentence"
        if not re.search(rf"\b({point.subject})\b", line, re.IGNORECASE):
            return "a sentence was not about its statement"
        if bool(PROBLEM.search(line)) != point.problem:
            return "a sentence turned something fine into a problem, or the reverse"
        if STRETCHED.search(line):
            return "a sentence added to what the statement says"
        if point.text.startswith("No "):
            if re.search(r"\bfurther\b", line, re.IGNORECASE):
                return "a sentence added to what the statement says"
            if PARTLY.search(line) or NOT_EVERY.search(line):
                return "a sentence said only part where the statement says all"
        if point.text.startswith("Some ") or ", some " in point.text:
            if EVERY.search(line):
                return "a sentence said all where the statement says some"
        elif not point.problem and PARTLY.search(line):
            return "a sentence said only part where the statement says all"
    return None


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def ask(statements: str, seed: int) -> str:
    """One answer from the model on this computer. No proxy and no redirect is followed."""
    body = {
        "model": MODEL,
        "stream": False,
        "messages": [
            {"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": statements},
        ],
        # num_gpu 0: the owner chose to run the model on the processor only.
        "options": {
            "num_gpu": 0,
            "num_ctx": 4096,
            "num_predict": 300,
            "temperature": 0.2,
            "seed": seed,
        },
    }
    request = urllib.request.Request(  # noqa: S310 - a fixed address on this computer
        ADDRESS, json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"}
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as reply:
            answer = json.loads(reply.read(MAX_ANSWER_BYTES))
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise AiUnavailable(f"The local AI model {MODEL} is not installed.") from None
        raise AiUnavailable(f"The local AI refused the request (status {error.code}).") from None
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        raise AiUnavailable(
            "The local AI did not answer. Check that Ollama is running on this computer."
        ) from None
    except ValueError:
        raise AiUnavailable("The local AI's answer could not be read.") from None
    if not isinstance(answer, dict) or answer.get("done_reason") != "stop":
        raise AiUnavailable("The local AI did not finish the draft, so nothing was saved.")
    message = answer.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str):
        raise AiUnavailable("The local AI's answer could not be read.")
    return content.replace("\x00", "").strip()


def compose(overview: str, data: dict[str, Any]) -> str:
    figures = "\n".join(f"- {line}" for line in figure_lines(data))
    # Written by the app, so it cannot depend on what the model chose to say.
    important = (
        "Important, written by the app: a misstatement is recorded in the customer "
        "confirmations. The auditor must evaluate it.\n\n"
        if misstatements(data)
        else ""
    )
    return (
        f"{important}"
        f"Overview written by the AI on this computer. It can be wrong: check it.\n"
        f"{' '.join(sentences(overview))}\n\n"
        f"Figures written by the app from the saved data, not by the AI:\n{figures}\n\n"
        "The audit rules behind these figures are test rules not confirmed by a chartered "
        "accountant. The auditor must decide every judgment, including the conclusion."
    )


def request_draft(data: dict[str, Any]) -> tuple[str, str]:
    """Returns (draft, model). Nothing is returned unless an overview passes the checks."""
    told = points(data)
    statements = "\n".join(point.text for point in told)
    reason = ""
    for attempt in range(1, ATTEMPTS + 1):
        overview = ask(statements, attempt)
        why = refusal(overview, told)
        if why is None:
            return compose(overview, data), MODEL
        reason = why
    raise AiUnavailable(
        f"The local AI's overview was refused {ATTEMPTS} times (last time: {reason}), so "
        "nothing was saved. Ask again, or write the conclusion yourself."
    )
