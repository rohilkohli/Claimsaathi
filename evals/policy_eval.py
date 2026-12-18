"""Evaluate Policy Reader against samples/expected.json and verify all quotes."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.policy_reader import read_policy_pdf  # noqa: E402


def _get_field(data: dict[str, Any], field_path: str) -> Any:
    cur: Any = data
    for part in field_path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def _eval_check(data: dict[str, Any], check: dict[str, Any]) -> tuple[bool, str]:
    field = check["field"]
    ctype = check["type"]
    expected = check["value"]
    actual = _get_field(data, field)

    if ctype == "contains":
        ok = isinstance(actual, str) and expected.lower() in actual.lower()
        return ok, f"actual={actual!r}"
    if ctype == "equals":
        ok = actual == expected
        return ok, f"actual={actual!r}"
    if ctype == "count":
        ok = isinstance(actual, list) and len(actual) == expected
        return ok, f"count={len(actual) if isinstance(actual, list) else None}"
    if ctype == "contains_all":
        joined = " ".join(str(x) for x in actual).lower() if isinstance(actual, list) else str(actual or "").lower()
        missing = [token for token in expected if token.lower() not in joined]
        return len(missing) == 0, f"missing={missing}, actual={actual!r}"
    if ctype == "count_and_page":
        target_page = check["page"]
        ok = (
            isinstance(actual, list)
            and len(actual) == expected
            and all(isinstance(item, dict) and item.get("page") == target_page for item in actual)
        )
        pages = [item.get("page") for item in actual] if isinstance(actual, list) else None
        return ok, f"count={len(actual) if isinstance(actual, list) else None}, pages={pages}"

    return False, f"unknown check type: {ctype}"


def main() -> int:
    expected_path = ROOT_DIR / "samples" / "expected.json"
    expected_spec = json.loads(expected_path.read_text(encoding="utf-8"))
    pdf_path = ROOT_DIR / expected_spec["file"]

    policy = read_policy_pdf(pdf_path.read_bytes(), case_id="policy_eval")
    data = policy.model_dump()

    passed = 0
    total = len(expected_spec["checks"])
    print(f"Evaluating {expected_spec['file']} ({policy.page_count} pages):")
    print("-" * 72)
    for idx, check in enumerate(expected_spec["checks"], start=1):
        ok, detail = _eval_check(data, check)
        if ok:
            passed += 1
        mark = "PASS" if ok else "FAIL"
        print(f"[{mark}] {idx:02d}. {check['field']} ({check['type']}={check['value']}) -> {detail}")

    quotes_total = len(policy.exclusions) + (1 if policy.claim_notice_clause else 0)
    quotes_verified = sum(1 for e in policy.exclusions if e.verified) + (
        1 if (policy.claim_notice_clause and policy.claim_notice_clause.verified) else 0
    )

    print("-" * 72)
    print(f"Checks passed:   {passed}/{total} (required >= 10)")
    print(f"Quotes verified: {quotes_verified}/{quotes_total} (unverified={policy.unverified_count})")

    if policy.unverified_count > 0:
        for e in policy.exclusions:
            if not e.verified:
                print(f"  UNVERIFIED exclusion (p.{e.page}): {e.quote!r}")
        if policy.claim_notice_clause and not policy.claim_notice_clause.verified:
            print(
                f"  UNVERIFIED claim_notice_clause (p.{policy.claim_notice_clause.page}): "
                f"{policy.claim_notice_clause.quote!r}"
            )

    success = passed >= 10 and quotes_total > 0 and policy.unverified_count == 0
    print(f"OVERALL: {'PASS' if success else 'FAIL'}")
    return 0 if success else 1


if __name__ == "__main__":
    raise SystemExit(main())
