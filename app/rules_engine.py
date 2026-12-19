"""Deterministic statutory rule engine backed by rules.yaml (Code on Social Security, 2020)."""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache
import re
from typing import Any

import yaml

from app.config import get_settings
from app.schemas import (
    DeadlineItem,
    DocumentItem,
    IncidentIntake,
    PolicyExtraction,
    PolicyHealthItem,
    PolicyHealthReport,
    RuleFlag,
)


@lru_cache(maxsize=1)
def load_rules() -> dict[str, Any]:
    settings = get_settings()
    with settings.rules_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _add_years(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        # Handle Feb 29 -> Feb 28 in non-leap target year
        return d.replace(month=2, day=28, year=d.year + years)


def _parse_date(val: str | None) -> date | None:
    if not val:
        return None
    try:
        return date.fromisoformat(val.strip()[:10])
    except ValueError:
        return None


def check_esi_route(esi_covered: bool | None) -> dict[str, Any]:
    """Check whether the worker is covered under ESIC and must route via ESIC instead of WC."""
    rules_doc = load_rules()
    esi_rule = rules_doc["rules"]["esi_route"]
    if esi_covered is True:
        return {
            "route": "esic",
            "stop_wc_flow": True,
            "flag": RuleFlag(
                code="ESIC_ROUTE",
                severity="urgent",
                message_hi=esi_rule["summary_hi"],
                message_en=esi_rule["summary_en"],
                source=esi_rule["source"],
            ).model_dump(),
        }
    if esi_covered is False:
        return {
            "route": "wc",
            "stop_wc_flow": False,
            "flag": RuleFlag(
                code="NOT_ESIC",
                severity="info",
                message_hi="कर्मचारी ESIC में कवर नहीं है, इसलिए WC पॉलिसी मार्ग लागू हो सकता है।",
                message_en="Worker is reported not covered under ESIC; WC policy route may apply.",
                source=esi_rule["source"],
            ).model_dump(),
        }
    return {
        "route": "unknown",
        "stop_wc_flow": False,
        "flag": RuleFlag(
            code="ESI_UNKNOWN",
            severity="warning",
            message_hi="अभी स्पष्ट नहीं है कि कर्मचारी के पास ESI कार्ड है या नहीं। यदि ESI लागू है तो क्लेम ESIC में जाएगा।",
            message_en="ESI coverage is unconfirmed. If covered under ESIC, the claim must go to ESIC, not WC.",
            source=esi_rule["source"],
        ).model_dump(),
    }


def compute_deadlines(
    accident_date: str | None = None,
    severity: str = "unknown",
    expected_days_off: int | None = None,
    on_premises: bool | None = None,
    claim_notice_days: int | None = None,
    claim_notice_page: int | None = None,
    reference_date: str | None = None,
    injury_description: str | None = None,
) -> dict[str, Any]:
    """Deterministically compute statutory deadlines, waiting-period flag, and serious-injury flag."""
    rules_doc = load_rules()
    rules = rules_doc["rules"]
    today = _parse_date(reference_date) or date.today()
    acc = _parse_date(accident_date)

    flags: list[dict[str, Any]] = []
    deadlines: list[dict[str, Any]] = []

    # 1. Waiting period check (<= 3 days disablement -> no compensation under s.74(1))
    wait_rule = rules["waiting_period"]
    max_excluded = int(wait_rule["max_excluded_days"])
    if expected_days_off is not None and expected_days_off <= max_excluded and severity != "death":
        flags.append(
            RuleFlag(
                code="WAITING_PERIOD_EXCLUDED",
                severity="urgent",
                message_hi=wait_rule["summary_hi"],
                message_en=wait_rule["summary_en"],
                source=wait_rule["source"],
            ).model_dump()
        )

    # 2. Serious injury threshold from rules.yaml: death OR expected_days_off > 20 OR serious bodily injury keywords
    auth_rule = rules["serious_injury_authority_notice"]
    threshold_days = int(auth_rule["serious_days_off_threshold"])
    keywords = [str(k).lower() for k in auth_rule.get("serious_injury_keywords", [])]
    injury_low = (injury_description or "").lower()
    has_serious_keyword = bool(injury_low and any(kw in injury_low for kw in keywords))

    is_death = severity == "death"
    is_serious_by_rule = (
        is_death
        or (expected_days_off is not None and expected_days_off > threshold_days)
        or has_serious_keyword
    )

    if is_death:
        fatal_rule = rules["fatal_direct_settlement_prohibition"]
        flags.append(
            RuleFlag(
                code="FATAL_DEPOSIT_REQUIRED",
                severity="urgent",
                message_hi=fatal_rule["summary_hi"],
                message_en=fatal_rule["summary_en"],
                source=fatal_rule["source"],
            ).model_dump()
        )

    if is_serious_by_rule and (on_premises is True or on_premises is None):
        due = (acc + timedelta(days=int(auth_rule["deadline_days"]))) if acc else None
        days_rem = (due - today).days if due else None
        flags.append(
            RuleFlag(
                code="AUTHORITY_NOTICE_7D",
                severity="urgent",
                message_hi=auth_rule["summary_hi"],
                message_en=auth_rule["summary_en"],
                source=auth_rule["source"],
            ).model_dump()
        )
        deadlines.append(
            DeadlineItem(
                label_en="Report death / serious injury (>20 days off or fracture/loss) to Competent Authority",
                label_hi="सक्षम अधिकारी (Competent Authority) को सूचना",
                due_date=due.isoformat() if due else None,
                days_remaining=days_rem,
                urgent=True,
                source=auth_rule["source"],
            ).model_dump()
        )
    elif severity == "serious" and expected_days_off is None and (on_premises is True or on_premises is None):
        flags.append(
            RuleFlag(
                code="CHECK_20_DAY_THRESHOLD",
                severity="warning",
                message_hi="यदि डॉक्टर के अनुसार कर्मचारी 20 दिन से अधिक काम नहीं कर पाएगा, तो 7 दिन में सक्षम अधिकारी को सूचना देना अनिवार्य है।",
                message_en=(
                    f"Confirm expected days off work: if disablement exceeds {threshold_days} days on premises, "
                    "report to the Competent Authority within 7 days."
                ),
                source=auth_rule["source"],
            ).model_dump()
        )

    # 3. Insurer notice deadline from policy's own claim notice clause
    ins_rule = rules["insurer_notice"]
    ins_source = (
        ins_rule["source_template"].format(page=claim_notice_page)
        if claim_notice_page
        else "Policy claim notice clause"
    )
    if claim_notice_days is not None and claim_notice_days >= 0:
        due_ins = (acc + timedelta(days=int(claim_notice_days))) if acc else None
        days_rem_ins = (due_ins - today).days if due_ins else None
        deadlines.append(
            DeadlineItem(
                label_en=f"Written notice to insurer (within {claim_notice_days} days)",
                label_hi=f"बीमा कंपनी को लिखित सूचना ({claim_notice_days} दिन के भीतर)",
                due_date=due_ins.isoformat() if due_ins else None,
                days_remaining=days_rem_ins,
                urgent=True,
                source=ins_source,
            ).model_dump()
        )
    else:
        deadlines.append(
            DeadlineItem(
                label_en="Written notice to insurer (check policy claim notice clause)",
                label_hi="बीमा कंपनी को लिखित सूचना (पॉलिसी की शर्त देखें)",
                due_date=None,
                days_remaining=None,
                urgent=True,
                source=ins_source,
            ).model_dump()
        )

    # 4. Statutory 2-year claim limitation (s.82(1))
    lim_rule = rules["claim_limitation"]
    due_lim = _add_years(acc, int(lim_rule["deadline_years"])) if acc else None
    days_rem_lim = (due_lim - today).days if due_lim else None
    deadlines.append(
        DeadlineItem(
            label_en="Formal compensation claim limitation (2 years)",
            label_hi="औपचारिक क्लेम की अंतिम समय-सीमा (2 वर्ष)",
            due_date=due_lim.isoformat() if due_lim else None,
            days_remaining=days_rem_lim,
            urgent=False,
            source=lim_rule["source"],
        ).model_dump()
    )

    return {
        "reference_date": today.isoformat(),
        "accident_date": acc.isoformat() if acc else None,
        "serious_injury_rule_triggered": is_serious_by_rule,
        "serious_days_off_threshold": threshold_days,
        "waiting_period_excluded": (
            expected_days_off is not None and expected_days_off <= max_excluded and not is_death
        ),
        "flags": flags,
        "deadlines": deadlines,
    }


def list_missing_docs(
    severity: str = "unknown",
    is_esic: bool | None = None,
    expected_days_off: int | None = None,
    on_premises: bool | None = None,
    suspected_factors: list[str] | None = None,
) -> dict[str, Any]:
    """Return the deterministic document checklist based on injury severity, ESI route, and risk factors."""
    rules_doc = load_rules()
    docs_cfg = rules_doc["required_documents"]
    threshold_days = int(rules_doc["rules"]["serious_injury_authority_notice"]["serious_days_off_threshold"])

    items: list[dict[str, Any]] = []
    if is_esic is True:
        for entry in docs_cfg["esic_route"]:
            items.append(DocumentItem(doc_en=entry["doc_en"], doc_hi=entry["doc_hi"], required=True).model_dump())
        return {"route": "esic", "documents": items}

    for entry in docs_cfg["base"]:
        items.append(DocumentItem(doc_en=entry["doc_en"], doc_hi=entry["doc_hi"], required=True).model_dump())

    is_serious = severity in ("serious", "death") or (
        expected_days_off is not None and expected_days_off > threshold_days
    )
    if is_serious and (on_premises is True or on_premises is None):
        for entry in docs_cfg["serious_or_death"]:
            items.append(DocumentItem(doc_en=entry["doc_en"], doc_hi=entry["doc_hi"], required=True).model_dump())

    if severity == "death":
        for entry in docs_cfg["death_only"]:
            items.append(DocumentItem(doc_en=entry["doc_en"], doc_hi=entry["doc_hi"], required=True).model_dump())

    factors_lower = {f.lower() for f in (suspected_factors or [])}
    if factors_lower & {"alcohol", "drugs", "intoxication", "wilful_disobedience", "safety_guard_removed"}:
        for entry in docs_cfg["alcohol_or_dispute"]:
            items.append(DocumentItem(doc_en=entry["doc_en"], doc_hi=entry["doc_hi"], required=True).model_dump())

    return {"route": "wc", "documents": items}


def _parse_indian_amount(val: str | float | int | None) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val) if val > 0 else None
    cleaned = re.sub(r"[^\d.]", "", str(val))
    if not cleaned:
        return None
    try:
        num = float(cleaned)
        return num if num > 0 else None
    except ValueError:
        return None


