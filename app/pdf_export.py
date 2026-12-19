"""Multi-page watermarked PDF Claim Dossier generator (fpdf2, Latin-1 safe)."""

from __future__ import annotations

import re
from datetime import date

from fpdf import FPDF

from app.schemas import CaseRecord

_CHAR_REPLACEMENTS = {
    "\u2014": "-",   # em dash
    "\u2013": "-",   # en dash
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2026": "...",
    "\u20b9": "Rs.", # rupee sign
    "\u00a0": " ",
    "\u2022": "-",   # bullet
    "\u2713": "[OK]",
    "\u26a0": "[!]",
    "\u2192": "->",
}


def _pdf_safe(text: str | None) -> str:
    """Convert text safely to Latin-1 for standard Helvetica PDF fonts without crashing."""
    if not text:
        return ""
    out = str(text)
    for src, dst in _CHAR_REPLACEMENTS.items():
        out = out.replace(src, dst)
    # Strip any remaining non-Latin-1 glyphs (e.g. Devanagari/emoji) gracefully
    cleaned_chars: list[str] = []
    for ch in out:
        code = ord(ch)
        if ch in ("\n", "\r", "\t") or (32 <= code <= 126) or (160 <= code <= 255):
            cleaned_chars.append(ch)
    result = "".join(cleaned_chars)
    # Collapse excessive spaces left after stripping scripts on single lines
    result = re.sub(r"[ \t]{3,}", "  ", result)
    return result.strip()


def _fmt_date(val: str | None) -> str:
    if not val:
        return "[to be filled]"
    s = val.strip()[:10]
    if len(s) == 10 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}-{s[5:7]}-{s[0:4]}"
    return _pdf_safe(val)


