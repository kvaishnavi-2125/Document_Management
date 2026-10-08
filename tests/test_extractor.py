from docvault.agent.pipeline.extractor import extract_fields


def test_extract_pan_fields():
    fields = extract_fields("pan_card", "Name: Riya Sharma\nFather Name: Arun Sharma\nDOB: 12/08/2005\nPAN: ABCDE1234F")
    assert fields["pan_number"].value == "ABCDE1234F"
    assert fields["date_of_birth"].value == "2005-08-12"
