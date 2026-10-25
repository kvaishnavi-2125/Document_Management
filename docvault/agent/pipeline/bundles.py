from __future__ import annotations

import datetime
from pathlib import Path
from typing import Any

import fitz

from docvault.agent.core.database import get_connection, row_to_dict

CHECKLISTS = {
    "passport_application": {
        "id": "passport_application",
        "title": "Passport Application & Renewal",
        "description": "Ministry of External Affairs required documents for adult passport issue or re-issue.",
        "requirements": [
            {
                "slot": "identity_proof",
                "label": "Proof of Identity",
                "types": ["aadhaar_card", "pan_card", "voter_id", "driving_licence"],
                "mandatory": True,
            },
            {
                "slot": "dob_proof",
                "label": "Proof of Date of Birth",
                "types": ["birth_certificate", "marksheet", "pan_card", "aadhaar_card"],
                "mandatory": True,
            },
            {
                "slot": "address_proof",
                "label": "Proof of Present Address",
                "types": ["aadhaar_card", "electricity_bill", "passport", "bank_statement"],
                "mandatory": True,
            },
        ],
    },
    "home_loan": {
        "id": "home_loan",
        "title": "Home Loan Application",
        "description": "Standard banking checklist for home mortgage loan approval.",
        "requirements": [
            {
                "slot": "pan_card",
                "label": "PAN Card (Mandatory for KYC)",
                "types": ["pan_card"],
                "mandatory": True,
            },
            {
                "slot": "address_proof",
                "label": "Proof of Residence",
                "types": ["aadhaar_card", "electricity_bill", "passport"],
                "mandatory": True,
            },
            {
                "slot": "income_proof",
                "label": "Proof of Income",
                "types": ["salary_slip", "income_certificate", "form_16"],
                "mandatory": True,
            },
        ],
    },
    "bank_kyc": {
        "id": "bank_kyc",
        "title": "Bank Account KYC Update",
        "description": "Reserve Bank of India officially valid documents for customer verification.",
        "requirements": [
            {
                "slot": "primary_id",
                "label": "Primary Identity Document",
                "types": ["pan_card", "aadhaar_card", "passport"],
                "mandatory": True,
            },
            {
                "slot": "address_proof",
                "label": "Proof of Address (Utility or ID)",
                "types": ["aadhaar_card", "electricity_bill", "passport"],
                "mandatory": True,
            },
        ],
    },
    "college_admission": {
        "id": "college_admission",
        "title": "College & University Admission",
        "description": "Academic records and identity verification for institutional admissions.",
        "requirements": [
            {
                "slot": "academic_record",
                "label": "Academic Marksheet / Degree",
                "types": ["marksheet", "degree_certificate"],
                "mandatory": True,
            },
            {
                "slot": "student_id",
                "label": "Proof of Identity",
                "types": ["aadhaar_card", "pan_card", "passport"],
                "mandatory": True,
            },
            {
                "slot": "income_caste",
                "label": "Income or Category Certificate",
                "types": ["income_certificate", "caste_certificate"],
                "mandatory": False,
            },
        ],
    },
}


def list_application_checklists() -> list[dict[str, Any]]:
    return list(CHECKLISTS.values())


def evaluate_application_bundle(checklist_id: str) -> dict[str, Any]:
    if checklist_id not in CHECKLISTS:
        raise ValueError(f"Unknown application checklist: {checklist_id}")

    checklist = CHECKLISTS[checklist_id]
    with get_connection() as conn:
        doc_rows = conn.execute(
            """
            SELECT id, current_filename, document_type, status, current_path, expiry_date
            FROM documents
            WHERE status != 'removed'
            ORDER BY id DESC
            """
        ).fetchall()

    docs = [row_to_dict(r) for r in doc_rows]
    today_str = datetime.date.today().isoformat()

    slots_evaluation = []
    satisfied_count = 0
    used_document_ids = set()

    for req in checklist["requirements"]:
        allowed_types = set(req["types"])
        matched_doc = None
        for d in docs:
            if d["document_type"] in allowed_types and d["id"] not in used_document_ids:
                matched_doc = d
                used_document_ids.add(d["id"])
                break

        is_expiring = False
        if matched_doc and matched_doc.get("expiry_date"):
            exp = matched_doc["expiry_date"]
            if exp <= today_str:
                is_expiring = True

        status = "satisfied" if matched_doc else ("missing" if req["mandatory"] else "optional_missing")
        if matched_doc:
            satisfied_count += 1

        slots_evaluation.append({
            "slot": req["slot"],
            "label": req["label"],
            "mandatory": req["mandatory"],
            "allowed_types": req["types"],
            "status": status,
            "document": matched_doc,
            "is_expiring": is_expiring,
        })

    mandatory_slots = [s for s in slots_evaluation if s["mandatory"]]
    mandatory_satisfied = [s for s in mandatory_slots if s["status"] == "satisfied"]
    readiness_pct = int(round((len(mandatory_satisfied) / len(mandatory_slots)) * 100)) if mandatory_slots else 100

    return {
        "checklist_id": checklist_id,
        "title": checklist["title"],
        "description": checklist["description"],
        "readiness_percentage": readiness_pct,
        "is_ready": readiness_pct == 100,
        "slots": slots_evaluation,
        "total_documents_matched": satisfied_count,
    }