class ClaimDossierPDF(FPDF):
    def __init__(self, policy_no: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.policy_no = _pdf_safe(policy_no) or "N/A"
        self.set_auto_page_break(auto=True, margin=18)
        self.alias_nb_pages()

    def header(self) -> None:
        # Subtle DRAFT watermark strip at top of every page
        self.set_fill_color(255, 243, 205)
        self.set_draw_color(217, 164, 6)
        self.set_text_color(102, 70, 0)
        self.set_font("Helvetica", "B", 8.5)
        self.cell(
            0,
            7,
            "DRAFT ONLY - REVIEW WITH YOUR INSURANCE BROKER BEFORE SENDING (NOT LEGAL ADVICE)",
            border=1,
            fill=True,
            align="C",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        # Diagonal light watermark
        with self.rotation(angle=35, x=105, y=155):
            self.set_text_color(235, 238, 242)
            self.set_font("Helvetica", "B", 42)
            self.set_xy(35, 145)
            self.cell(140, 20, "DRAFT ONLY", align="C")
        self.set_text_color(18, 32, 47)
        self.ln(4)

    def footer(self) -> None:
        self.set_y(-13)
        self.set_font("Helvetica", "", 8)
        self.set_text_color(95, 108, 123)
        self.cell(
            0,
            8,
            f"ClaimSaathi Compliance Dossier | Policy: {self.policy_no} | Page {self.page_no()}/{{nb}}",
            align="C",
        )

    def section_title(self, title: str) -> None:
        self.set_font("Helvetica", "B", 12)
        self.set_text_color(15, 41, 74)
        self.set_fill_color(238, 243, 250)
        self.cell(0, 8, _pdf_safe(title), border=0, fill=True, new_x="LMARGIN", new_y="NEXT")
        self.ln(2)
        self.set_text_color(18, 32, 47)

    def kv_line(self, key: str, value: str) -> None:
        self.set_font("Helvetica", "B", 9.5)
        self.cell(52, 6, _pdf_safe(key) + ":", new_x="RIGHT", new_y="TOP")
        self.set_font("Helvetica", "", 9.5)
        self.multi_cell(0, 6, _pdf_safe(value) or "[to be filled]", new_x="LMARGIN", new_y="NEXT")

    def body_block(self, text: str, font_size: float = 9.5) -> None:
        self.set_font("Helvetica", "", font_size)
        for line in (text or "").splitlines():
            safe = _pdf_safe(line)
            if not safe:
                self.ln(3)
            else:
                self.multi_cell(0, 5.2, safe, new_x="LMARGIN", new_y="NEXT")
        self.ln(2)


def build_claim_dossier_pdf(record: CaseRecord) -> bytes:
    """Build a multi-page broker-ready PDF Claim Dossier (every page watermarked DRAFT ONLY)."""
    pol = record.policy
    intake = record.intake
    checks = record.checks
    pack = record.claim_file

    policy_no = (pol.policy_number if pol else None) or "[to be filled]"
    pdf = ClaimDossierPDF(policy_no=policy_no)

    # PAGE 1: Cover, Policy Summary & Statutory Deadlines
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(15, 41, 74)
    pdf.cell(0, 10, "ClaimSaathi - WC Claim Dossier", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(70, 84, 106)
    pdf.cell(
        0,
        6,
        f"Prepared on: {date.today().strftime('%d-%m-%Y')} | Reference ID: {record.case_id[:8]} | Code on Social Security, 2020",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(4)

    pdf.section_title("1. Policy Overview & Key Terms")
    if pol:
        pdf.kv_line("Insurer", pol.insurer_name or "[to be filled]")
        pdf.kv_line("Policy Number", pol.policy_number or "[to be filled]")
        pdf.kv_line("Insured Name", pol.insured_name or "[to be filled]")
        pdf.kv_line("Insured Address", pol.insured_address or "[to be filled]")
        pdf.kv_line("Policy Period", f"{_fmt_date(pol.period_from)} to {_fmt_date(pol.period_to)}")
        pdf.kv_line(
            "Employees Covered",
            str(pol.employees_covered) if pol.employees_covered is not None else "[to be filled]",
        )
        pdf.kv_line(
            "Claim Notice Period",
            f"{pol.claim_notice_days} days" if pol.claim_notice_days is not None else "Check policy wording",
        )
        pdf.kv_line("Claim Contact", pol.claim_contact or "[to be filled]")
        if pol.extensions:
            pdf.kv_line("Extensions", ", ".join(pol.extensions))
    else:
        pdf.body_block("No policy PDF attached to this draft dossier.")

    pdf.ln(2)
    pdf.section_title("2. Incident Summary & Preliminary Verdict")
    if intake:
        pdf.kv_line("Worker Name", intake.worker_name or "[to be filled]")
        pdf.kv_line("Worker Age", str(intake.worker_age) if intake.worker_age is not None else "[to be filled]")
        pdf.kv_line("Job Role", intake.job_role or "[to be filled]")
        pdf.kv_line("Contract Worker", "Yes" if intake.is_contract_worker is True else ("No" if intake.is_contract_worker is False else "[to be filled]"))
        pdf.kv_line("Accident Date", _fmt_date(intake.accident_date))
        pdf.kv_line("Severity", intake.severity.upper())
        pdf.kv_line(
            "Expected Days Off",
            str(intake.expected_days_off) if intake.expected_days_off is not None else "[to be filled]",
        )
        pdf.kv_line("ESIC Covered", "Yes" if intake.esi_covered is True else ("No" if intake.esi_covered is False else "Unconfirmed"))
        pdf.kv_line("Hospital", intake.hospital_name or "[to be filled]")
        pdf.kv_line("Injury Summary", intake.injury_description_en or "[to be filled]")
    if checks:
        pdf.ln(2)
        pdf.kv_line("Preliminary Status", checks.coverage.upper().replace("_", " "))
        pdf.kv_line("Reasoning", checks.reasoning_en)
        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 6, "Statutory & Policy Deadlines:", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.2)
        for d in checks.deadlines:
            due = _fmt_date(d.due_date)
            rem = f"{d.days_remaining} day(s) left" if d.days_remaining is not None else "Date pending"
            pdf.multi_cell(
                0,
                5.2,
                _pdf_safe(f"- {d.label_en} | Due: {due} ({rem}) | Source: {d.source}"),
                new_x="LMARGIN",
                new_y="NEXT",
            )
        if checks.flags:
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 10)
            pdf.cell(0, 6, "Compliance Flags & Risk Warnings:", new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", "", 9.2)
            for f in checks.flags:
                pdf.multi_cell(
                    0,
                    5.2,
                    _pdf_safe(f"[{f.severity.upper()}] {f.message_en} (Source: {f.source})"),
                    new_x="LMARGIN",
                    new_y="NEXT",
                )

    # PAGE 2: Insurer Intimation Letter
    if pack and pack.intimation_letter_en:
        pdf.add_page()
        pdf.section_title("3. Draft Claim Intimation Letter to Insurer")
        pdf.body_block(pack.intimation_letter_en, font_size=9.5)

    # PAGE 3: Conditional Competent Authority Report (s.73)
    if pack and pack.authority_report and pack.authority_report.report_letter_en:
        pdf.add_page()
        pdf.section_title("4. Draft Notice to Competent Authority (s.73, Code on Social Security, 2020)")
        pdf.set_font("Helvetica", "I", 9)
        pdf.cell(
            0,
            6,
            "Format may differ by state; confirm with your broker before submitting.",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(2)
        pdf.body_block(pack.authority_report.report_letter_en, font_size=9.5)

    # PAGE 4: Printable Witness Statement & Factory Accident Register (English-structured forms)
    pdf.add_page()
    pdf.section_title("5. Witness Statement Form (Printable Draft)")
    est = ", ".join(p for p in ((pol.insured_name if pol else None), (pol.insured_address if pol else None)) if p) or "[to be filled]"
    witness_lines = [
        f"Policy No.: {policy_no}",
        "1. Witness Full Name: [to be filled]",
        "2. Mobile Number & Address: [to be filled]",
        "3. Relation / Designation to Worker: [to be filled]",
        f"4. Injured Worker Name & Role: {(intake.worker_name if intake and intake.worker_name else '[to be filled]')} ({(intake.job_role if intake and intake.job_role else '[to be filled]')})",
        f"5. Accident Date & Time: {_fmt_date(intake.accident_date if intake else None)} | {(intake.accident_time if intake and intake.accident_time else '[to be filled]')}",
        f"6. Place of Incident: {est if (intake and intake.on_premises is True) else '[to be filled]'}",
        f"7. Hospital / Clinic: {(intake.hospital_name if intake and intake.hospital_name else '[to be filled]')}",
        "8. What I saw (factual statement): [to be filled] ___________________________________",
        "9. Immediate action taken (first aid / hospital): [to be filled] _____________________",
        "Declaration: I confirm the facts stated above are true to the best of my knowledge.",
        "Date: [to be filled]        Place: [to be filled]",
        "Witness Signature: ____________________________   Name: [to be filled]",
    ]
    pdf.body_block("\n".join(witness_lines), font_size=9.5)
    pdf.ln(4)

    pdf.section_title("6. Factory Accident Register Entry (OSH Compliance Draft)")
    emp_type = (
        "Contract Labour (Check s.85 Contractor Extension)"
        if (intake and (intake.is_contract_worker is True or "contract_worker" in {f.lower() for f in intake.suspected_factors}))
        else ("Direct Payroll Employee" if (intake and intake.is_contract_worker is False) else "[to be filled] (Direct / Contract)")
    )
    reg_lines = [
        f"Establishment: {est}",
        f"Policy No.: {policy_no} | Serial No.: [to be filled]",
        f"Accident Date & Time: {_fmt_date(intake.accident_date if intake else None)} | {(intake.accident_time if intake and intake.accident_time else '[to be filled]')}",
        f"Worker Name / Age: {(intake.worker_name if intake and intake.worker_name else '[to be filled]')} / {(str(intake.worker_age) if intake and intake.worker_age is not None else '[to be filled]')}",
        f"Department & Role: {(intake.job_role if intake and intake.job_role else '[to be filled]')}",
        f"Employment Type: {emp_type}",
        f"Nature of Injury: {(intake.injury_description_en if intake and intake.injury_description_en else '[to be filled]')}",
        f"Hospital / Treatment: {(intake.hospital_name if intake and intake.hospital_name else '[to be filled]')}",
        f"Expected Days Off Work: {(str(intake.expected_days_off) if intake and intake.expected_days_off is not None else '[to be filled]')}",
        "Witness Name: [to be filled] | First-Aid / Safety Action: [to be filled]",
        "s.73 Notice Ref. (if death or serious injury >20 days/fracture): [to be filled]",
        "Entry Date: [to be filled]     Safety Officer / Manager Signature: ____________________",
    ]
    pdf.body_block("\n".join(reg_lines), font_size=9.5)

    # Checklist & Consistency Warnings
    if pack and (pack.document_checklist or record.consistency_warnings):
        pdf.ln(3)
        pdf.section_title("7. Document Checklist & Consistency Audit")
        if pack.document_checklist:
            pdf.set_font("Helvetica", "", 9.2)
            for item in pack.document_checklist:
                mark = "[X]" if item.checked else "[ ]"
                extra = f" (Matched: {item.matched_doc_type})" if item.matched_doc_type else ""
                pdf.multi_cell(
                    0,
                    5.2,
                    _pdf_safe(f"{mark} {item.doc_en}{extra}"),
                    new_x="LMARGIN",
                    new_y="NEXT",
                )
        if record.consistency_warnings:
            pdf.ln(3)
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.set_text_color(140, 70, 0)
            pdf.cell(0, 6, "Consistency Mismatch Warnings (Resolve before sending):", new_x="LMARGIN", new_y="NEXT")
            pdf.set_text_color(18, 32, 47)
            pdf.set_font("Helvetica", "", 9)
            for w in record.consistency_warnings:
                pdf.multi_cell(
                    0,
                    5,
                    _pdf_safe(
                        f"- {w.field.upper()}: Incident says '{w.incident_value}' vs Document ({w.doc_type}) says '{w.document_value}'"
                    ),
                    new_x="LMARGIN",
                    new_y="NEXT",
                )

    raw = pdf.output()
    return bytes(raw)
