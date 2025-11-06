from docvault.agent.pipeline.classifier import classify
from docvault.agent.pipeline.extractor import extract_fields


def _classify(text: str):
    fields = extract_fields("other", text)
    return classify(text, fields)


def test_classifier_expected_types():
    cases = {
        "pan_card": "Income Tax Permanent Account Number Name: Riya Sharma PAN ABCDE1234F",
        "aadhaar": "Government of India Aadhaar Name: Riya Sharma Aadhaar 2345 6789 0123",
        "ssc_marksheet": "SSC Secondary School Certificate Marksheet Student Name: Riya Sharma Total: 465 Percentage: 93 Result: Pass Year: 2025",
        "invoice": "Tax Invoice Vendor: Sample Stationers Invoice No: INV-1 Total Amount: 1450",
        "passport": "Republic of India Passport Name: Riya Sharma Passport Z1234567 Nationality: Indian",
    }
    for expected, text in cases.items():
        assert _classify(text).document_type == expected


def test_claimed_category_rules_cover_sport_hotel_travel_and_entertainment():
    cases = {
        "sport_document": "sports club athlete tournament team roster match result",
        "hotel_booking": "hotel reservation guest name check-in check-out room number",
        "travel_document": "boarding pass flight booking travel itinerary PNR",
        "entertainment_ticket": "movie ticket concert ticket event ticket venue show time",
        "private_document": "private and confidential proprietary information personal use only",
    }
    for expected, text in cases.items():
        assert _classify(text).document_type == expected


def test_classification_uses_measured_size_as_scoring_evidence():
    text = "SSC Secondary School Certificate Marksheet student result"
    without_size = classify(text)
    with_a4 = classify(text, size_info={"size_class": "A4", "confidence": 0.95})

    assert "size:A4" in with_a4.evidence
    assert with_a4.confidence > without_size.confidence