def _normalize_role_tokens(text: str) -> set[str]:
    stop = {"and", "or", "the", "of", "workers", "worker", "staff"}
    tokens: set[str] = set()
    for raw in re.findall(r"[a-z]+", text.lower()):
        if raw in stop:
            continue
        if len(raw) > 3 and raw.endswith("s"):
            raw = raw[:-1]
        tokens.add(raw)
    return tokens


def _match_employee_category(
    job_role: str, employee_categories: list[dict[str, Any]]
) -> dict[str, Any] | None:
    role_tokens = _normalize_role_tokens(job_role)
    if not role_tokens:
        return None

    best_match: dict[str, Any] | None = None
    best_score = 0
    for cat in employee_categories:
        cat_name = str(cat.get("category") or "")
        cat_tokens = _normalize_role_tokens(cat_name)
        if not cat_tokens:
            continue
        if role_tokens.issubset(cat_tokens) or cat_tokens.issubset(role_tokens):
            score = len(role_tokens & cat_tokens) + 10
        else:
            score = len(role_tokens & cat_tokens)
        if score > best_score:
            best_score = score
            best_match = cat
    return best_match if best_score > 0 else None


def check_wage_and_category(
    job_role: str | None,
    monthly_wage_amount: float | None,
    employee_categories: list[dict[str, Any]] | None,
) -> dict[str, Any]:
    """Deterministically compare worker role & monthly wage against Policy Schedule declarations."""
    flags: list[dict[str, Any]] = []
    if not employee_categories:
        return {"matched_category": None, "category_avg_monthly_wage": None, "flags": flags}

    matched = _match_employee_category(job_role, employee_categories) if job_role else None
    if job_role and matched is None:
        flags.append(
            RuleFlag(
                code="CATEGORY_NOT_IN_SCHEDULE",
                severity="warning",
                message_hi="कर्मचारी की श्रेणी पॉलिसी शेड्यूल में नहीं है — ब्रोकर से जांच करें।",
                message_en="Worker category is not listed in the Policy Schedule — confirm coverage with your broker.",
                source="Policy schedule p.1",
            ).model_dump()
        )
        return {"matched_category": None, "category_avg_monthly_wage": None, "flags": flags}

    avg_monthly: float | None = None
    if matched is not None:
        count = matched.get("count")
        annual = matched.get("annual_wages_amount")
        if annual is None:
            annual = _parse_indian_amount(matched.get("estimated_annual_wages"))
        else:
            annual = float(annual)
        if count and int(count) > 0 and annual and annual > 0:
            avg_monthly = round(annual / int(count) / 12.0, 2)
            if monthly_wage_amount is not None and monthly_wage_amount > 1.25 * avg_monthly:
                flags.append(
                    RuleFlag(
                        code="WAGE_ABOVE_SCHEDULE_AVG",
                        severity="warning",
                        message_hi="घोषित वेतन से अधिक लगता है — ब्रोकर से जांच करें",
                        message_en=(
                            "Worker's monthly wage exceeds 1.25x the declared Policy Schedule category "
                            "average — review with your broker."
                        ),
                        source="Policy schedule p.1",
                    ).model_dump()
                )

    return {
        "matched_category": matched.get("category") if matched else None,
        "category_avg_monthly_wage": avg_monthly,
        "flags": flags,
    }


