from raremap.normalize import normalize_label, split_codes


def test_removes_with_variants_and_expands_sinuses():
    assert normalize_label("Squamous cell carcinoma with variants of nasal cavity and sinuses") == (
        "squamous cell carcinoma of nasal cavity and paranasal sinuses"
    )


def test_expands_whole_word_abbreviations_only():
    assert normalize_label("GIST of stomach") == "gastrointestinal stromal tumor of stomach"
    assert normalize_label("Gistic region") == "gistic region"


def test_split_codes_handles_mixed_separators_and_placeholders():
    assert split_codes("C30.0; C31") == ["C30.0", "C31"]
    assert split_codes("C30.0,C31") == ["C30.0", "C31"]
    assert split_codes("-") == []
    assert split_codes(None) == []
