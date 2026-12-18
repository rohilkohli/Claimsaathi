"""Deterministic PDF page extraction and word-for-word quote verification."""

from __future__ import annotations

import io
import re
from typing import Literal

from pypdf import PdfReader

from app.schemas import PolicyExtraction, QuotedClause

_LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
}


def normalize_text(text: str) -> str:
    """Normalize PDF typography and whitespace while keeping words and punctuation intact."""
    if not text:
        return ""
    for lig, repl in _LIGATURES.items():
        text = text.replace(lig, repl)
    text = (
        text.replace("\u00a0", " ")
        .replace("\u00ad", "")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2013", "-")
        .replace("\u2014", "-")
    )
    # Join words split across PDF line wraps with a hyphen
    text = re.sub(r"([A-Za-z0-9])-\s+([A-Za-z0-9])", r"\1\2", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_pages(pdf_bytes: bytes) -> dict[int, str]:
    """Return 1-based page_num -> extracted text."""
    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages: dict[int, str] = {}
    for idx, page in enumerate(reader.pages, start=1):
        pages[idx] = page.extract_text() or ""
    return pages


def verify_quote(
    quote: str,
    page: int,
    pages: dict[int, str],
) -> tuple[bool, Literal["verified", "unverified", "unverified_scanned_page"]]:
    """Verify whether `quote` appears verbatim on `page` in `pages`."""
    if page not in pages:
        return False, "unverified"

    raw_page = pages[page]
    norm_page = normalize_text(raw_page)
    if len(norm_page) < 20:
        return False, "unverified_scanned_page"

    norm_quote = normalize_text(quote)
    if len(norm_quote) < 5:
        return False, "unverified"

    if norm_quote in norm_page:
        return True, "verified"

    # Also allow case-insensitive exact substring match if capitalization differs slightly
    if norm_quote.lower() in norm_page.lower():
        return True, "verified"

    return False, "unverified"


def verify_policy_quotes(policy: PolicyExtraction, pages: dict[int, str]) -> PolicyExtraction:
    """Verify all exclusions and the claim notice clause against extracted PDF pages."""
    unverified_count = 0

    verified_exclusions: list[QuotedClause] = []
    for item in policy.exclusions:
        ok, status = verify_quote(item.quote, item.page, pages)
        if not ok:
            unverified_count += 1
        verified_exclusions.append(
            item.model_copy(update={"verified": ok, "verification_status": status})
        )

    verified_notice = policy.claim_notice_clause
    if verified_notice is not None:
        ok, status = verify_quote(verified_notice.quote, verified_notice.page, pages)
        if not ok:
            unverified_count += 1
        verified_notice = verified_notice.model_copy(
            update={"verified": ok, "verification_status": status}
        )

    return policy.model_copy(
        update={
            "exclusions": verified_exclusions,
            "claim_notice_clause": verified_notice,
            "page_count": len(pages),
            "unverified_count": unverified_count,
        }
    )
