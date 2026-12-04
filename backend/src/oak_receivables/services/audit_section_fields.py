"""What each planning and completion section asks (DEC-45).

The wording follows the ICAI Standards on Auditing named on each section. It is not confirmed
by a CA. The app records the answers; it decides nothing. A section can be saved part-filled
("in progress"); it can be marked done only when every required answer is given."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

FieldKind = Literal[
    "text", "long", "yes_no", "choice", "date", "amount", "percent", "number", "tick", "risk"
]
Phase = Literal["planning", "completion"]


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    kind: FieldKind
    # Needed before the section can be marked done.
    required: bool = True
    help: str = ""
    # For "choice": (value, label) pairs.
    options: tuple[tuple[str, str], ...] = ()
    # Needed only when another answer has this value, for example details of a concern.
    required_if: tuple[str, str] | None = None


@dataclass(frozen=True)
class Section:
    key: str
    phase: Phase
    title: str
    standard: str
    purpose: str
    fields: tuple[Field, ...] = field(default_factory=tuple)


YES_NO: FieldKind = "yes_no"
RISK_LEVELS = (("low", "Low"), ("medium", "Medium"), ("high", "High"))

# The assertions a receivables balance can be wrong in, each with its own risk and response.
ASSERTIONS = (
    ("existence", "Existence", "The customers and the amounts they owe are real."),
    ("completeness", "Completeness", "Every amount owed is recorded."),
    ("valuation", "Accuracy and valuation", "Amounts are right and can be collected."),
    ("cut_off", "Cut-off", "Sales are recorded in the right year."),
    (
        "rights",
        "Rights and obligations",
        "The entity owns the receivables; none are sold or pledged.",
    ),
    (
        "presentation",
        "Presentation and disclosure",
        "Ageing, related parties and current or non-current are shown correctly.",
    ),
)

SECTIONS: tuple[Section, ...] = (
    Section(
        key="acceptance",
        phase="planning",
        title="Engagement acceptance",
        standard="SA 220; SA 210; ICAI Code of Ethics",
        purpose=(
            "Decide whether to accept or continue the engagement: independence, the integrity "
            "of management, and whether the team has the skill and time."
        ),
        fields=(
            Field(
                "client_status",
                "New or continuing client",
                "choice",
                options=(("new", "New client"), ("continuing", "Continuing client")),
            ),
            Field(
                "previous_auditor",
                "Previous auditor contacted in writing",
                "choice",
                options=(
                    ("yes", "Yes"),
                    ("no", "No"),
                    ("not_applicable", "Not applicable (continuing client)"),
                ),
                help="Needed before accepting a new client.",
            ),
            Field("independence", "Independence confirmed for every team member", YES_NO),
            Field(
                "integrity_concern",
                "Any concern about the integrity of management or those charged with governance",
                YES_NO,
            ),
            Field(
                "integrity_details",
                "Details of the concern and how it was resolved",
                "long",
                required=False,
                required_if=("integrity_concern", "yes"),
            ),
            Field("competence", "The team has the competence, time and resources", YES_NO),
            Field(
                "threats",
                "Threats to independence found, and safeguards applied",
                "long",
                required=False,
                help="Write None if none were found.",
            ),
            Field(
                "decision",
                "Decision",
                "choice",
                options=(("accept", "Accept"), ("decline", "Decline")),
            ),
            Field("approved_by", "Decision approved by (engagement partner)", "text"),
            Field("decision_date", "Date of decision", "date"),
        ),
    ),
    Section(
        key="engagement_letter",
        phase="planning",
        title="Engagement letter",
        standard="SA 210",
        purpose=(
            "Record the agreed terms of the audit: the letter sent, its contents, and its "
            "acceptance by management."
        ),
        fields=(
            Field("reference", "Letter reference", "text"),
            Field("date_sent", "Date sent to the client", "date"),
            Field("date_accepted", "Date signed and returned by the client", "date"),
            Field("accepted_by", "Signed by (name and designation)", "text"),
            Field("covers_objective", "States the objective and scope of the audit", "tick"),
            Field("covers_auditor", "States the auditor's responsibilities", "tick"),
            Field(
                "covers_management",
                "States management's responsibilities, including the financial statements and "
                "internal control",
                "tick",
            ),
            Field("covers_framework", "Names the financial reporting framework", "tick"),
            Field("covers_report", "Gives the expected form of the auditor's report", "tick"),
            Field("fees", "Fees and billing terms", "text", required=False),
            Field("notes", "Other terms or notes", "long", required=False),
        ),
    ),
    Section(
        key="understanding",
        phase="planning",
        title="Understanding the entity",
        standard="SA 315",
        purpose=(
            "Record what was learnt about the business and its sales-to-cash process, as the "
            "basis for the risk assessment."
        ),
        fields=(
            Field("business", "Nature of the business and its main products or services", "long"),
            Field("customers", "Main customers and markets", "long"),
            Field("credit_terms", "Normal credit terms given to customers", "long"),
            Field("billing", "How sales are invoiced and recorded", "long"),
            Field("collection", "How collections are followed up and recorded", "long"),
            Field("credit_approval", "Who approves credit limits and new customers", "long"),
            Field("write_off_policy", "Policy for doubtful debts and write-offs", "long"),
            Field("system", "Accounting software used for receivables", "text"),
            Field(
                "walkthrough",
                "Walkthrough of one sale, from order to cash, performed",
                YES_NO,
            ),
            Field(
                "walkthrough_details",
                "Walkthrough details (document numbers followed)",
                "long",
                required=False,
                required_if=("walkthrough", "yes"),
            ),
            Field("sources", "Sources of this understanding (inquiries, documents read)", "long"),
        ),
    ),
    Section(
        key="materiality",
        phase="planning",
        title="Materiality",
        standard="SA 320; SA 450",
        purpose=(
            "Record materiality for the financial statements, the performance materiality used "
            "for receivables work, and the reasons."
        ),
        fields=(
            Field(
                "benchmark",
                "Benchmark",
                "choice",
                options=(
                    ("profit_before_tax", "Profit before tax"),
                    ("revenue", "Revenue"),
                    ("total_assets", "Total assets"),
                    ("equity", "Equity"),
                    ("other", "Other (explain in the reasons)"),
                ),
            ),
            Field("benchmark_amount", "Benchmark amount (₹)", "amount"),
            Field("percentage", "Percentage applied (%)", "percent"),
            Field("overall", "Materiality (₹)", "amount"),
            Field("performance", "Performance materiality (₹)", "amount"),
            Field(
                "trivial",
                "Clearly trivial threshold (₹)",
                "amount",
                help="Misstatements below this are not accumulated (SA 450).",
            ),
            Field("reasons", "Reasons for the benchmark and percentage", "long"),
        ),
    ),
    Section(
        key="risk_response",
        phase="planning",
        title="Risks and planned response",
        standard="SA 315; SA 330; SA 240",
        purpose=(
            "Assess the risk of material misstatement in trade receivables for each assertion, "
            "and plan the audit work that responds to it."
        ),
        fields=(
            *(Field(key, title, "risk", help=meaning) for key, title, meaning in ASSERTIONS),
            Field(
                "fraud",
                "Fraud risk in revenue recognition",
                "long",
                help="SA 240 presumes this risk. Say how it is addressed, or why it is rebutted.",
            ),
            Field(
                "controls_reliance",
                "Will the audit rely on the operating effectiveness of controls?",
                YES_NO,
            ),
            Field("overall", "Overall assessment for trade receivables", "long"),
        ),
    ),
    Section(
        key="subsequent_receipts",
        phase="completion",
        title="Receipts after the year-end",
        standard="SA 500; SA 505; SA 560",
        purpose=(
            "Record the test of money received from customers after the year-end, which gives "
            "evidence that the year-end balances existed and could be collected."
        ),
        fields=(
            Field("period_from", "Receipts examined from", "date"),
            Field("period_to", "Receipts examined to", "date"),
            Field("source", "Evidence examined (for example, bank statements)", "text"),
            Field("customers_tested", "Number of customers tested", "number"),
            Field("amount_tested", "Year-end balance of those customers (₹)", "amount"),
            Field(
                "amount_received",
                "Received after the year-end against those balances (₹)",
                "amount",
            ),
            Field(
                "findings",
                "Findings (receipts not matched to bills, balances still unpaid)",
                "long",
                help="Write None if there were none.",
            ),
            Field("conclusion", "Conclusion", "long"),
        ),
    ),
    Section(
        key="representation",
        phase="completion",
        title="Management representation",
        standard="SA 580",
        purpose=(
            "Record the written representations obtained from management about trade receivables."
        ),
        fields=(
            Field(
                "letter_date",
                "Date of the representation letter",
                "date",
                help="As near as possible to, and not after, the date of the auditor's report.",
            ),
            Field("signed_by", "Signed by (name and designation)", "text"),
            Field(
                "covers_existence",
                "All receivables recorded are real amounts owed to the entity",
                "tick",
            ),
            Field("covers_completeness", "All amounts owed to the entity are recorded", "tick"),
            Field("covers_recoverability", "The allowance for doubtful debts is adequate", "tick"),
            Field(
                "covers_related_parties",
                "All related parties and their balances are disclosed",
                "tick",
            ),
            Field(
                "covers_charges",
                "No receivable is pledged, sold or charged except as disclosed",
                "tick",
            ),
            Field(
                "covers_events",
                "All events after the year-end affecting receivables are disclosed",
                "tick",
            ),
            Field(
                "exceptions",
                "Representations refused or changed",
                "long",
                required=False,
                help="Leave empty if management gave every representation asked for.",
            ),
        ),
    ),
)

BY_KEY = {section.key: section for section in SECTIONS}
SECTION_KEYS = tuple(BY_KEY)

# Answers kept in the working paper's own text records, so the paper and the section always
# agree: (section, field) -> paper text kind.
MIRRORED: dict[tuple[str, str], str] = {
    ("materiality", "overall"): "materiality",
    ("materiality", "performance"): "performance_materiality",
    ("risk_response", "overall"): "risk_assessment",
}