def generate_application_bundle_pdf(checklist_id: str, destination: Path) -> Path:
    eval_result = evaluate_application_bundle(checklist_id)
    satisfied_slots = [s for s in eval_result["slots"] if s["document"]]

    if not satisfied_slots:
        raise ValueError("Cannot generate bundle: none of the required documents are available in your vault.")

    bundle_doc = fitz.open()

    # 1. Create Clean Manifest Cover Page
    cover_page = bundle_doc.new_page(width=595.0, height=842.0)  # Standard A4
    today_str = datetime.date.today().strftime("%d %B %Y")

    # Header rectangle
    cover_page.draw_rect(fitz.Rect(0, 0, 595.0, 110.0), color=(0.14, 0.35, 0.33), fill=(0.14, 0.35, 0.33))
    cover_page.insert_textbox(
        fitz.Rect(36, 32, 550, 70),
        f"DOCVAULT APPLICATION BUNDLE\n{eval_result['title'].upper()}",
        fontsize=16.0,
        fontname="helv",
        color=(1.0, 1.0, 1.0),
    )
    cover_page.insert_textbox(
        fitz.Rect(36, 80, 550, 100),
        f"Generated: {today_str}  |  Readiness: {eval_result['readiness_percentage']}% Complete",
        fontsize=10.0,
        fontname="helv",
        color=(0.83, 0.94, 0.92),
    )

    # Manifest Content
    y_pos = 140.0
    cover_page.insert_textbox(
        fitz.Rect(36, y_pos, 550, y_pos + 30),
        "DOCUMENT MANIFEST & ENCLOSURES",
        fontsize=12.0,
        fontname="helv",
        color=(0.1, 0.1, 0.1),
    )
    y_pos += 30

    item_num = 1
    for slot in eval_result["slots"]:
        doc_info = slot["document"]
        if doc_info:
            status_text = "[AVAILABLE]"
            title_text = f"{item_num}. {slot['label']} ({doc_info['document_type'].replace('_', ' ').title()})"
            filename_text = f"   File: {doc_info['current_filename']}"
            item_num += 1
            text_color = (0.08, 0.45, 0.25)
        else:
            status_text = "[MISSING]"
            title_text = f"- {slot['label']} ({'Mandatory' if slot['mandatory'] else 'Optional'})"
            filename_text = "   Not uploaded yet"
            text_color = (0.75, 0.15, 0.15) if slot["mandatory"] else (0.5, 0.5, 0.5)

        cover_page.draw_rect(
            fitz.Rect(36, y_pos, 550, y_pos + 42),
            color=(0.9, 0.9, 0.9),
            fill=(0.98, 0.98, 0.99),
            width=0.5,
        )
        cover_page.insert_textbox(
            fitz.Rect(46, y_pos + 6, 440, y_pos + 38),
            f"{title_text}\n{filename_text}",
            fontsize=9.5,
            fontname="helv",
            color=(0.15, 0.15, 0.15),
        )
        cover_page.insert_textbox(
            fitz.Rect(450, y_pos + 12, 540, y_pos + 32),
            status_text,
            fontsize=9.0,
            fontname="helv",
            color=text_color,
        )
        y_pos += 50

    # 2. Append each satisfied document
    from docvault.agent.core.protection import create_plaintext_temporary, schedule_temporary_cleanup

    for slot in satisfied_slots:
        doc_info = slot["document"]
        src_path = Path(doc_info["current_path"])
        if not src_path.exists():
            continue

        temp_plain = create_plaintext_temporary(src_path)
        try:
            if temp_plain.suffix.lower() == ".pdf":
                doc_to_append = fitz.open(temp_plain)
                bundle_doc.insert_pdf(doc_to_append)
                doc_to_append.close()
            else:
                img_page = bundle_doc.new_page(width=595.0, height=842.0)
                img_page.insert_image(img_page.rect, filename=str(temp_plain))
        finally:
            schedule_temporary_cleanup(temp_plain)

    destination.parent.mkdir(parents=True, exist_ok=True)
    bundle_doc.save(destination, garbage=4, deflate=True)
    bundle_doc.close()

    return destination