def _has_extension(extensions: list[str] | None, keywords: tuple[str, ...]) -> bool:
    for ext in extensions or []:
        low = ext.lower()
        if any(k in low for k in keywords):
            return True
    return False


def check_policy_coverage_guards(
    policy: PolicyExtraction | None,
    intake: IncidentIntake,
) -> list[dict[str, Any]]:
    """Deterministic checks for contract labour (s.85), policy period validity, and medical extension."""
    rules = load_rules()["rules"]
    flags: list[dict[str, Any]] = []

    factors_lower = {f.lower() for f in intake.suspected_factors}
    is_contract = intake.is_contract_worker is True or "contract_worker" in factors_lower
    has_contractor_ext = _has_extension(
        policy.extensions if policy else None, ("contract", "contractor", "sub-contract", "subcontract")
    )
    has_medical_ext = _has_extension(
        policy.extensions if policy else None, ("medical", "hospital")
    )

    if is_contract and not has_contractor_ext:
        c_rule = rules["contract_labour_liability"]
        flags.append(
            RuleFlag(
                code="CONTRACT_LABOUR_EXTENSION_MISSING",
                severity="urgent",
                message_hi=c_rule["summary_hi"],
                message_en=c_rule["summary_en"],
                source=f"{c_rule['source']} · Policy schedule p.1",
            ).model_dump()
        )

    if policy:
        acc_dt = _parse_date(intake.accident_date)
        p_from = _parse_date(policy.period_from)
        p_to = _parse_date(policy.period_to)
        if acc_dt and ((p_from and acc_dt < p_from) or (p_to and acc_dt > p_to)):
            pv_rule = rules["policy_period_validity"]
            flags.append(
                RuleFlag(
                    code="POLICY_PERIOD_OUTSIDE",
                    severity="urgent",
                    message_hi=pv_rule["summary_hi"],
                    message_en=pv_rule["summary_en"],
                    source=pv_rule["source"],
                ).model_dump()
            )

        med_rule = rules["medical_expenses_extension"]
        if has_medical_ext:
            flags.append(
                RuleFlag(
                    code="MEDICAL_EXTENSION_PRESENT",
                    severity="info",
                    message_hi=med_rule["present_hi"],
                    message_en=med_rule["present_en"],
                    source=med_rule["source"],
                ).model_dump()
            )
        else:
            flags.append(
                RuleFlag(
                    code="MEDICAL_EXTENSION_ABSENT",
                    severity="warning",
                    message_hi=med_rule["absent_hi"],
                    message_en=med_rule["absent_en"],
                    source=med_rule["source"],
                ).model_dump()
            )

    return flags


