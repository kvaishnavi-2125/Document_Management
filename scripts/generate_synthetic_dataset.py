"""
DocVault Synthetic Dataset Generator
Generates realistic, standard-format Indian personal documents across 4 lifecycle age groups:
1. Minors / School Students (Ages 5 - 15)
2. College Students / Young Adults (Ages 18 - 23)
3. Working Professionals (Ages 28 - 52)
4. Senior Citizens / Pensioners (Ages 62 - 78)

Supports physical dimensions:
- ISO/IEC 7810 ID-1 (85.60 x 53.98 mm -> 242.65 x 153.02 pt)
- ISO 216 A4 (210.0 x 297.0 mm -> 595.28 x 841.89 pt)
- Standard Passport Booklet (88.0 x 125.0 mm -> 249.45 x 354.33 pt)

Includes realistic regex-compliant fields, upcoming expiry dates (1-Month & 3-Month windows),
and structured CSV manifest for Capstone evaluation.
"""

from __future__ import annotations

import csv
import datetime
from pathlib import Path
from typing import Any

import fitz  # PyMuPDF

ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "data" / "synthetic_dataset"

# ISO Dimensions in Points (72 pt per inch)
ID1_WIDTH, ID1_HEIGHT = 242.65, 153.02
A4_WIDTH, A4_HEIGHT = 595.28, 841.89
PASSPORT_WIDTH, PASSPORT_HEIGHT = 249.45, 354.33


def _draw_rect_box(page: fitz.Page, rect: fitz.Rect, border_color=(0.2, 0.3, 0.4), fill_color=None, width=1.0):
    page.draw_rect(rect, color=border_color, fill=fill_color, width=width)


# ---------------------------------------------------------------------------
# Document Generators (ID-1 Cards)
# ---------------------------------------------------------------------------

