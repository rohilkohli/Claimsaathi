"""Pydantic schemas for ClaimSaathi policy reading, intake, checks, and draft claim files."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class EmployeeCategory(BaseModel):
    category: str = Field(description="Worker category name as shown in the Policy Schedule")
    count: int | None = Field(default=None, description="Number of workers in this category")
    estimated_annual_wages: str | None = Field(
        default=None, description="Wage note or figure if declared in the Schedule"
    )


class QuotedClause(BaseModel):
    label: str | None = Field(default=None, description="Clause number or label, e.g. '(a)' or '5.1'")
    quote: str = Field(description="Exact word-for-word quote copied verbatim from the policy PDF")
    page: int = Field(ge=1, description="1-based page number where this exact quote appears")
    verified: bool = Field(default=False, description="Set server-side after verbatim page text check")
    verification_status: Literal["verified", "unverified", "unverified_scanned_page"] = Field(
        default="unverified"
    )


class PolicyExtraction(BaseModel):
    insurer_name: str | None = Field(default=None, description="Insurance company name")
    policy_number: str | None = Field(default=None, description="Policy number")
    insured_name: str | None = Field(default=None, description="Insured company/employer name")
    insured_address: str | None = Field(
        default=None,
        description="Address of the Insured / Place of employment from the Policy Schedule",
    )
    period_from: str | None = Field(default=None, description="Policy start date in YYYY-MM-DD format")
    period_to: str | None = Field(default=None, description="Policy end date in YYYY-MM-DD format")
    employees_covered: int | None = Field(
        default=None, description="Total number of employees covered across all categories"
    )
    employee_categories: list[EmployeeCategory] = Field(
        default_factory=list, description="Breakdown of covered employee categories"
    )
    extensions: list[str] = Field(
        default_factory=list, description="Policy extensions opted/listed (e.g. Medical Expenses, Occupational Disease)"
    )
    exclusions: list[QuotedClause] = Field(
        default_factory=list, description="Every policy exclusion quoted word-for-word with page number"
    )
    claim_notice_days: int | None = Field(
        default=None, description="Number of days allowed for claim notice to insurer, if numeric"
    )
    claim_notice_clause: QuotedClause | None = Field(
        default=None, description="Claim notice clause quoted word-for-word with page number"
    )
    claim_contact: str | None = Field(
        default=None, description="Insurer claims email, phone, or claims desk contact details"
    )
    page_count: int = Field(default=0, description="Total pages in uploaded PDF (set server-side)")
    unverified_count: int = Field(default=0, description="Number of unverified quotes (set server-side)")


class PolicyLLMExtraction(BaseModel):
    """Schema passed to Gemini (excludes server-computed count fields)."""

    insurer_name: str | None = None
    policy_number: str | None = None
    insured_name: str | None = None
    insured_address: str | None = Field(
        default=None,
        description="Address of the Insured / Place of employment from the Policy Schedule",
    )
    period_from: str | None = Field(default=None, description="YYYY-MM-DD")
    period_to: str | None = Field(default=None, description="YYYY-MM-DD")
    employees_covered: int | None = Field(default=None, description="Total employees covered")
    employee_categories: list[EmployeeCategory] = Field(default_factory=list)
    extensions: list[str] = Field(default_factory=list)
    exclusions: list[QuotedClause] = Field(
        default_factory=list,
        description="Every exclusion quoted verbatim word-for-word with its 1-based page number",
    )
    claim_notice_days: int | None = None
    claim_notice_clause: QuotedClause | None = Field(
        default=None,
        description="The insurer claim notice condition quoted verbatim word-for-word with its 1-based page number",
    )
    claim_contact: str | None = None


class IncidentIntake(BaseModel):
    worker_name: str | None = Field(default=None, description="Worker name if stated")
    worker_age: int | None = Field(default=None, description="Worker age in years if stated")
    job_role: str | None = Field(default=None, description="Worker role/category, e.g. machine operator, helper, driver")
    monthly_wage_known: bool | None = Field(default=None, description="Whether monthly wage was provided")
    monthly_wage_note: str | None = Field(default=None, description="Wage details if stated, without calculating compensation")
    accident_date: str | None = Field(default=None, description="YYYY-MM-DD resolved relative to today")
    accident_time: str | None = Field(default=None, description="Time of accident if stated")
    on_premises: bool | None = Field(default=None, description="True if on factory/workplace premises, False if outside")
    during_employment: bool | None = Field(default=None, description="True if during course of work/employment")
    severity: Literal["minor", "serious", "death", "unknown"] = Field(
        default="unknown",
        description="Use 'serious' for hospitalization/fracture/amputation/long recovery, 'death' for fatality, 'minor' for small cuts/first aid",
    )
    expected_days_off: int | None = Field(
        default=None, description="Expected days worker cannot work (e.g. 'ek mahina' -> 30)"
    )
    esi_covered: bool | None = Field(
        default=None, description="True if worker has ESI card / ESIC coverage, False if explicitly not covered, None if unknown"
    )
    injury_description_en: str | None = Field(default=None, description="Concise factual English summary of the injury")
    hospital_name: str | None = Field(default=None, description="Hospital or clinic name if mentioned")
    suspected_factors: list[str] = Field(
        default_factory=list,
        description="Any potential exclusion triggers mentioned, e.g. 'alcohol', 'drugs', 'safety_guard_removed', 'wilful_disobedience', 'contract_worker'",
    )
    questions_hi: list[str] = Field(
        default_factory=list,
        description="1 to 4 short, polite Hindi follow-up questions for critical missing facts (e.g. age, ESI card status, monthly wage)",
    )
    missing_fields: list[str] = Field(
        default_factory=list,
        description="Keys of missing facts such as worker_age, esi_covered, monthly_wage, accident_date, expected_days_off",
    )


class CitedClause(BaseModel):
    clause: str
    page: int | None = None
    verified: bool = False
    kind: Literal["policy_quote", "policy_schedule", "law"] = Field(
        default="policy_quote",
        description="Use 'law' for statutory sections, 'policy_schedule' for schedule items, 'policy_quote' for quoted exclusions/conditions",
    )


class RuleFlag(BaseModel):
    code: str
    severity: Literal["urgent", "warning", "info"]
    message_hi: str
    message_en: str
    source: str


class DeadlineItem(BaseModel):
    label_en: str
    label_hi: str
    due_date: str | None = None
    days_remaining: int | None = None
    urgent: bool = False
    source: str


class DocumentItem(BaseModel):
    doc_en: str
    doc_hi: str
    required: bool = True


class CoverageLLMVerdict(BaseModel):
    coverage: Literal["likely_covered", "unclear", "likely_excluded", "esic_route"]
    stop_wc_flow: bool = False
    headline_hi: str = Field(description="One short Hindi headline summarizing the preliminary status")
    reasoning_hi: str = Field(description="Clear 2-4 sentence Hindi explanation citing policy clauses and law sections")
    reasoning_en: str = Field(description="Clear 2-4 sentence English explanation citing policy clauses and law sections")
    cited_clauses: list[CitedClause] = Field(default_factory=list)
    proof_needed_hi: list[str] = Field(
        default_factory=list,
        description="Specific proof/documents needed if factual verification (like medical/MLC report) is required",
    )


class CoverageVerdict(BaseModel):
    coverage: Literal["likely_covered", "unclear", "likely_excluded", "esic_route"]
    stop_wc_flow: bool = False
    headline_hi: str
    reasoning_hi: str
    reasoning_en: str
    cited_clauses: list[CitedClause] = Field(default_factory=list)
    proof_needed_hi: list[str] = Field(default_factory=list)
    flags: list[RuleFlag] = Field(default_factory=list)
    deadlines: list[DeadlineItem] = Field(default_factory=list)
    missing_docs: list[DocumentItem] = Field(default_factory=list)
    disclaimer_en: str = (
        "PRELIMINARY CHECK ONLY — Not legal advice or a final insurer coverage decision. "
        "Review with your insurance broker."
    )
    disclaimer_hi: str = (
        "यह केवल प्रारंभिक जांच है — यह कानूनी सलाह या बीमा कंपनी का अंतिम निर्णय नहीं है। "
        "कृपया अपने इंश्योरेंस ब्रोकर के साथ समीक्षा करें।"
    )


class ClaimPackLLM(BaseModel):
    intimation_letter_en: str = Field(
        description="Formal English claim intimation letter to the insurer; use [to be filled] for any missing facts; never calculate rupee amounts or admit liability"
    )
    owner_summary_hi: list[str] = Field(
        description="Exactly 5 concise Hindi lines explaining what happened, urgent deadlines, and next steps for the owner"
    )


class ClaimPack(BaseModel):
    banner_en: str = (
        "DRAFT ONLY — Review with your insurance broker before sending. "
        "ClaimSaathi does not send claims or provide legal advice."
    )
    banner_hi: str = (
        "ड्राफ्ट (मसौदा) — भेजने से पहले अपने इंश्योरेंस ब्रोकर के साथ जांच लें। "
        "ClaimSaathi कोई क्लेम भेजता नहीं है और न ही कानूनी सलाह देता है।"
    )
    intimation_letter_en: str
    owner_summary_hi: list[str]
    document_checklist: list[DocumentItem] = Field(default_factory=list)


class IntakeTurn(BaseModel):
    role: Literal["owner", "assistant"]
    text: str


class CaseRecord(BaseModel):
    case_id: str
    created_at: str
    updated_at: str
    pdf_uri: str | None = None
    policy: PolicyExtraction | None = None
    intake: IncidentIntake | None = None
    intake_turns: list[IntakeTurn] = Field(default_factory=list)
    checks: CoverageVerdict | None = None
    claim_file: ClaimPack | None = None


class IntakeRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    reference_date: str | None = Field(default=None, description="Optional YYYY-MM-DD override for deterministic testing")


class CheckRequest(BaseModel):
    reference_date: str | None = Field(default=None, description="Optional YYYY-MM-DD override for deterministic testing")