def audit_policy_health(
    policy: PolicyExtraction,
    reference_date: str | None = None,
) -> PolicyHealthReport:
    """Pre-accident deterministic Policy Health Check (zero compensation calculation)."""
    today = _parse_date(reference_date) or date.today()
    items: list[PolicyHealthItem] = []

    # 1. Policy validity / renewal window
    p_to = _parse_date(policy.period_to)
    p_from = _parse_date(policy.period_from)
    if p_to and today > p_to:
        items.append(
            PolicyHealthItem(
                code="POLICY_EXPIRED",
                status="urgent",
                title_en="Policy has expired",
                title_hi="पॉलिसी की अवधि समाप्त हो चुकी है",
                detail_en=f"Policy ended on {p_to.strftime('%d-%m-%Y')}. Renew immediately before active work continues.",
                detail_hi=f"पॉलिसी {p_to.strftime('%d-%m-%Y')} को समाप्त हो गई। तुरंत नवीनीकरण कराएं।",
                source="Policy schedule p.1",
            )
        )
    elif p_to and (p_to - today).days <= 30:
        days_left = (p_to - today).days
        items.append(
            PolicyHealthItem(
                code="POLICY_EXPIRING_SOON",
                status="warning",
                title_en=f"Renewal due in {days_left} day(s)",
                title_hi=f"{days_left} दिनों में पॉलिसी नवीनीकरण आवश्यक",
                detail_en=f"Policy expires on {p_to.strftime('%d-%m-%Y')}. Start renewal now to prevent coverage gaps.",
                detail_hi=f"पॉलिसी {p_to.strftime('%d-%m-%Y')} को समाप्त होगी — समय पर रिन्यू करें।",
                source="Policy schedule p.1",
            )
        )
    elif p_from and p_to:
        items.append(
            PolicyHealthItem(
                code="POLICY_ACTIVE",
                status="ok",
                title_en="Policy period is active",
                title_hi="पॉलिसी अवधि सक्रिय है",
                detail_en=f"Valid from {p_from.strftime('%d-%m-%Y')} to {p_to.strftime('%d-%m-%Y')}.",
                detail_hi=f"{p_from.strftime('%d-%m-%Y')} से {p_to.strftime('%d-%m-%Y')} तक मान्य।",
                source="Policy schedule p.1",
            )
        )
    else:
        items.append(
            PolicyHealthItem(
                code="POLICY_DATES_MISSING",
                status="warning",
                title_en="Policy dates unclear",
                title_hi="पॉलिसी की तारीखें स्पष्ट नहीं मिलीं",
                detail_en="Verify policy period dates on the original PDF schedule.",
                detail_hi="मूल PDF शेड्यूल पर पॉलिसी की अवधि अवश्य जांचें।",
                source="Policy schedule p.1",
            )
        )

    # 2. Contractor extension (s.85)
    has_contractor_ext = _has_extension(
        policy.extensions, ("contract", "contractor", "sub-contract", "subcontract")
    )
    if has_contractor_ext:
        items.append(
            PolicyHealthItem(
                code="CONTRACTOR_EXT_OK",
                status="ok",
                title_en="Contractor extension detected",
                title_hi="Contractor Extension शामिल है",
                detail_en="Contract labour extension appears endorsed on the policy schedule.",
                detail_hi="ठेकेदार मजदूरों का एक्सटेंशन पॉलिसी शेड्यूल में शामिल दिखता है।",
                source="Code on Social Security, 2020, s.85",
            )
        )
    else:
        items.append(
            PolicyHealthItem(
                code="CONTRACTOR_EXT_MISSING",
                status="warning",
                title_en="No contractor extension found",
                title_hi="Contractor Extension नहीं मिला",
                detail_en="If you hire contract labour, principal employer remains liable under s.85 unless endorsed.",
                detail_hi="यदि ठेकेदार के मजदूर काम करते हैं तो धारा 85 के तहत नियोक्ता की जिम्मेदारी रहती है। ब्रोकर से एक्सटेंशन जोड़ने पर बात करें।",
                source="Code on Social Security, 2020, s.85",
            )
        )

    # 3. Medical expenses extension
    has_medical_ext = _has_extension(policy.extensions, ("medical", "hospital"))
    if has_medical_ext:
        items.append(
            PolicyHealthItem(
                code="MEDICAL_EXT_OK",
                status="ok",
                title_en="Medical expenses extension present",
                title_hi="Medical Expenses Extension शामिल है",
                detail_en="Hospital/medical expenses extension is listed on the policy schedule.",
                detail_hi="पॉलिसी में अस्पताल/इलाज खर्च एक्सटेंशन शामिल है — सभी पक्के बिल सुरक्षित रखें।",
                source="Policy schedule p.1",
            )
        )
    else:
        items.append(
            PolicyHealthItem(
                code="MEDICAL_EXT_MISSING",
                status="warning",
                title_en="No medical expenses extension",
                title_hi="Medical Expenses Extension नहीं है",
                detail_en="Standard WC policies may exclude hospital bills unless Medical Extension is added.",
                detail_hi="सामान्य WC पॉलिसी में अस्पताल खर्च शायद शामिल नहीं होता — ब्रोकर से पूछें।",
                source="Policy schedule p.1",
            )
        )

    # 4. Quote verification integrity
    if policy.unverified_count == 0:
        items.append(
            PolicyHealthItem(
                code="QUOTES_VERIFIED",
                status="ok",
                title_en="All extracted quotes verified",
                title_hi="सभी पॉलिसी उद्धरण सत्यापित हैं",
                detail_en="Every extracted exclusion and notice clause matched the original PDF page verbatim.",
                detail_hi="सभी निकाले गए अपवाद और नोटिस क्लॉज़ मूल PDF पृष्ठ से अक्षरशः मेल खाते हैं।",
                source="Server PDF Quote Verifier",
            )
        )
    else:
        items.append(
            PolicyHealthItem(
                code="QUOTES_UNVERIFIED",
                status="urgent",
                title_en=f"{policy.unverified_count} unverified quote(s)",
                title_hi=f"{policy.unverified_count} उद्धरण असत्यापित हैं",
                detail_en="Some quotes could not be matched verbatim (scanned or OCR page). Check original PDF.",
                detail_hi="कुछ उद्धरण मूल पृष्ठ से सत्यापित नहीं हो सके — कृपया ब्रोकर से मूल PDF जांचें।",
                source="Server PDF Quote Verifier",
            )
        )

    # 5. Declared average monthly wage sanity check (advisory only — never compensation math)
    low_cats: list[str] = []
    for cat in policy.employee_categories:
        annual = cat.annual_wages_amount
        if annual is None:
            annual = _parse_indian_amount(cat.estimated_annual_wages)
        if cat.count and int(cat.count) > 0 and annual and annual > 0:
            avg_monthly = annual / int(cat.count) / 12.0
            if avg_monthly < 12000.0:
                low_cats.append(cat.category)

    if low_cats:
        joined = ", ".join(low_cats[:3])
        items.append(
            PolicyHealthItem(
                code="LOW_DECLARED_WAGE",
                status="warning",
                title_en="Low declared average wage",
                title_hi="घोषित औसत वेतन कम लगता है",
                detail_en=f"Category average monthly wage appears below ₹12,000 for: {joined}. Review declared wages with your broker.",
                detail_hi=f"इन श्रेणियों का औसत मासिक वेतन ₹12,000 से कम दिखता है: {joined} — ब्रोकर से घोषणा जांचें।",
                source="Policy schedule p.1",
            )
        )
    elif policy.employee_categories:
        items.append(
            PolicyHealthItem(
                code="DECLARED_WAGE_OK",
                status="ok",
                title_en="Declared wage schedule present",
                title_hi="घोषित वेतन शेड्यूल सामान्य है",
                detail_en="Declared category headcount and average wages look consistent for pre-claim readiness.",
                detail_hi="कर्मचारी श्रेणी और औसत वेतन विवरण शेड्यूल में ठीक दिखते हैं।",
                source="Policy schedule p.1",
            )
        )
    else:
        items.append(
            PolicyHealthItem(
                code="DECLARED_WAGE_MISSING",
                status="warning",
                title_en="Employee categories missing",
                title_hi="कर्मचारी श्रेणियों का विवरण अधूरा है",
                detail_en="Verify declared employee categories and annual wages on Page 1 of your schedule.",
                detail_hi="शेड्यूल के पेज 1 पर घोषित कर्मचारी श्रेणियां व वार्षिक वेतन की जांच करें।",
                source="Policy schedule p.1",
            )
        )

    score = sum(1 for item in items if item.status == "ok")
    max_score = len(items)
    if any(item.status == "urgent" for item in items):
        overall: str = "action_needed"
    elif any(item.status == "warning" for item in items):
        overall = "attention"
    else:
        overall = "healthy"

    return PolicyHealthReport(
        overall_status=overall,  # type: ignore[arg-type]
        score=score,
        max_score=max_score,
        items=items,
    )


