from docvault.agent.pipeline.validator import normalize_date, validate_aadhaar, validate_pan, validate_passport


def test_validators():
    assert validate_pan("ABCDE1234F")
    assert not validate_pan("ABCDE12345")
    assert validate_passport("Z1234567")
    assert validate_aadhaar("234567890123", checksum=False)
    assert normalize_date("12/08/2005") == "2005-08-12"
