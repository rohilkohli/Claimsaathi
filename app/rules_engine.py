"""Deterministic statutory rule engine backed by rules.yaml (Code on Social Security, 2020)."""

from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache
import re
from typing import Any

import yaml

from app.config import get_settings
from app.schemas import DeadlineItem, DocumentItem, RuleFlag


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

    # 2. Serious injury threshold from rules.yaml: death OR expected_days_off > 20
    auth_rule = rules["serious_injury_authority_notice"]
    threshold_days = int(auth_rule["serious_days_off_threshold"])
    is_death = severity == "death"
    is_serious_by_rule = is_death or (
        expected_days_off is not None and expected_days_off > threshold_days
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
                label_en="Report death / serious injury (>20 days off) to Competent Authority",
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
