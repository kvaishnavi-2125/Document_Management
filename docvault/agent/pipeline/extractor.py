from __future__ import annotations

import re
from dataclasses import dataclass

from .validator import EMAIL_RE, PHONE_RE, validate_field


@dataclass
class ExtractedField:
    name: str
    value: str
    confidence: float
    validated: bool = False


LABEL_PATTERNS = {
    "name": r"(?:name|नाम)\s*[:\-]?\s*([A-Z][A-Za-z .]{2,80})",
    "father_name": r"(?:father'?s?\s*name|father)\s*[:\-]?\s*([A-Z][A-Za-z .]{2,80})",
    "date_of_birth": r"(?:date of birth|dob|birth)\s*[:\-]?\s*([0-9]{1,2}[\/\-.][0-9]{1,2}[\/\-.][0-9]{2,4}|[0-9]{4}[\/\-.][0-9]{1,2}[\/\-.][0-9]{1,2})",
    "date_of_expiry": r"(?:date of expiry|expiry|valid until)\s*[:\-]?\s*([0-9]{1,2}[\/\-.][0-9]{1,2}[\/\-.][0-9]{2,4})",
    "gender": r"\b(male|female|transgender|पुरुष|महिला)\b",
    "aadhaar_number": r"\b([2-9][0-9]{3}\s?[0-9]{4}\s?[0-9]{4})\b",
    "pan_number": r"\b([A-Z]{5}[0-9]{4}[A-Z])\b",
    "passport_number": r"\b([A-Z][0-9]{7})\b",
    "nationality": r"(?:nationality)\s*[:\-]?\s*([A-Za-z ]{3,40})",
    "roll_number": r"(?:roll\s*(?:no|number)?)\s*[:\-]?\s*([A-Z0-9\-\/]+)",
    "institution": r"(?:school|college|institution|university)\s*[:\-]?\s*([A-Za-z0-9 &,.'-]{3,90})",
    "examination": r"(?:examination|exam)\s*[:\-]?\s*([A-Za-z0-9 .-]{3,80})",
    "total": r"(?:total)\s*[:\-]?\s*([0-9]{2,4})",
    "percentage": r"(?:percentage|percent)\s*[:\-]?\s*([0-9]{1,3}(?:\.[0-9]+)?%?)",
    "result": r"\b(pass|passed|fail|failed|distinction|first class)\b",
    "year": r"\b(20[0-9]{2}|19[0-9]{2})\b",
    "invoice_number": r"(?:invoice\s*(?:no|number|#)?\s*[:\-]?\s*)([A-Z0-9\-\/]+)",
    "vendor": r"(?:vendor|from|seller)\s*[:\-]?\s*([A-Za-z0-9 &,.'-]{3,80})",
    "date": r"(?:date)\s*[:\-]?\s*([0-9]{1,2}[\/\-.][0-9]{1,2}[\/\-.][0-9]{2,4})",
    "total_amount": r"(?:total amount|grand total|amount due|total)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([0-9,]+(?:\.[0-9]{1,2})?)",
    "policy_number": r"(?:policy\s*(?:no|number)?)\s*[:\-]?\s*([A-Z0-9\-\/]+)",
    "holder_name": r"(?:holder|insured|policyholder)\s*[:\-]?\s*([A-Z][A-Za-z .]{2,80})",
    "start_date": r"(?:start date|from)\s*[:\-]?\s*([0-9]{1,2}[\/\-.][0-9]{1,2}[\/\-.][0-9]{2,4})",
    "expiry_date": r"(?:expiry date|to|valid till)\s*[:\-]?\s*([0-9]{1,2}[\/\-.][0-9]{1,2}[\/\-.][0-9]{2,4})",
    "customer_name": r"(?:customer name|consumer name|name)\s*[:\-]?\s*([A-Z][A-Za-z .]{2,80})",
    "provider": r"(?:provider|company|board)\s*[:\-]?\s*([A-Za-z0-9 &,.'-]{3,80})",
    "bill_number": r"(?:bill\s*(?:no|number)?)\s*[:\-]?\s*([A-Z0-9\-\/]+)",
    "bill_date": r"(?:bill date)\s*[:\-]?\s*([0-9]{1,2}[\/\-.][0-9]{1,2}[\/\-.][0-9]{2,4})",
    "amount": r"(?:amount|bill amount)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*([0-9,]+(?:\.[0-9]{1,2})?)",
    "due_date": r"(?:due date)\s*[:\-]?\s*([0-9]{1,2}[\/\-.][0-9]{1,2}[\/\-.][0-9]{2,4})",
}


def _first_line_name(text: str) -> str | None:
    for line in [line.strip() for line in text.splitlines() if line.strip()]:
        if 3 <= len(line) <= 80 and re.match(r"^[A-Z][A-Za-z .]+$", line) and not re.search(r"government|sample|synthetic|invoice|passport|income tax", line, re.I):
            return line
    return None


def extract_fields(document_type: str, text: str, expected_fields: list[str] | None = None) -> dict[str, ExtractedField]:
    fields: dict[str, ExtractedField] = {}
    wanted = expected_fields or list(LABEL_PATTERNS)
    for name in wanted:
        pattern = LABEL_PATTERNS.get(name)
        if not pattern:
            continue
        match = re.search(pattern, text, flags=re.I | re.M)
        if match:
            value = match.group(1).strip() if match.groups() else match.group(0).strip()
            normalized, valid = validate_field(name, value)
            fields[name] = ExtractedField(name, normalized or value, 0.88 if valid else 0.72, valid)
    if "name" in wanted and "name" not in fields:
        guessed = _first_line_name(text)
        if guessed:
            fields["name"] = ExtractedField("name", guessed, 0.55, True)
    if "student_name" in wanted and "student_name" not in fields:
        guessed = re.search(r"(?:student\s*name|candidate)\s*[:\-]?\s*([A-Z][A-Za-z .]{2,80})", text, re.I)
        value = guessed.group(1).strip() if guessed else _first_line_name(text)
        if value:
            fields["student_name"] = ExtractedField("student_name", value, 0.70, True)
    if "email" in wanted:
        match = EMAIL_RE.search(text)
        if match:
            fields["email"] = ExtractedField("email", match.group(0), 0.85, True)
    if "phone" in wanted:
        match = PHONE_RE.search(text)
        if match:
            fields["phone"] = ExtractedField("phone", match.group(0), 0.85, True)
    if document_type in {"ssc_marksheet", "hsc_marksheet", "college_marksheet"} and "subjects" not in fields:
        subject_lines = re.findall(r"\b(English|Hindi|Marathi|Math(?:s|ematics)?|Science|History|Geography|Physics|Chemistry|Biology)\b.*?([0-9]{2,3})", text, re.I)
        if subject_lines:
            fields["subjects"] = ExtractedField("subjects", "; ".join(f"{s}:{m}" for s, m in subject_lines), 0.70, True)
    return fields