def create_aadhaar_card(dest: Path, name: str, dob: str, gender: str, uid: str, is_minor: bool = False) -> None:
    doc = fitz.open()
    page = doc.new_page(width=ID1_WIDTH, height=ID1_HEIGHT)
    
    bg_color = (0.92, 0.96, 0.99) if is_minor else (0.98, 0.98, 0.99)
    _draw_rect_box(page, fitz.Rect(4, 4, ID1_WIDTH - 4, ID1_HEIGHT - 4), border_color=(0.15, 0.38, 0.61), fill_color=bg_color, width=1.2)
    
    # Tricolor Header
    page.draw_rect(fitz.Rect(6, 6, ID1_WIDTH - 6, 10), fill=(1.0, 0.6, 0.2))
    page.draw_rect(fitz.Rect(6, 10, ID1_WIDTH - 6, 14), fill=(1.0, 1.0, 1.0))
    page.draw_rect(fitz.Rect(6, 14, ID1_WIDTH - 6, 18), fill=(0.1, 0.5, 0.2))
    
    header_title = "GOVERNMENT OF INDIA  |  भारत सरकार"
    sub_title = "भारतीय विशिष्ट पहचान प्राधिकरण  |  UIDAI" if not is_minor else "बाल आधार  |  BAAL AADHAAR (UIDAI)"
    page.insert_textbox(fitz.Rect(8, 20, ID1_WIDTH - 8, 38), f"{header_title}\n{sub_title}", fontsize=6.5, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.1, 0.2, 0.3))

    photo_rect = fitz.Rect(12, 44, 52, 94)
    _draw_rect_box(page, photo_rect, border_color=(0.4, 0.5, 0.6), fill_color=(0.88, 0.91, 0.94))
    page.insert_textbox(photo_rect, "\n\nPHOTO\n" + ("(MINOR)" if is_minor else ""), fontsize=6, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.4, 0.4, 0.5))

    details_rect = fitz.Rect(58, 42, ID1_WIDTH - 12, 102)
    details_text = (
        f"Name / नाव: {name}\n"
        f"DOB / जन्म तारीख: {dob}\n"
        f"Gender / लिंग: {gender}\n"
        f"{'Guardian: Required' if is_minor else 'Enrollment: 2012/88219/04812'}"
    )
    page.insert_textbox(details_rect, details_text, fontsize=7.2, fontname="helv", color=(0.08, 0.12, 0.18))

    uid_rect = fitz.Rect(10, 106, ID1_WIDTH - 10, 126)
    page.insert_textbox(uid_rect, uid, fontsize=12.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.7, 0.1, 0.1))

    page.draw_rect(fitz.Rect(6, ID1_HEIGHT - 18, ID1_WIDTH - 6, ID1_HEIGHT - 6), fill=(0.15, 0.38, 0.61))
    page.insert_textbox(fitz.Rect(8, ID1_HEIGHT - 17, ID1_WIDTH - 8, ID1_HEIGHT - 7), "मेरा आधार, मेरी पहचान", fontsize=6.5, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_pan_card(dest: Path, name: str, father_name: str, dob: str, pan: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=ID1_WIDTH, height=ID1_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(4, 4, ID1_WIDTH - 4, ID1_HEIGHT - 4), border_color=(0.1, 0.4, 0.5), fill_color=(0.94, 0.98, 0.99), width=1.2)
    
    page.draw_rect(fitz.Rect(5, 5, ID1_WIDTH - 5, 26), fill=(0.14, 0.45, 0.55))
    header_text = "INCOME TAX DEPARTMENT  |  आयकर विभाग\nGOVT. OF INDIA  |  भारत सरकार"
    page.insert_textbox(fitz.Rect(8, 6, ID1_WIDTH - 8, 25), header_text, fontsize=6.5, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    page.insert_textbox(fitz.Rect(10, 28, ID1_WIDTH - 10, 38), "Permanent Account Number Card / स्थायी लेखा संख्या कार्ड", fontsize=5.8, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.1, 0.3, 0.4))

    photo_rect = fitz.Rect(12, 42, 54, 94)
    _draw_rect_box(page, photo_rect, border_color=(0.4, 0.5, 0.6), fill_color=(0.88, 0.92, 0.94))
    page.insert_textbox(photo_rect, "\n\nPHOTO\nSIGN", fontsize=6, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.4, 0.4, 0.5))

    details_rect = fitz.Rect(60, 40, ID1_WIDTH - 10, 102)
    details_text = (
        f"Name / नाम:\n{name.upper()}\n"
        f"Father's Name / पिता का नाम:\n{father_name.upper()}\n"
        f"Date of Birth / जन्म तारीख: {dob}"
    )
    page.insert_textbox(details_rect, details_text, fontsize=6.8, fontname="helv", color=(0.08, 0.12, 0.18))

    pan_rect = fitz.Rect(12, 106, ID1_WIDTH - 12, 128)
    _draw_rect_box(page, pan_rect, border_color=(0.1, 0.4, 0.5), fill_color=(1.0, 1.0, 1.0), width=1.0)
    page.insert_textbox(pan_rect, f"PAN: {pan}", fontsize=11.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.05, 0.15, 0.3))

    page.insert_textbox(fitz.Rect(10, 132, ID1_WIDTH - 10, 146), "Scan QR to verify card authenticity • Issued by Income Tax Department", fontsize=5.5, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.4, 0.5, 0.6))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_driving_license(dest: Path, name: str, dob: str, dl_no: str, expiry_date: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=ID1_WIDTH, height=ID1_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(4, 4, ID1_WIDTH - 4, ID1_HEIGHT - 4), border_color=(0.5, 0.35, 0.1), fill_color=(0.99, 0.98, 0.94), width=1.2)
    
    page.draw_rect(fitz.Rect(5, 5, ID1_WIDTH - 5, 24), fill=(0.45, 0.32, 0.12))
    page.insert_textbox(fitz.Rect(6, 6, ID1_WIDTH - 6, 23), "UNION OF INDIA  |  DRIVING LICENCE\nMAHARASHTRA MOTOR VEHICLES DEPT", fontsize=6.5, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    photo_rect = fitz.Rect(12, 32, 52, 84)
    _draw_rect_box(page, photo_rect, border_color=(0.5, 0.4, 0.2), fill_color=(0.92, 0.90, 0.85))
    page.insert_textbox(photo_rect, "\n\nPHOTO\nDL", fontsize=6, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.4, 0.4, 0.4))

    details_rect = fitz.Rect(58, 30, ID1_WIDTH - 8, 108)
    details = (
        f"DL No: {dl_no}\n"
        f"Name: {name}\n"
        f"DOB: {dob}  •  Blood: O+\n"
        f"Cov: MCWG, LMV\n"
        f"Issued: RTO PUNE (MH-12)\n"
        f"Valid Till: {expiry_date}"
    )
    page.insert_textbox(details_rect, details, fontsize=6.8, fontname="helv", color=(0.1, 0.1, 0.1))

    page.draw_rect(fitz.Rect(5, ID1_HEIGHT - 20, ID1_WIDTH - 5, ID1_HEIGHT - 5), fill=(0.92, 0.90, 0.85))
    page.insert_textbox(fitz.Rect(8, ID1_HEIGHT - 18, ID1_WIDTH - 8, ID1_HEIGHT - 6), f"AUTHORISED TO DRIVE THROUGHOUT INDIA  |  EXPIRY: {expiry_date}", fontsize=6.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.3, 0.2, 0.1))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_voter_id(dest: Path, name: str, relation_name: str, epic_no: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=ID1_WIDTH, height=ID1_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(4, 4, ID1_WIDTH - 4, ID1_HEIGHT - 4), border_color=(0.2, 0.35, 0.2), fill_color=(0.96, 0.99, 0.96), width=1.2)
    
    page.draw_rect(fitz.Rect(5, 5, ID1_WIDTH - 5, 24), fill=(0.18, 0.42, 0.22))
    page.insert_textbox(fitz.Rect(6, 6, ID1_WIDTH - 6, 23), "ELECTION COMMISSION OF INDIA\nभारत निर्वाचन आयोग - ELECTOR PHOTO IDENTITY CARD", fontsize=6.2, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    page.insert_textbox(fitz.Rect(10, 26, ID1_WIDTH - 10, 38), f"EPIC NO: {epic_no}", fontsize=8.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.1, 0.4, 0.15))

    photo_rect = fitz.Rect(12, 40, 52, 94)
    _draw_rect_box(page, photo_rect, border_color=(0.3, 0.5, 0.3), fill_color=(0.90, 0.94, 0.90))
    page.insert_textbox(photo_rect, "\n\nPHOTO\nEPIC", fontsize=6, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.3, 0.4, 0.3))

    details_rect = fitz.Rect(58, 40, ID1_WIDTH - 10, 114)
    details = (
        f"Elector Name: {name}\n"
        f"Father/Husband Name: {relation_name}\n"
        f"Gender: MALE/FEMALE\n"
        f"Assembly Constituency: 208-Vadgaon Sheri\n"
        f"District: Pune, Maharashtra"
    )
    page.insert_textbox(details_rect, details, fontsize=6.8, fontname="helv", color=(0.1, 0.15, 0.1))

    page.insert_textbox(fitz.Rect(10, 126, ID1_WIDTH - 10, 144), "Electoral Registration Officer  •  Facsimile Signature", fontsize=5.8, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.3, 0.4, 0.3))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_senior_citizen_id(dest: Path, name: str, dob: str, card_no: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=ID1_WIDTH, height=ID1_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(4, 4, ID1_WIDTH - 4, ID1_HEIGHT - 4), border_color=(0.45, 0.25, 0.55), fill_color=(0.98, 0.95, 0.99), width=1.2)
    
    page.draw_rect(fitz.Rect(5, 5, ID1_WIDTH - 5, 26), fill=(0.42, 0.20, 0.52))
    page.insert_textbox(fitz.Rect(6, 6, ID1_WIDTH - 6, 25), "GOVERNMENT OF MAHARASHTRA\nSENIOR CITIZEN IDENTITY CARD (ज्येष्ठ नागरिक ओळखपत्र)", fontsize=6.2, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    photo_rect = fitz.Rect(12, 38, 52, 94)
    _draw_rect_box(page, photo_rect, border_color=(0.5, 0.3, 0.6), fill_color=(0.92, 0.88, 0.94))
    page.insert_textbox(photo_rect, "\n\nPHOTO\nSR CITIZEN", fontsize=6, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.4, 0.3, 0.5))

    details_rect = fitz.Rect(58, 38, ID1_WIDTH - 8, 105)
    details = (
        f"Card No: {card_no}\n"
        f"Name: {name}\n"
        f"Date of Birth: {dob}\n"
        f"Age: 65+ Years\n"
        f"Blood Group: B+  •  Emergency: 9822019482\n"
        f"Address: Pune, Maharashtra"
    )
    page.insert_textbox(details_rect, details, fontsize=6.8, fontname="helv", color=(0.15, 0.1, 0.2))

    page.insert_textbox(fitz.Rect(8, 126, ID1_WIDTH - 8, 145), "Eligible for Senior Citizen Concessions (Railways, Air, Healthcare)", fontsize=5.8, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.4, 0.2, 0.5))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_college_id(dest: Path, name: str, roll_no: str, college: str, branch: str, valid_till: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=ID1_WIDTH, height=ID1_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(4, 4, ID1_WIDTH - 4, ID1_HEIGHT - 4), border_color=(0.1, 0.3, 0.6), fill_color=(0.97, 0.98, 1.0), width=1.2)
    
    page.draw_rect(fitz.Rect(5, 5, ID1_WIDTH - 5, 26), fill=(0.1, 0.3, 0.6))
    page.insert_textbox(fitz.Rect(6, 6, ID1_WIDTH - 6, 25), college.upper() + "\nSTUDENT IDENTITY CARD", fontsize=6.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    photo_rect = fitz.Rect(12, 34, 52, 92)
    _draw_rect_box(page, photo_rect, border_color=(0.4, 0.5, 0.7), fill_color=(0.9, 0.93, 0.97))
    page.insert_textbox(photo_rect, "\n\nPHOTO\nSTUDENT", fontsize=6, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.4, 0.4, 0.6))

    details_rect = fitz.Rect(58, 32, ID1_WIDTH - 8, 110)
    details = (
        f"Name: {name}\n"
        f"PRN / Roll No: {roll_no}\n"
        f"Branch: {branch}\n"
        f"Blood Group: B+\n"
        f"Valid Until: {valid_till}"
    )
    page.insert_textbox(details_rect, details, fontsize=6.8, fontname="helv", color=(0.1, 0.15, 0.2))

    page.draw_rect(fitz.Rect(5, ID1_HEIGHT - 18, ID1_WIDTH - 5, ID1_HEIGHT - 5), fill=(0.9, 0.93, 0.97))
    page.insert_textbox(fitz.Rect(8, ID1_HEIGHT - 16, ID1_WIDTH - 8, ID1_HEIGHT - 6), "ISSUED BY OFFICE OF DEAN ACADEMICS  •  NON-TRANSFERABLE", fontsize=5.3, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.2, 0.3, 0.5))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_school_id(dest: Path, name: str, roll_no: str, school: str, std: str, valid_till: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=ID1_WIDTH, height=ID1_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(4, 4, ID1_WIDTH - 4, ID1_HEIGHT - 4), border_color=(0.15, 0.45, 0.3), fill_color=(0.96, 0.99, 0.97), width=1.2)
    
    page.draw_rect(fitz.Rect(5, 5, ID1_WIDTH - 5, 26), fill=(0.15, 0.45, 0.3))
    page.insert_textbox(fitz.Rect(6, 6, ID1_WIDTH - 6, 25), school.upper() + "\nSTUDENT IDENTITY CARD", fontsize=6.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    photo_rect = fitz.Rect(12, 34, 52, 92)
    _draw_rect_box(page, photo_rect, border_color=(0.3, 0.5, 0.4), fill_color=(0.88, 0.94, 0.90))
    page.insert_textbox(photo_rect, "\n\nPHOTO\nSCHOOL", fontsize=6, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.3, 0.4, 0.3))

    details_rect = fitz.Rect(58, 32, ID1_WIDTH - 8, 110)
    details = (
        f"Student: {name}\n"
        f"Roll No: {roll_no}\n"
        f"Standard / Div: {std}\n"
        f"Emergency: 9823019842\n"
        f"Academic Year: {valid_till}"
    )
    page.insert_textbox(details_rect, details, fontsize=7.0, fontname="helv", color=(0.1, 0.2, 0.15))

    page.draw_rect(fitz.Rect(5, ID1_HEIGHT - 18, ID1_WIDTH - 5, ID1_HEIGHT - 5), fill=(0.88, 0.94, 0.90))
    page.insert_textbox(fitz.Rect(8, ID1_HEIGHT - 16, ID1_WIDTH - 8, ID1_HEIGHT - 6), "SIGNATURE OF PRINCIPAL  •  VALID FOR CURRENT SESSION", fontsize=5.3, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.2, 0.4, 0.25))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_ayushman_card(dest: Path, name: str, abha_no: str, pmjay_id: str, dob: str, gender: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=ID1_WIDTH, height=ID1_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(4, 4, ID1_WIDTH - 4, ID1_HEIGHT - 4), border_color=(0.8, 0.4, 0.1), fill_color=(1.0, 0.98, 0.95), width=1.2)
    
    page.draw_rect(fitz.Rect(5, 5, ID1_WIDTH - 5, 26), fill=(0.85, 0.35, 0.1))
    page.insert_textbox(fitz.Rect(6, 6, ID1_WIDTH - 6, 25), "NATIONAL HEALTH AUTHORITY  •  GOVT OF INDIA\nआयुष्मान भारत - AYUSHMAN CARD (PM-JAY)", fontsize=6.2, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    photo_rect = fitz.Rect(12, 34, 52, 92)
    _draw_rect_box(page, photo_rect, border_color=(0.7, 0.5, 0.3), fill_color=(0.95, 0.92, 0.88))
    page.insert_textbox(photo_rect, "\n\nPHOTO\nPM-JAY", fontsize=6, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.5, 0.4, 0.3))

    details_rect = fitz.Rect(58, 32, ID1_WIDTH - 8, 110)
    details = (
        f"Name: {name}\n"
        f"ABHA No: {abha_no}\n"
        f"PM-JAY ID: {pmjay_id}\n"
        f"DOB: {dob}  •  {gender}\n"
        f"Coverage: 5 Lakhs / Family / Year"
    )
    page.insert_textbox(details_rect, details, fontsize=6.8, fontname="helv", color=(0.15, 0.1, 0.05))

    page.draw_rect(fitz.Rect(5, ID1_HEIGHT - 18, ID1_WIDTH - 5, ID1_HEIGHT - 5), fill=(0.85, 0.35, 0.1))
    page.insert_textbox(fitz.Rect(8, ID1_HEIGHT - 16, ID1_WIDTH - 8, ID1_HEIGHT - 6), "5 लाख तक का मुफ्त उपचार  •  TOLL FREE: 14555", fontsize=6.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_passport(dest: Path, name: str, surname: str, dob: str, passport_no: str, expiry_date: str) -> None:
    doc = fitz.open()
    w, h = PASSPORT_WIDTH, PASSPORT_HEIGHT
    page = doc.new_page(width=w, height=h)
    
    _draw_rect_box(page, fitz.Rect(4, 4, w - 4, h - 4), border_color=(0.1, 0.2, 0.4), fill_color=(0.98, 0.98, 0.96), width=1.2)
    
    page.draw_rect(fitz.Rect(5, 5, w - 5, 30), fill=(0.12, 0.24, 0.44))
    header = "REPUBLIC OF INDIA  •  भारत गणराज्य\nPASSPORT  •  पासपोर्ट"
    page.insert_textbox(fitz.Rect(6, 7, w - 6, 29), header, fontsize=7.2, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    page.insert_textbox(fitz.Rect(10, 34, w - 10, 48), f"Type: P  |  Code: IND  |  Passport No: {passport_no}", fontsize=7.5, fontname="helv", color=(0.2, 0.2, 0.3))

    photo_rect = fitz.Rect(12, 54, 68, 128)
    _draw_rect_box(page, photo_rect, border_color=(0.3, 0.4, 0.5), fill_color=(0.9, 0.92, 0.94))
    page.insert_textbox(photo_rect, "\n\n\nPHOTO\nPASSPORT", fontsize=7, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.3, 0.3, 0.4))

    details_rect = fitz.Rect(74, 52, w - 10, 185)
    details = (
        f"Surname: {surname.upper()}\n"
        f"Given Name(s): {name.upper()}\n"
        f"Nationality: INDIAN\n"
        f"Sex: M\n"
        f"Date of Birth: {dob}\n"
        f"Place of Birth: PUNE, MAHARASHTRA\n"
        f"Place of Issue: PUNE\n"
        f"Date of Issue: 2017-01-10\n"
        f"Date of Expiry: {expiry_date}"
    )
    page.insert_textbox(details_rect, details, fontsize=7.8, fontname="helv", color=(0.05, 0.1, 0.15))

    clean_surname = surname.upper().replace(" ", "")
    clean_name = name.upper().replace(" ", "")
    mrz_l1 = f"P<IND{clean_surname}<<{clean_name}"[:44].ljust(44, "<")
    mrz_l2 = f"{passport_no}4IND9004143M{expiry_date.replace('-', '')[2:]}8<<<<<<<<<<<<<<<04"[:44].ljust(44, "<")
    
    page.draw_rect(fitz.Rect(8, h - 56, w - 8, h - 8), fill=(0.93, 0.94, 0.96))
    page.insert_textbox(fitz.Rect(12, h - 52, w - 12, h - 10), f"{mrz_l1}\n{mrz_l2}", fontsize=9.0, fontname="courier", align=fitz.TEXT_ALIGN_CENTER, color=(0.1, 0.1, 0.1))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


# ---------------------------------------------------------------------------
# Document Generators (A4 Size)
# ---------------------------------------------------------------------------

def create_marksheet_10th(dest: Path, name: str, roll_no: str, year: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.15, 0.35, 0.55), width=1.5)
    _draw_rect_box(page, fitz.Rect(30, 30, A4_WIDTH - 30, A4_HEIGHT - 30), border_color=(0.15, 0.35, 0.55), width=0.5)

    page.draw_rect(fitz.Rect(31, 31, A4_WIDTH - 31, 105), fill=(0.12, 0.28, 0.48))
    header_text = (
        "MAHARASHTRA STATE BOARD OF SECONDARY AND HIGHER SECONDARY EDUCATION, PUNE\n"
        "SECONDARY SCHOOL CERTIFICATE (S.S.C.) EXAMINATION - STATEMENT OF MARKS\n"
        f"MARCH - {year}"
    )
    page.insert_textbox(fitz.Rect(35, 38, A4_WIDTH - 35, 100), header_text, fontsize=10.5, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    info_rect = fitz.Rect(40, 115, A4_WIDTH - 40, 190)
    info_text = (
        f"DIVISIONAL BOARD: PUNE                  SEAT NUMBER: {roll_no}\n"
        f"CENTRE NO: 0214 (PIMPRI-CHINCHWAD)      SCHOOL CODE: 11.16.038\n"
        f"CANDIDATE'S FULL NAME: {name.upper()}\n"
        f"MOTHER'S NAME: SUNITA"
    )
    page.insert_textbox(info_rect, info_text, fontsize=9.0, fontname="helv", color=(0.1, 0.15, 0.2))

    y_start = 200
    page.draw_rect(fitz.Rect(40, y_start, A4_WIDTH - 40, y_start + 25), fill=(0.88, 0.92, 0.96))
    page.insert_textbox(fitz.Rect(45, y_start + 5, 200, y_start + 20), "SUBJECT TITLE", fontsize=9.0, fontname="helv")
    page.insert_textbox(fitz.Rect(250, y_start + 5, 330, y_start + 20), "MAX MARKS", fontsize=9.0, fontname="helv")
    page.insert_textbox(fitz.Rect(370, y_start + 5, 450, y_start + 20), "MIN MARKS", fontsize=9.0, fontname="helv")
    page.insert_textbox(fitz.Rect(480, y_start + 5, 550, y_start + 20), "OBTAINED", fontsize=9.0, fontname="helv")

    subjects = [
        ("01 ENGLISH (FIRST LANGUAGE)", "100", "35", "92"),
        ("02 MARATHI (SECOND LANGUAGE)", "100", "35", "95"),
        ("15 MATHEMATICS & STATS", "100", "35", "98"),
        ("72 SCIENCE & TECHNOLOGY", "100", "35", "94"),
        ("85 SOCIAL SCIENCES", "100", "35", "93"),
    ]

    curr_y = y_start + 25
    for sub, mx, mn, ob in subjects:
        page.draw_rect(fitz.Rect(40, curr_y, A4_WIDTH - 40, curr_y + 22), color=(0.8, 0.85, 0.9), width=0.5)
        page.insert_textbox(fitz.Rect(45, curr_y + 4, 220, curr_y + 20), sub, fontsize=8.5, fontname="helv")
        page.insert_textbox(fitz.Rect(260, curr_y + 4, 320, curr_y + 20), mx, fontsize=8.5, fontname="helv")
        page.insert_textbox(fitz.Rect(380, curr_y + 4, 440, curr_y + 20), mn, fontsize=8.5, fontname="helv")
        page.insert_textbox(fitz.Rect(500, curr_y + 4, 550, curr_y + 20), ob, fontsize=9.0, fontname="helv")
        curr_y += 22

    summary_rect = fitz.Rect(40, curr_y + 20, A4_WIDTH - 40, curr_y + 80)
    _draw_rect_box(page, summary_rect, border_color=(0.15, 0.35, 0.55), fill_color=(0.95, 0.98, 1.0))
    summary_text = (
        "GRAND TOTAL: 472 / 500  (FOUR HUNDRED AND SEVENTY TWO)\n"
        "PERCENTAGE: 94.40%    |    RESULT: PASS WITH DISTINCTION\n"
        f"Date of Declaration: 12-JUNE-{year}"
    )
    page.insert_textbox(fitz.Rect(50, curr_y + 28, A4_WIDTH - 50, curr_y + 75), summary_text, fontsize=10.0, fontname="helv", color=(0.1, 0.25, 0.45))

    page.insert_textbox(fitz.Rect(A4_WIDTH - 220, A4_HEIGHT - 80, A4_WIDTH - 50, A4_HEIGHT - 40), "Divisional Secretary\nMaharashtra State Board, Pune", fontsize=8.5, fontname="helv", align=fitz.TEXT_ALIGN_RIGHT)

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_marksheet_12th(dest: Path, name: str, roll_no: str, year: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.15, 0.35, 0.55), width=1.5)
    _draw_rect_box(page, fitz.Rect(30, 30, A4_WIDTH - 30, A4_HEIGHT - 30), border_color=(0.15, 0.35, 0.55), width=0.5)

    page.draw_rect(fitz.Rect(31, 31, A4_WIDTH - 31, 105), fill=(0.12, 0.28, 0.48))
    header_text = (
        "MAHARASHTRA STATE BOARD OF SECONDARY AND HIGHER SECONDARY EDUCATION, PUNE\n"
        "HIGHER SECONDARY CERTIFICATE (H.S.C.) EXAMINATION - STATEMENT OF MARKS\n"
        f"SCIENCE STREAM (MARCH {year})"
    )
    page.insert_textbox(fitz.Rect(35, 38, A4_WIDTH - 35, 100), header_text, fontsize=10.5, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0))

    info_rect = fitz.Rect(40, 115, A4_WIDTH - 40, 190)
    info_text = (
        f"DIVISIONAL BOARD: PUNE                  SEAT NUMBER: {roll_no}\n"
        f"CENTRE NO: 0214 (PIMPRI-CHINCHWAD)      COLLEGE CODE: 11.16.038\n"
        f"CANDIDATE'S FULL NAME: {name.upper()}\n"
        "STREAM: GENERAL SCIENCE WITH INFORMATION TECHNOLOGY"
    )
    page.insert_textbox(info_rect, info_text, fontsize=9.0, fontname="helv", color=(0.1, 0.15, 0.2))

    y_start = 200
    page.draw_rect(fitz.Rect(40, y_start, A4_WIDTH - 40, y_start + 25), fill=(0.88, 0.92, 0.96))
    page.insert_textbox(fitz.Rect(45, y_start + 5, 200, y_start + 20), "SUBJECT TITLE", fontsize=9.0, fontname="helv")
    page.insert_textbox(fitz.Rect(250, y_start + 5, 330, y_start + 20), "MAX MARKS", fontsize=9.0, fontname="helv")
    page.insert_textbox(fitz.Rect(370, y_start + 5, 450, y_start + 20), "MIN MARKS", fontsize=9.0, fontname="helv")
    page.insert_textbox(fitz.Rect(480, y_start + 5, 550, y_start + 20), "OBTAINED", fontsize=9.0, fontname="helv")

    subjects = [
        ("01 ENGLISH", "100", "35", "91"),
        ("40 PHYSICS", "100", "35", "95"),
        ("41 CHEMISTRY", "100", "35", "94"),
        ("42 MATHEMATICS & STATISTICS", "100", "35", "99"),
        ("97 INFORMATION TECHNOLOGY", "100", "35", "98"),
    ]

    curr_y = y_start + 25
    for sub, mx, mn, ob in subjects:
        page.draw_rect(fitz.Rect(40, curr_y, A4_WIDTH - 40, curr_y + 22), color=(0.8, 0.85, 0.9), width=0.5)
        page.insert_textbox(fitz.Rect(45, curr_y + 4, 240, curr_y + 20), sub, fontsize=8.5, fontname="helv")
        page.insert_textbox(fitz.Rect(260, curr_y + 4, 320, curr_y + 20), mx, fontsize=8.5, fontname="helv")
        page.insert_textbox(fitz.Rect(380, curr_y + 4, 440, curr_y + 20), mn, fontsize=8.5, fontname="helv")
        page.insert_textbox(fitz.Rect(500, curr_y + 4, 550, curr_y + 20), ob, fontsize=9.0, fontname="helv")
        curr_y += 22

    summary_rect = fitz.Rect(40, curr_y + 20, A4_WIDTH - 40, curr_y + 80)
    _draw_rect_box(page, summary_rect, border_color=(0.15, 0.35, 0.55), fill_color=(0.95, 0.98, 1.0))
    summary_text = (
        "GRAND TOTAL: 477 / 500  (FOUR HUNDRED AND SEVENTY SEVEN)\n"
        "PERCENTAGE: 95.40%    |    RESULT: PASS WITH DISTINCTION\n"
        f"Date of Declaration: 28-MAY-{year}"
    )
    page.insert_textbox(fitz.Rect(50, curr_y + 28, A4_WIDTH - 50, curr_y + 75), summary_text, fontsize=10.0, fontname="helv", color=(0.1, 0.25, 0.45))

    page.insert_textbox(fitz.Rect(A4_WIDTH - 240, A4_HEIGHT - 80, A4_WIDTH - 50, A4_HEIGHT - 40), "Divisional Secretary\nMaharashtra State Board, Pune", fontsize=8.5, fontname="helv", align=fitz.TEXT_ALIGN_RIGHT)

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_degree_certificate(dest: Path, name: str, degree: str, branch: str, university: str, year: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.55, 0.40, 0.15), width=2.5)
    _draw_rect_box(page, fitz.Rect(30, 30, A4_WIDTH - 30, A4_HEIGHT - 30), border_color=(0.55, 0.40, 0.15), width=0.8)

    page.insert_textbox(fitz.Rect(40, 60, A4_WIDTH - 40, 150),
        f"{university.upper()}\n"
        "CONVOCATION FOR CONFERRING DEGREES\n"
        "CERTIFICATE OF GRADUATION",
        fontsize=14.0, fontname="times-roman", align=fitz.TEXT_ALIGN_CENTER, color=(0.4, 0.25, 0.05)
    )

    body_text = (
        f"We, the Chancellor, Vice-Chancellor and Members of the Executive Council of {university},\n"
        f"certify that\n\n"
        f"{name.upper()}\n\n"
        f"having been examined and declared to have qualified for the degree of\n\n"
        f"{degree.upper()} IN {branch.upper()}\n\n"
        f"in the examination held in May {year} with FIRST CLASS WITH DISTINCTION,\n"
        f"the said degree has been conferred on him/her at the annual convocation.\n\n"
        f"In testimony whereof are set the seal of the University and the signature of the Vice-Chancellor."
    )
    page.insert_textbox(fitz.Rect(50, 190, A4_WIDTH - 50, 520), body_text, fontsize=11.5, fontname="times-roman", align=fitz.TEXT_ALIGN_CENTER, color=(0.15, 0.1, 0.05))

    page.insert_textbox(fitz.Rect(60, A4_HEIGHT - 120, 220, A4_HEIGHT - 50), f"PUNE, MAHARASHTRA\nDate: 15 February {int(year) + 1}", fontsize=9.5, fontname="times-roman")
    page.insert_textbox(fitz.Rect(A4_WIDTH - 240, A4_HEIGHT - 120, A4_WIDTH - 60, A4_HEIGHT - 50), "Vice-Chancellor\nSavitribai Phule Pune University", fontsize=9.5, fontname="times-roman", align=fitz.TEXT_ALIGN_RIGHT)

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_salary_slip(dest: Path, name: str, emp_id: str, month_str: str, gross: int, net: int) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.2, 0.3, 0.4), width=1.0)

    page.draw_rect(fitz.Rect(26, 26, A4_WIDTH - 26, 75), fill=(0.12, 0.22, 0.35))
    page.insert_textbox(fitz.Rect(35, 32, A4_WIDTH - 35, 70),
        "TECHMAHINDRA GLOBAL SOLUTIONS LIMITED\n"
        f"PAYSLIP FOR THE MONTH OF {month_str.upper()}",
        fontsize=12.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0)
    )

    emp_rect = fitz.Rect(40, 90, A4_WIDTH - 40, 160)
    emp_info = (
        f"Employee Name: {name}              Employee ID: {emp_id}\n"
        f"Designation: Lead Architect         Department: Software & Cloud Infrastructure\n"
        f"Bank Account No: HDFC-04829184       PAN: AFDPJ3821K\n"
        f"Location: Hinjewadi Phase 3, Pune   Days Paid: 30 / 30"
    )
    page.insert_textbox(emp_rect, emp_info, fontsize=9.0, fontname="helv", color=(0.1, 0.15, 0.2))

    y = 170
    page.draw_rect(fitz.Rect(40, y, 300, y + 24), fill=(0.88, 0.92, 0.96))
    page.insert_textbox(fitz.Rect(45, y + 5, 290, y + 20), "EARNINGS", fontsize=9.5, fontname="helv", color=(0.1, 0.2, 0.3))
    page.draw_rect(fitz.Rect(305, y, A4_WIDTH - 40, y + 24), fill=(0.96, 0.90, 0.90))
    page.insert_textbox(fitz.Rect(310, y + 5, A4_WIDTH - 45, y + 20), "DEDUCTIONS", fontsize=9.5, fontname="helv", color=(0.4, 0.1, 0.1))

    earnings = [("Basic Salary", 85000), ("House Rent Allowance (HRA)", 42500), ("Special Allowance", 45000), ("Transport Allowance", 12500)]
    deductions = [("Provident Fund (PF)", 10200), ("Professional Tax (PT)", 200), ("Income Tax (TDS)", 24000), ("Health Insurance", 2400)]

    cy = y + 25
    for (earning, e_amt), (ded, d_amt) in zip(earnings, deductions):
        page.insert_textbox(fitz.Rect(45, cy + 3, 200, cy + 20), earning, fontsize=8.5, fontname="helv")
        page.insert_textbox(fitz.Rect(210, cy + 3, 295, cy + 20), f"INR {e_amt:,.2f}", fontsize=8.5, fontname="helv", align=fitz.TEXT_ALIGN_RIGHT)
        page.insert_textbox(fitz.Rect(310, cy + 3, 460, cy + 20), ded, fontsize=8.5, fontname="helv")
        page.insert_textbox(fitz.Rect(470, cy + 3, A4_WIDTH - 45, cy + 20), f"INR {d_amt:,.2f}", fontsize=8.5, fontname="helv", align=fitz.TEXT_ALIGN_RIGHT)
        cy += 20

    page.draw_rect(fitz.Rect(40, cy + 10, A4_WIDTH - 40, cy + 50), fill=(0.93, 0.97, 0.95))
    total_text = f"Gross Salary: INR {gross:,.2f}   |   Total Deductions: INR {gross - net:,.2f}   |   NET PAYABLE: INR {net:,.2f}"
    page.insert_textbox(fitz.Rect(45, cy + 20, A4_WIDTH - 45, cy + 45), total_text, fontsize=10.0, fontname="helv", color=(0.05, 0.35, 0.2))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_electricity_bill(dest: Path, name: str, consumer_no: str, bill_date: str, due_date: str, amount: int) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.15, 0.35, 0.55), width=1.0)

    page.draw_rect(fitz.Rect(26, 26, A4_WIDTH - 26, 80), fill=(0.1, 0.3, 0.5))
    page.insert_textbox(fitz.Rect(35, 34, A4_WIDTH - 35, 75),
        "MAHARASHTRA STATE ELECTRICITY DISTRIBUTION CO. LTD.\n"
        "महावितरण - MSEDCL ELECTRICITY CONSUMER BILL",
        fontsize=12.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0)
    )

    info_rect = fitz.Rect(40, 95, A4_WIDTH - 40, 175)
    info = (
        f"Consumer Number: {consumer_no}           Billing Unit: 4892 (PUNE URBAN)\n"
        f"Consumer Name: {name}                  Tariff: LT-I (Residential)\n"
        f"Bill Date: {bill_date}                     Due Date: {due_date}\n"
        f"Connected Load: 4.5 KW                  Meter No: MSEDCL-9018241"
    )
    page.insert_textbox(info_rect, info, fontsize=9.0, fontname="helv")

    y = 185
    page.draw_rect(fitz.Rect(40, y, A4_WIDTH - 40, y + 25), fill=(0.92, 0.95, 0.98))
    page.insert_textbox(fitz.Rect(50, y + 5, A4_WIDTH - 50, y + 22), "Meter Reading Details: Previous: 11,240 kWh  •  Current: 11,524 kWh  •  Total Units: 284 kWh", fontsize=9.0, fontname="helv")

    page.draw_rect(fitz.Rect(40, 230, A4_WIDTH - 40, 290), fill=(0.99, 0.95, 0.95), color=(0.8, 0.2, 0.2))
    amount_text = (
        f"TOTAL BILL AMOUNT PAYABLE: INR {amount:,.2f}\n"
        f"Please pay on or before DUE DATE ({due_date}) to avoid disconnection."
    )
    page.insert_textbox(fitz.Rect(50, 242, A4_WIDTH - 50, 280), amount_text, fontsize=11.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.6, 0.1, 0.1))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_insurance_policy(dest: Path, holder: str, policy_no: str, plan_name: str, expiry_date: str, sum_insured: int) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.1, 0.45, 0.35), width=1.5)

    page.draw_rect(fitz.Rect(26, 26, A4_WIDTH - 26, 80), fill=(0.1, 0.45, 0.35))
    page.insert_textbox(fitz.Rect(35, 34, A4_WIDTH - 35, 75),
        "STAR HEALTH AND ALLIED INSURANCE COMPANY LIMITED\n"
        "POLICY SCHEDULE & CERTIFICATE OF INSURANCE",
        fontsize=12.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0)
    )

    info_rect = fitz.Rect(40, 95, A4_WIDTH - 40, 220)
    info = (
        f"Policy Number: {policy_no}\n"
        f"Policy Plan: {plan_name}\n"
        f"Policyholder Name: {holder}\n"
        f"Sum Insured: INR {sum_insured:,.2f}  (Fifteen Lakhs Only)\n"
        f"Policy Commencement Date: 2025-12-10\n"
        f"POLICY EXPIRY DATE: {expiry_date}   (RENEWAL NOTICE ACTIVE)\n"
        f"Third Party Administrator (TPA): In-House Healthcare Services"
    )
    page.insert_textbox(info_rect, info, fontsize=9.5, fontname="helv", color=(0.1, 0.15, 0.2))

    page.draw_rect(fitz.Rect(40, 230, A4_WIDTH - 40, 270), fill=(0.99, 0.98, 0.90), color=(0.7, 0.5, 0.1))
    page.insert_textbox(fitz.Rect(50, 238, A4_WIDTH - 50, 265),
        f"ATTENTION: Your insurance policy will expire on {expiry_date}. Please submit renewal premium prior to expiry date.",
        fontsize=9.0, fontname="helv", color=(0.5, 0.35, 0.05)
    )

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_birth_certificate(dest: Path, child_name: str, dob: str, father: str, mother: str, reg_no: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.3, 0.4, 0.5), width=1.5)

    page.insert_textbox(fitz.Rect(35, 45, A4_WIDTH - 35, 115),
        "MUNICIPAL CORPORATION OF GREATER MUMBAI\n"
        "DEPARTMENT OF PUBLIC HEALTH  •  HEALTH POST PUNE\n"
        "BIRTH CERTIFICATE  |  जन्म प्रमाणपत्र\n"
        "(Issued under Section 12/17 of the Registration of Births and Deaths Act, 1969)",
        fontsize=11.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.15, 0.25, 0.35)
    )

    body_rect = fitz.Rect(50, 140, A4_WIDTH - 50, 360)
    body = (
        f"Registration Number: {reg_no}\n"
        f"Date of Registration: {dob}\n\n"
        f"Name of Child / बालकाचे नाव: {child_name.upper()}\n"
        f"Gender / लिंग: MALE / FEMALE\n"
        f"Date of Birth / जन्म तारीख: {dob}\n"
        f"Place of Birth / जन्म ठिकाण: GENERAL HOSPITAL, PUNE\n\n"
        f"Name of Father / पित्याचे नाव: {father.upper()}\n"
        f"Name of Mother / आईचे नाव: {mother.upper()}\n"
        f"Permanent Address: BANER ROAD, PUNE 411045"
    )
    page.insert_textbox(body_rect, body, fontsize=10.0, fontname="helv", color=(0.1, 0.1, 0.1))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_medical_report(dest: Path, patient_name: str, age: int, date_str: str, report_type: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.15, 0.45, 0.4), width=1.2)

    page.draw_rect(fitz.Rect(26, 26, A4_WIDTH - 26, 75), fill=(0.15, 0.45, 0.4))
    page.insert_textbox(fitz.Rect(35, 32, A4_WIDTH - 35, 70),
        "RUBY HALL CLINIC & MULTISPECIALTY MEDICAL CENTRE\n"
        f"DEPARTMENT OF PATHOLOGY & DIAGNOSTICS - {report_type.upper()}",
        fontsize=11.5, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0)
    )

    info_rect = fitz.Rect(40, 90, A4_WIDTH - 40, 150)
    info = (
        f"Patient Name: {patient_name}                   Age/Gender: {age} Yrs / M\n"
        f"Referred By: Dr. A. K. Kulkarni, MD            Sample Date: {date_str}\n"
        f"UHID No: RHC-2026-88194                       Report Status: Verified Final"
    )
    page.insert_textbox(info_rect, info, fontsize=9.0, fontname="helv")

    y = 160
    page.draw_rect(fitz.Rect(40, y, A4_WIDTH - 40, y + 24), fill=(0.92, 0.96, 0.95))
    page.insert_textbox(fitz.Rect(45, y + 5, 200, y + 20), "INVESTIGATION PARAMETER", fontsize=9.0, fontname="helv", color=(0.1, 0.2, 0.2))
    page.insert_textbox(fitz.Rect(250, y + 5, 350, y + 20), "OBSERVED VALUE", fontsize=9.0, fontname="helv", color=(0.1, 0.2, 0.2))
    page.insert_textbox(fitz.Rect(400, y + 5, 540, y + 20), "REFERENCE RANGE", fontsize=9.0, fontname="helv", color=(0.1, 0.2, 0.2))

    params = [
        ("Haemoglobin (Hb)", "13.8 g/dL", "13.0 - 17.0 g/dL"),
        ("Fasting Blood Sugar (FBS)", "98 mg/dL", "70 - 110 mg/dL"),
        ("Total Cholesterol", "182 mg/dL", "< 200 mg/dL"),
        ("Blood Pressure (Sitting)", "128 / 82 mmHg", "120 / 80 mmHg"),
        ("ECG Impression", "Normal Sinus Rhythm", "Within Normal Limits"),
    ]
    cy = y + 25
    for p_name, val, ref in params:
        page.insert_textbox(fitz.Rect(45, cy + 3, 240, cy + 20), p_name, fontsize=8.5, fontname="helv")
        page.insert_textbox(fitz.Rect(250, cy + 3, 380, cy + 20), val, fontsize=8.5, fontname="helv")
        page.insert_textbox(fitz.Rect(400, cy + 3, 540, cy + 20), ref, fontsize=8.5, fontname="helv")
        cy += 20

    page.insert_textbox(fitz.Rect(45, cy + 20, A4_WIDTH - 45, cy + 60),
        "Clinical Impression: All examined parameters within physiological limits.\n"
        "Advised: Routine annual preventative checkup.",
        fontsize=9.0, fontname="helv", color=(0.2, 0.3, 0.3)
    )

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_pension_payment_order(dest: Path, pensioner: str, ppo_no: str, basic_pension: int) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.2, 0.3, 0.4), width=1.2)

    page.draw_rect(fitz.Rect(26, 26, A4_WIDTH - 26, 75), fill=(0.18, 0.28, 0.42))
    page.insert_textbox(fitz.Rect(35, 32, A4_WIDTH - 35, 70),
        "CENTRAL PENSION ACCOUNTING OFFICE  •  GOVERNMENT OF INDIA\n"
        "PENSION PAYMENT ORDER (SPECIAL SEAL AUTHORITY)",
        fontsize=12.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0)
    )

    body_rect = fitz.Rect(45, 95, A4_WIDTH - 45, 280)
    body = (
        f"PPO Number: {ppo_no}\n"
        f"Pensioner Name: {pensioner}\n"
        f"Department of Retirement: Department of Telecommunications (DoT)\n"
        f"Date of Retirement: 2020-02-29\n"
        f"Class of Pension: Superannuation Pension\n\n"
        f"Basic Monthly Pension: INR {basic_pension:,.2f}\n"
        f"Dearness Relief (DR @ 50%): INR {basic_pension * 0.5:,.2f}\n"
        f"Total Monthly Pension Amount: INR {basic_pension * 1.5:,.2f}\n\n"
        f"Pension Disbursing Bank: State Bank of India, Main Branch Pune (SBIN0000454)\n"
        f"Savings Bank A/C No: 30489104812"
    )
    page.insert_textbox(body_rect, body, fontsize=9.8, fontname="helv", color=(0.1, 0.15, 0.2))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_bank_statement(dest: Path, holder: str, acc_no: str, bank_name: str, ifsc: str, balance: int) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.15, 0.25, 0.45), width=1.0)

    page.draw_rect(fitz.Rect(26, 26, A4_WIDTH - 26, 75), fill=(0.12, 0.25, 0.45))
    page.insert_textbox(fitz.Rect(35, 32, A4_WIDTH - 35, 70),
        f"{bank_name.upper()}\n"
        "STATEMENT OF ACCOUNT FOR SAVINGS BANK",
        fontsize=12.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0)
    )

    info_rect = fitz.Rect(40, 90, A4_WIDTH - 40, 175)
    info = (
        f"Account Holder: {holder}               Account Number: {acc_no}\n"
        f"Branch: Shivaji Nagar, Pune             IFSC Code: {ifsc}\n"
        f"Customer ID: CIF-98104829               MICR Code: 411002015\n"
        f"Statement Period: 01-OCT-2026 to 31-OCT-2026"
    )
    page.insert_textbox(info_rect, info, fontsize=9.0, fontname="helv", color=(0.1, 0.15, 0.2))

    y = 185
    page.draw_rect(fitz.Rect(40, y, A4_WIDTH - 40, y + 24), fill=(0.90, 0.93, 0.97))
    page.insert_textbox(fitz.Rect(45, y + 5, 120, y + 20), "TXN DATE", fontsize=8.5, fontname="helv")
    page.insert_textbox(fitz.Rect(130, y + 5, 320, y + 20), "PARTICULARS / NARRATION", fontsize=8.5, fontname="helv")
    page.insert_textbox(fitz.Rect(330, y + 5, 420, y + 20), "WITHDRAWAL", fontsize=8.5, fontname="helv")
    page.insert_textbox(fitz.Rect(430, y + 5, 510, y + 20), "DEPOSIT", fontsize=8.5, fontname="helv")
    page.insert_textbox(fitz.Rect(515, y + 5, 565, y + 20), "BALANCE", fontsize=8.5, fontname="helv")

    txns = [
        ("01-OCT-2026", "OPENING BALANCE B/F", "-", "-", f"{balance - 12000:,}"),
        ("05-OCT-2026", "SALARY / STIPEND CREDIT", "-", "85,000.00", f"{balance + 73000:,}"),
        ("12-OCT-2026", "UPI/PAYTM/MERCHANT/4812", "1,450.00", "-", f"{balance + 71550:,}"),
        ("18-OCT-2026", "UTILITY / ELECTRICITY BILL", "3,420.00", "-", f"{balance + 68130:,}"),
        ("25-OCT-2026", "MUTUAL FUND / SIP DEBIT", "15,000.00", "-", f"{balance:,}"),
    ]
    cy = y + 25
    for dt, narr, dr, cr, bal in txns:
        page.insert_textbox(fitz.Rect(45, cy + 3, 125, cy + 20), dt, fontsize=8.0, fontname="helv")
        page.insert_textbox(fitz.Rect(130, cy + 3, 325, cy + 20), narr, fontsize=8.0, fontname="helv")
        page.insert_textbox(fitz.Rect(330, cy + 3, 420, cy + 20), dr, fontsize=8.0, fontname="helv")
        page.insert_textbox(fitz.Rect(430, cy + 3, 510, cy + 20), cr, fontsize=8.0, fontname="helv")
        page.insert_textbox(fitz.Rect(515, cy + 3, 565, cy + 20), bal, fontsize=8.0, fontname="helv")
        cy += 20

    page.draw_rect(fitz.Rect(40, cy + 15, A4_WIDTH - 40, cy + 50), fill=(0.92, 0.97, 0.93))
    page.insert_textbox(fitz.Rect(50, cy + 22, A4_WIDTH - 50, cy + 45), f"CLOSING CLEAR BALANCE AS ON 31-OCT-2026: INR {balance:,.2f}", fontsize=10.0, fontname="helv", color=(0.05, 0.35, 0.15))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_fixed_deposit_certificate(dest: Path, holder: str, fd_no: str, amount: int, maturity_date: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.5, 0.35, 0.15), width=2.0)
    _draw_rect_box(page, fitz.Rect(30, 30, A4_WIDTH - 30, A4_HEIGHT - 30), border_color=(0.5, 0.35, 0.15), width=0.8)

    page.draw_rect(fitz.Rect(31, 31, A4_WIDTH - 31, 95), fill=(0.35, 0.22, 0.10))
    page.insert_textbox(fitz.Rect(35, 38, A4_WIDTH - 35, 90),
        "STATE BANK OF INDIA  •  ESTABLISHED 1806\n"
        "SPECIAL TERM DEPOSIT ADVICE / FIXED DEPOSIT RECEIPT\n"
        "SENIOR CITIZEN WECARE SPECIAL SCHEME",
        fontsize=11.5, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0)
    )

    body_rect = fitz.Rect(45, 120, A4_WIDTH - 45, 340)
    body = (
        f"Deposit Account No: {fd_no}                     Branch: PUNE MAIN BRANCH (00454)\n"
        f"Depositor Name: {holder.upper()} (SENIOR CITIZEN)\n\n"
        f"Principal Deposit Amount: INR {amount:,.2f}  (Ten Lakhs Rupees Only)\n"
        f"Interest Rate: 7.75% p.a. (Inclusive of 0.50% Sr. Citizen + 0.25% Special Scheme)\n"
        f"Deposit Date: 15-JAN-2024                      Tenure: 3 Years (36 Months)\n"
        f"MATURITY DATE: {maturity_date}\n"
        f"Maturity Value: INR {int(amount * 1.25):,.2f}\n"
        f"Nomination Registered: YES (Nominee: Smt. Anuradha Rao, Wife)\n"
        f"TDS Category: Form 15H Submitted (Zero TDS Deduction)"
    )
    page.insert_textbox(body_rect, body, fontsize=10.0, fontname="helv", color=(0.15, 0.1, 0.05))

    page.insert_textbox(fitz.Rect(A4_WIDTH - 240, A4_HEIGHT - 100, A4_WIDTH - 50, A4_HEIGHT - 40), "For State Bank of India\n\nBranch Manager / Authorised Signatory", fontsize=9.0, fontname="helv", align=fitz.TEXT_ALIGN_RIGHT)

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_bonafide_certificate(dest: Path, student: str, school_college: str, roll_no: str, year: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.15, 0.35, 0.45), width=1.5)
    _draw_rect_box(page, fitz.Rect(30, 30, A4_WIDTH - 30, A4_HEIGHT - 30), border_color=(0.15, 0.35, 0.45), width=0.5)

    page.draw_rect(fitz.Rect(31, 31, A4_WIDTH - 31, 95), fill=(0.15, 0.35, 0.45))
    page.insert_textbox(fitz.Rect(35, 38, A4_WIDTH - 35, 90),
        f"{school_college.upper()}\n"
        "TO WHOMSOEVER IT MAY CONCERN\n"
        "BONAFIDE & CONDUCT CERTIFICATE",
        fontsize=12.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0)
    )

    body_rect = fitz.Rect(50, 140, A4_WIDTH - 50, 360)
    body = (
        f"Ref No: BONA/2026/8912                           Date: 10-AUGUST-{year}\n\n"
        f"This is to certify that Master/Miss {student.upper()},\n"
        f"Roll No / GR No: {roll_no},\n"
        f"is a bonafide student of this institution during the academic year {year}-{int(year)+1}.\n\n"
        f"To the best of our knowledge and belief, he/she bears a good moral character\n"
        f"and exemplary conduct.\n\n"
        f"This certificate is issued upon his/her request for identity and scholarship purposes."
    )
    page.insert_textbox(body_rect, body, fontsize=11.0, fontname="helv", color=(0.1, 0.15, 0.2))

    page.insert_textbox(fitz.Rect(A4_WIDTH - 240, A4_HEIGHT - 100, A4_WIDTH - 50, A4_HEIGHT - 40), "Principal / Head of Institution\nSeal & Signature", fontsize=9.5, fontname="helv", align=fitz.TEXT_ALIGN_RIGHT)

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