TOOL_DECLARATIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "name": "check_esi_route",
        "description": "Checks whether an injured worker covered under ESIC must go through ESIC instead of WC (Code on Social Security 2020 s.73(3)).",
        "parameters": {
            "type": "object",
            "properties": {
                "esi_covered": {
                    "type": ["boolean", "null"],
                    "description": "True if worker has ESI card / ESIC coverage, False if not covered, null if unknown.",
                }
            },
            "required": ["esi_covered"],
        },
    },
    {
        "type": "function",
        "name": "compute_deadlines",
        "description": "Deterministically computes statutory deadlines, waiting period exclusion (<=3 days), and serious injury threshold (>20 days off or death) from rules.yaml.",
        "parameters": {
            "type": "object",
            "properties": {
                "accident_date": {"type": ["string", "null"], "description": "Accident date YYYY-MM-DD or null"},
                "severity": {"type": "string", "enum": ["minor", "serious", "death", "unknown"]},
                "expected_days_off": {"type": ["integer", "null"], "description": "Expected disablement days"},
                "on_premises": {"type": ["boolean", "null"], "description": "True if accident happened on workplace premises"},
                "claim_notice_days": {"type": ["integer", "null"], "description": "Insurer notice days from policy"},
                "claim_notice_page": {"type": ["integer", "null"], "description": "Policy page number of claim notice clause"},
                "reference_date": {"type": ["string", "null"], "description": "Current date YYYY-MM-DD"},
                "injury_description": {"type": ["string", "null"], "description": "Factual injury description to check serious bodily injury triggers (fracture, amputation, loss of sight/hearing/limb)"},
            },
            "required": ["severity"],
        },
    },
    {
        "type": "function",
        "name": "list_missing_docs",
        "description": "Lists the required claim documents for WC or ESIC depending on severity, premises, and any suspected exclusion factors.",
        "parameters": {
            "type": "object",
            "properties": {
                "severity": {"type": "string", "enum": ["minor", "serious", "death", "unknown"]},
                "is_esic": {"type": ["boolean", "null"]},
                "expected_days_off": {"type": ["integer", "null"]},
                "on_premises": {"type": ["boolean", "null"]},
                "suspected_factors": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Potential factors like alcohol, drugs, safety_guard_removed, wilful_disobedience, contract_worker",
                },
            },
            "required": ["severity"],
        },
    },
]


def execute_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "check_esi_route":
        return check_esi_route(esi_covered=arguments.get("esi_covered"))
    if name == "compute_deadlines":
        return compute_deadlines(
            accident_date=arguments.get("accident_date"),
            severity=arguments.get("severity") or "unknown",
            expected_days_off=arguments.get("expected_days_off"),
            on_premises=arguments.get("on_premises"),
            claim_notice_days=arguments.get("claim_notice_days"),
            claim_notice_page=arguments.get("claim_notice_page"),
            reference_date=arguments.get("reference_date"),
            injury_description=arguments.get("injury_description"),
        )
    if name == "list_missing_docs":
        return list_missing_docs(
            severity=arguments.get("severity") or "unknown",
            is_esic=arguments.get("is_esic"),
            expected_days_off=arguments.get("expected_days_off"),
            on_premises=arguments.get("on_premises"),
            suspected_factors=arguments.get("suspected_factors"),
        )
    return {"error": f"Unknown tool: {name}"}
