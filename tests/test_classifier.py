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