def create_property_tax_receipt(dest: Path, owner: str, property_no: str, tax_year: str, amount: int) -> None:
    doc = fitz.open()
    page = doc.new_page(width=A4_WIDTH, height=A4_HEIGHT)
    
    _draw_rect_box(page, fitz.Rect(25, 25, A4_WIDTH - 25, A4_HEIGHT - 25), border_color=(0.3, 0.2, 0.4), width=1.2)

    page.draw_rect(fitz.Rect(26, 26, A4_WIDTH - 26, 80), fill=(0.28, 0.18, 0.38))
    page.insert_textbox(fitz.Rect(35, 34, A4_WIDTH - 35, 75),
        "PUNE MUNICIPAL CORPORATION  •  पुणे महानगरपालिका\n"
        "PROPERTY TAX ASSESSMENT & PAYMENT RECEIPT",
        fontsize=12.0, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(1.0, 1.0, 1.0)
    )

    info_rect = fitz.Rect(40, 95, A4_WIDTH - 40, 230)
    info = (
        f"Property ID / Index No: {property_no}           Ward: 14 (Aundh - Baner)\n"
        f"Property Owner: {owner}                        Assessment Year: {tax_year}\n"
        f"Property Address: Flat 402, Rohan Vihar, Baner, Pune 411045\n"
        f"Annual Rateable Value (ARV): INR 1,48,000.00     Property Usage: Residential\n"
        f"Total Annual Municipal Tax: INR {amount:,.2f}      Rebate @ 10%: INR {int(amount*0.1):,.2f}\n"
        f"Net Tax Paid: INR {int(amount*0.9):,.2f}            Payment Mode: Online (UPI/RTGS)\n"
        f"Transaction Ref: PMC-TXN-2026-98124          Status: PAID & CLEARED"
    )
    page.insert_textbox(info_rect, info, fontsize=9.5, fontname="helv", color=(0.1, 0.15, 0.2))

    page.draw_rect(fitz.Rect(40, 245, A4_WIDTH - 40, 290), fill=(0.93, 0.97, 0.94), color=(0.2, 0.5, 0.3))
    page.insert_textbox(fitz.Rect(50, 255, A4_WIDTH - 50, 282), "NO DUES OUTSTANDING  •  PROPERTY TAX FOR 2026-27 FULLY PAID", fontsize=10.5, fontname="helv", align=fitz.TEXT_ALIGN_CENTER, color=(0.1, 0.4, 0.2))

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(dest, garbage=4, deflate=True)
    doc.close()


