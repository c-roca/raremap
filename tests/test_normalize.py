"""Label rules (Task 2, step 2a). Examples are real RARECAREnet labels."""

import pytest

from raremap.normalize import ABBREVIATIONS, clean_label, normalize_label, split_codes


def rules(result):
    return [rule for _, _, _, rule in result.changes]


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


# -- NOS ---------------------------------------------------------------------

def test_nos_gets_a_comma_row_34():
    r = clean_label("Adenocarcinoma NOS")
    assert r.changes[0] == ("normalized_label", "Adenocarcinoma NOS", "Adenocarcinoma, NOS", "nos_comma")
    assert r.normalized == "adenocarcinoma, nos"


def test_nos_with_comma_is_unchanged_row_33():
    r = clean_label("Carcinosarcoma, NOS")
    assert "nos_comma" not in rules(r)
    assert r.normalized == "carcinosarcoma, nos"


def test_nos_is_stripped_for_search_row_297():
    r = clean_label("Thymoma, malignant, NOS")
    assert r.search == "thymoma, malignant"
    assert ("search_label", "thymoma, malignant, nos", "thymoma, malignant", "nos_stripped") in r.changes


# -- abbreviations -----------------------------------------------------------

def test_ibt_is_expanded_row_207():
    r = clean_label("Cholangiocarcinoma of IBT")
    assert r.normalized == "cholangiocarcinoma of intrahepatic bile tract"
    assert rules(r) == ["abbreviation"]


def test_ebt_is_expanded_row_223():
    assert normalize_label("Adenocarcinoma with variants of EBT") == (
        "adenocarcinoma of extrahepatic biliary tract"
    )


def test_defining_bracket_is_removed_not_expanded_row_203():
    r = clean_label("EPITHELIAL TUMOURS OF LIVER AND INTRAEPATIC BILE TRACT (IBT)")
    assert r.normalized == "epithelial tumors of liver and intrahepatic bile tract"
    assert rules(r) == ["typo", "us_spelling", "abbreviation_definition_removed"]


def test_gct_is_not_expanded():
    # GCT can mean granulosa cell tumour or germ cell tumour
    assert "gct" not in ABBREVIATIONS
    r = clean_label("Adult GCT")
    assert r.normalized == "adult gct" and r.changes == []


# -- "≠ NET" -----------------------------------------------------------------

def test_not_net_is_removed_for_search_and_flagged_row_355():
    r = clean_label("Small cell carcinoma ≠ NET")
    assert r.normalized == "small cell carcinoma ≠ net"  # meaning kept
    assert r.search == "small cell carcinoma"
    assert ("search_label", "small cell carcinoma ≠ net", "small cell carcinoma",
            "not_net_removed") in r.changes
    assert r.flags == ["label says '≠ NET' (not neuroendocrine); removed for search"]


# -- US spelling -------------------------------------------------------------

def test_oesophagus_row_116():
    r = clean_label("Squamous cell carcinoma with variants of oesophagus")
    assert r.normalized == "squamous cell carcinoma of esophagus"
    assert "us_spelling" in rules(r)


def test_oesophagus_upper_case_row_115():
    r = clean_label("EPITHELIAL TUMOURS OF OESOPHAGUS")
    assert r.changes[0] == ("normalized_label", "EPITHELIAL TUMOURS OF OESOPHAGUS",
                            "EPITHELIAL TUMOURS OF ESOPHAGUS", "us_spelling")


def test_leukaemia_row_840():
    assert normalize_label("Hairy cell leukaemia") == "hairy cell leukemia"


# -- typos: one test each ----------------------------------------------------

@pytest.mark.parametrize("label, expected", [
    ("EPITELIAL TUMOURS OF KIDNEY", "epithelial tumors of kidney"),                  # row 496
    ("Hepatocellular carcinoma of liver and INTRAEPATIC bile tract",                 # row 203 word
     "hepatocellular carcinoma of liver and intrahepatic bile tract"),
    ("Transitional cell carinoma", "transitional cell carcinoma"),                  # row 346
    ("Transitionalcell carinoma", "transitional cell carcinoma"),                   # row 396
    ("Seminoma, anaplstic", "seminoma, anaplastic"),                                # row 646
    ("Refractory Anemia with excess blasts in trasformation (RAEB-T)",              # row 858
     "refractory anemia with excess blasts in transformation (raeb-t)"),
    ("Verrocous carcinoma", "verrucous carcinoma"),                                 # row 486
    ("Langherans cell histiocytosis", "langerhans cell histiocytosis"),             # row 902
    ("Fibromixoma of the appendix", "fibromyxoma of the appendix"),                 # row 169 word
    ("Low grade mucinous adenocarcinoma (pseudomixoma peritonei)",                  # row 169 word
     "low grade mucinous adenocarcinoma (pseudomyxoma peritonei)"),
], ids=["EPITELIAL", "INTRAEPATIC", "carinoma", "Transitionalcell", "anaplstic", "trasformation",
        "Verrocous", "Langherans", "Fibromixoma", "pseudomixoma"])
def test_typo(label, expected):
    r = clean_label(label)
    assert r.normalized == expected
    assert "typo" in rules(r)


def test_typos_are_whole_words_only():
    assert clean_label("carinomas").changes == []


# -- Unicode and brackets ----------------------------------------------------

def test_nfkc():
    r = clean_label("Ｃarcinoma ﬁbrosis")  # full-width C, "fi" ligature
    assert r.normalized == "carcinoma fibrosis"
    assert rules(r) == ["nfkc"]


@pytest.mark.parametrize("label", [
    "Acute promyelocytic leukemia (AML with t(15;17) with variants",   # row 851
    "AML with t(8;21)(q22;q22); AML 1/ETO)",                           # row 853
])
def test_unbalanced_brackets_are_flagged(label):
    assert clean_label(label).flags == ["unbalanced brackets in label"]