# ---------------------------------------------------------------------------
# Main Dataset Generation Controller
# ---------------------------------------------------------------------------

def generate_complete_dataset() -> list[dict[str, Any]]:
    today = datetime.date.today()
    exp_1m = (today + datetime.timedelta(days=22)).isoformat()
    exp_3m = (today + datetime.timedelta(days=72)).isoformat()
    exp_future = (today + datetime.timedelta(days=365 * 10)).isoformat()

    manifest: list[dict[str, Any]] = []

    # ---------------------------------------------------------
    # Group 1: Minors & School Students (Ages 5 - 15)
    # ---------------------------------------------------------
    g1_dir = OUTPUT_DIR / "01_Minors_Students"
    
    # Persona 1: Aarav Sharma (Age 8, Primary Student)
    p = g1_dir / "Birth_Certificate_Aarav_Sharma.pdf"
    create_birth_certificate(p, "Aarav Sharma", "2018-06-12", "Rajesh Sharma", "Sarita Sharma", "BMC/2018/88921")
    manifest.append({"persona": "Aarav Sharma", "age": 8, "group": "Minor", "doc_type": "birth_certificate", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "BMC/2018/88921"})

    p = g1_dir / "Baal_Aadhaar_Aarav_Sharma.pdf"
    create_aadhaar_card(p, "Aarav Sharma", "12/06/2018", "Male", "4892 7712 3901", is_minor=True)
    manifest.append({"persona": "Aarav Sharma", "age": 8, "group": "Minor", "doc_type": "aadhaar", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "4892 7712 3901"})

    p = g1_dir / "School_ID_Aarav_Sharma.pdf"
    create_school_id(p, "Aarav Sharma", "DPS-0481", "Delhi Public School Pune", "Class 3 - B", "2026-27")
    manifest.append({"persona": "Aarav Sharma", "age": 8, "group": "Minor", "doc_type": "student_id", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "DPS-0481"})

    # Persona 2: Ananya Deshmukh (Age 15, High School Student)
    p = g1_dir / "10th_SSC_Marksheet_Ananya_Deshmukh.pdf"
    create_marksheet_10th(p, "Ananya Nitin Deshmukh", "D108422", "2026")
    manifest.append({"persona": "Ananya Deshmukh", "age": 15, "group": "School Student", "doc_type": "ssc_marksheet", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "D108422"})

    p = g1_dir / "Aadhaar_Ananya_Deshmukh.pdf"
    create_aadhaar_card(p, "Ananya Deshmukh", "24/03/2011", "Female", "7719 3340 1823", is_minor=True)
    manifest.append({"persona": "Ananya Deshmukh", "age": 15, "group": "School Student", "doc_type": "aadhaar", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "7719 3340 1823"})

    p = g1_dir / "School_Bonafide_Ananya_Deshmukh.pdf"
    create_bonafide_certificate(p, "Ananya Nitin Deshmukh", "Symbiosis Secondary School Pune", "GR-9014", "2026")
    manifest.append({"persona": "Ananya Deshmukh", "age": 15, "group": "School Student", "doc_type": "bonafide_certificate", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "BONA/2026/8912"})

    # ---------------------------------------------------------
    # Group 2: College Students & Young Adults (Ages 18 - 23)
    # ---------------------------------------------------------
    g2_dir = OUTPUT_DIR / "02_YoungAdults_College"

    # Persona 3: Rohan Kulkarni (Age 21, Engineering Student)
    p = g2_dir / "Aadhaar_Rohan_Kulkarni.pdf"
    create_aadhaar_card(p, "Rohan Kulkarni", "18/09/2005", "Male", "8821 4455 9012")
    manifest.append({"persona": "Rohan Kulkarni", "age": 21, "group": "Young Adult", "doc_type": "aadhaar", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "8821 4455 9012"})

    p = g2_dir / "PAN_Rohan_Kulkarni.pdf"
    create_pan_card(p, "Rohan Prakash Kulkarni", "Prakash Kulkarni", "18/09/2005", "BZRPK4829L")
    manifest.append({"persona": "Rohan Kulkarni", "age": 21, "group": "Young Adult", "doc_type": "pan_card", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "BZRPK4829L"})

    p = g2_dir / "Driving_License_Rohan_Kulkarni.pdf"
    create_driving_license(p, "Rohan Kulkarni", "18/09/2005", "MH12 20230048192", exp_future)
    manifest.append({"persona": "Rohan Kulkarni", "age": 21, "group": "Young Adult", "doc_type": "driving_license", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": exp_future, "id_no": "MH12 20230048192"})

    p = g2_dir / "12th_HSC_Marksheet_Rohan_Kulkarni.pdf"
    create_marksheet_12th(p, "Rohan Prakash Kulkarni", "H048192", "2023")
    manifest.append({"persona": "Rohan Kulkarni", "age": 21, "group": "Young Adult", "doc_type": "hsc_marksheet", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "H048192"})

    p = g2_dir / "Degree_Certificate_Rohan_Kulkarni.pdf"
    create_degree_certificate(p, "Rohan Prakash Kulkarni", "Bachelor of Technology", "Computer Engineering", "Savitribai Phule Pune University", "2026")
    manifest.append({"persona": "Rohan Kulkarni", "age": 21, "group": "Young Adult", "doc_type": "degree_certificate", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "PRN-72019482B"})

    p = g2_dir / "College_ID_Rohan_Kulkarni.pdf"
    create_college_id(p, "Rohan Kulkarni", "PRN-72019482B", "Pimpri Chinchwad College of Engineering (PCCOE)", "B.Tech Computer Engg", "2026-06-30")
    manifest.append({"persona": "Rohan Kulkarni", "age": 21, "group": "Young Adult", "doc_type": "student_id", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": "2026-06-30", "id_no": "PRN-72019482B"})

    # Persona 4: Pooja Patel (Age 22, Graduate)
    p = g2_dir / "Aadhaar_Pooja_Patel.pdf"
    create_aadhaar_card(p, "Pooja Patel", "05/11/2004", "Female", "6632 1904 8812")
    manifest.append({"persona": "Pooja Patel", "age": 22, "group": "Young Adult", "doc_type": "aadhaar", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "6632 1904 8812"})

    p = g2_dir / "PAN_Pooja_Patel.pdf"
    create_pan_card(p, "Pooja Hasmukh Patel", "Hasmukh Patel", "05/11/2004", "CWLPP8819Q")
    manifest.append({"persona": "Pooja Patel", "age": 22, "group": "Young Adult", "doc_type": "pan_card", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "CWLPP8819Q"})

    p = g2_dir / "Voter_ID_Pooja_Patel.pdf"
    create_voter_id(p, "Pooja Patel", "Hasmukh Patel", "UZX2891048")
    manifest.append({"persona": "Pooja Patel", "age": 22, "group": "Young Adult", "doc_type": "voter_id", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "UZX2891048"})

    p = g2_dir / "College_ID_Pooja_Patel.pdf"
    create_college_id(p, "Pooja Patel", "FC-2022-819", "Fergusson College (Autonomous), Pune", "M.Sc Data Science", "2026-06-30")
    manifest.append({"persona": "Pooja Patel", "age": 22, "group": "Young Adult", "doc_type": "student_id", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": "2026-06-30", "id_no": "FC-2022-819"})

    p = g2_dir / "Bank_Statement_Pooja_Patel.pdf"
    create_bank_statement(p, "Pooja Patel", "7481920481", "Kotak Mahindra Bank", "KKBK0001762", 34200)
    manifest.append({"persona": "Pooja Patel", "age": 22, "group": "Young Adult", "doc_type": "bank_statement", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "7481920481"})

    # ---------------------------------------------------------
    # Group 3: Working Professionals (Ages 28 - 52)
    # ---------------------------------------------------------
    g3_dir = OUTPUT_DIR / "03_WorkingProfessionals"

    # Persona 5: Vikram Joshi (Age 36, Software Architect)
    p = g3_dir / "Aadhaar_Vikram_Joshi.pdf"
    create_aadhaar_card(p, "Vikram Joshi", "14/04/1990", "Male", "9102 3847 5519")
    manifest.append({"persona": "Vikram Joshi", "age": 36, "group": "Working Professional", "doc_type": "aadhaar", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "9102 3847 5519"})

    p = g3_dir / "PAN_Vikram_Joshi.pdf"
    create_pan_card(p, "Vikram Arvind Joshi", "Arvind Joshi", "14/04/1990", "AFDPJ3821K")
    manifest.append({"persona": "Vikram Joshi", "age": 36, "group": "Working Professional", "doc_type": "pan_card", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "AFDPJ3821K"})

    # Passport expiring in ~72 days (3-Month Notice window)
    p = g3_dir / "Passport_Vikram_Joshi.pdf"
    create_passport(p, "Vikram", "Joshi", "14/04/1990", "Z4892184", exp_3m)
    manifest.append({"persona": "Vikram Joshi", "age": 36, "group": "Working Professional", "doc_type": "passport", "file": str(p.name), "path": str(p), "size_class": "Passport", "expiry": exp_3m, "tier": "3-Month Notice", "id_no": "Z4892184"})

    p = g3_dir / "Salary_Slip_Vikram_Joshi.pdf"
    create_salary_slip(p, "Vikram Joshi", "TM-84920", "October 2026", 185000, 148200)
    manifest.append({"persona": "Vikram Joshi", "age": 36, "group": "Working Professional", "doc_type": "salary_slip", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "TM-84920"})

    p = g3_dir / "Electricity_Bill_Vikram_Joshi.pdf"
    create_electricity_bill(p, "Vikram Joshi", "182740918231", "2026-10-25", (today + datetime.timedelta(days=12)).isoformat(), 3420)
    manifest.append({"persona": "Vikram Joshi", "age": 36, "group": "Working Professional", "doc_type": "electricity_bill", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "182740918231"})

    # Health Insurance expiring in ~22 days (1-Month Alert window)
    p = g3_dir / "Health_Insurance_Vikram_Joshi.pdf"
    create_insurance_policy(p, "Vikram Joshi", "0281948291", "Family Health Optima Comprehensive", exp_1m, 1500000)
    manifest.append({"persona": "Vikram Joshi", "age": 36, "group": "Working Professional", "doc_type": "insurance", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": exp_1m, "tier": "1-Month Alert", "id_no": "0281948291"})

    p = g3_dir / "Bank_Statement_Vikram_Joshi.pdf"
    create_bank_statement(p, "Vikram Joshi", "048291849201", "HDFC Bank", "HDFC0000104", 184500)
    manifest.append({"persona": "Vikram Joshi", "age": 36, "group": "Working Professional", "doc_type": "bank_statement", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "048291849201"})

    # Persona 6: Sneha Nair (Age 45, Finance Manager)
    p = g3_dir / "Aadhaar_Sneha_Nair.pdf"
    create_aadhaar_card(p, "Sneha Nair", "22/08/1981", "Female", "5541 9028 3174")
    manifest.append({"persona": "Sneha Nair", "age": 45, "group": "Working Professional", "doc_type": "aadhaar", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "5541 9028 3174"})

    p = g3_dir / "PAN_Sneha_Nair.pdf"
    create_pan_card(p, "Sneha K Nair", "K Nair", "22/08/1981", "ALKPN9104R")
    manifest.append({"persona": "Sneha Nair", "age": 45, "group": "Working Professional", "doc_type": "pan_card", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "ALKPN9104R"})

    # Driving License expiring in ~22 days (1-Month Alert window)
    p = g3_dir / "Driving_License_Sneha_Nair.pdf"
    create_driving_license(p, "Sneha Nair", "22/08/1981", "MH14 20150091824", exp_1m)
    manifest.append({"persona": "Sneha Nair", "age": 45, "group": "Working Professional", "doc_type": "driving_license", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": exp_1m, "tier": "1-Month Alert", "id_no": "MH14 20150091824"})

    # Term Insurance expiring in ~72 days (3-Month Notice window)
    p = g3_dir / "Term_Insurance_Sneha_Nair.pdf"
    create_insurance_policy(p, "Sneha Nair", "184920194", "HDFC Life Click 2 Protect Term Plan", exp_3m, 25000000)
    manifest.append({"persona": "Sneha Nair", "age": 45, "group": "Working Professional", "doc_type": "insurance", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": exp_3m, "tier": "3-Month Notice", "id_no": "184920194"})

    p = g3_dir / "Property_Tax_Receipt_Sneha_Nair.pdf"
    create_property_tax_receipt(p, "Sneha Nair", "PMC-PROP-04812", "2026-2027", 18500)
    manifest.append({"persona": "Sneha Nair", "age": 45, "group": "Working Professional", "doc_type": "property_tax", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "PMC-PROP-04812"})

    # ---------------------------------------------------------
    # Group 4: Senior Citizens & Retirees (Ages 62 - 78)
    # ---------------------------------------------------------
    g4_dir = OUTPUT_DIR / "04_SeniorCitizens"

    # Persona 7: Rameshwar Rao (Age 68, Retired Government Officer)
    p = g4_dir / "Aadhaar_Rameshwar_Rao.pdf"
    create_aadhaar_card(p, "Rameshwar Rao", "10/02/1958", "Male", "3310 9482 1756")
    manifest.append({"persona": "Rameshwar Rao", "age": 68, "group": "Senior Citizen", "doc_type": "aadhaar", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "3310 9482 1756"})

    p = g4_dir / "PAN_Rameshwar_Rao.pdf"
    create_pan_card(p, "Rameshwar N Rao", "N Rao", "10/02/1958", "AYQPR4810M")
    manifest.append({"persona": "Rameshwar Rao", "age": 68, "group": "Senior Citizen", "doc_type": "pan_card", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "AYQPR4810M"})

    p = g4_dir / "Senior_Citizen_ID_Rameshwar_Rao.pdf"
    create_senior_citizen_id(p, "Rameshwar Rao", "10/02/1958", "SC/MH/PUN/2020/4819")
    manifest.append({"persona": "Rameshwar Rao", "age": 68, "group": "Senior Citizen", "doc_type": "identity", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "SC/MH/PUN/2020/4819"})

    p = g4_dir / "Pension_Payment_Order_Rameshwar_Rao.pdf"
    create_pension_payment_order(p, "Rameshwar Rao", "74829104812", 42500)
    manifest.append({"persona": "Rameshwar Rao", "age": 68, "group": "Senior Citizen", "doc_type": "pension_order", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "74829104812"})

    p = g4_dir / "Hospital_Medical_Report_Rameshwar_Rao.pdf"
    create_medical_report(p, "Rameshwar Rao", 68, "2026-10-18", "Annual Senior Health Evaluation")
    manifest.append({"persona": "Rameshwar Rao", "age": 68, "group": "Senior Citizen", "doc_type": "medical_report", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "RHC-2026-88194"})

    p = g4_dir / "Fixed_Deposit_Receipt_Rameshwar_Rao.pdf"
    create_fixed_deposit_certificate(p, "Rameshwar Rao", "SBI-FD-8492019", 1000000, "2027-01-15")
    manifest.append({"persona": "Rameshwar Rao", "age": 68, "group": "Senior Citizen", "doc_type": "deposit_receipt", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": "2027-01-15", "id_no": "SBI-FD-8492019"})

    # Persona 8: Shakuntala Devi (Age 74)
    p = g4_dir / "Aadhaar_Shakuntala_Devi.pdf"
    create_aadhaar_card(p, "Shakuntala Devi", "18/10/1952", "Female", "2209 4817 6539")
    manifest.append({"persona": "Shakuntala Devi", "age": 74, "group": "Senior Citizen", "doc_type": "aadhaar", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "2209 4817 6539"})

    p = g4_dir / "PAN_Shakuntala_Devi.pdf"
    create_pan_card(p, "Shakuntala Devi", "Ramprasad", "18/10/1952", "BFGPS2910J")
    manifest.append({"persona": "Shakuntala Devi", "age": 74, "group": "Senior Citizen", "doc_type": "pan_card", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "BFGPS2910J"})

    p = g4_dir / "Ayushman_Card_Shakuntala_Devi.pdf"
    create_ayushman_card(p, "Shakuntala Devi", "14-8821-4910-3819", "PMJAY-MH-2024-8819", "18/10/1952", "Female")
    manifest.append({"persona": "Shakuntala Devi", "age": 74, "group": "Senior Citizen", "doc_type": "ayushman_card", "file": str(p.name), "path": str(p), "size_class": "ID-1", "expiry": None, "id_no": "PMJAY-MH-2024-8819"})

    p = g4_dir / "Hospital_Medical_Report_Shakuntala_Devi.pdf"
    create_medical_report(p, "Shakuntala Devi", 74, "2026-11-02", "Routine Diabetic Health Checkup")
    manifest.append({"persona": "Shakuntala Devi", "age": 74, "group": "Senior Citizen", "doc_type": "medical_report", "file": str(p.name), "path": str(p), "size_class": "A4", "expiry": None, "id_no": "RHC-2026-91024"})

    return manifest


def write_manifest_and_docs():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = generate_complete_dataset()

    csv_path = OUTPUT_DIR / "dataset_manifest.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["persona", "age", "group", "doc_type", "file", "size_class", "id_no", "expiry", "tier", "path"])
        writer.writeheader()
        for row in manifest:
            writer.writerow(row)

    print(f"Generated {len(manifest)} synthetic documents in {OUTPUT_DIR}")
    print(f"Manifest written to {csv_path}")


if __name__ == "__main__":
    write_manifest_and_docs()
