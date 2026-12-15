import pandas as pd

from raremap.annotate import annotate_table


def annotate(topography, morphology=None, note=None, change_log=None):
    df = pd.DataFrame({"source_row": ["280"], "entity": ["Some tumour"],
                       "topo": [topography], "morph": [morphology], "note": [note]})
    result = annotate_table(df, "entity", "x.csv", topography_column="topo",
                            morphology_column="morph", note_column="note",
                            id_column="source_row", change_log=change_log)
    return result["annotations"][0]


def test_cells_become_criteria_and_text_is_kept():
    ann = annotate("C30.0, C31", "8070/3")
    assert ann["icdo3_topography_text"] == "C30.0, C31"
    assert ann["icdo3_morphology_text"] == "8070/3"
    assert ann["icdo3_criteria"] == [{"topography": ["C30.0", "C31"], "morphology": ["8070/3"]}]


def test_row_without_codes_gets_empty_criteria_list():
    ann = annotate(None)
    assert ann["icdo3_criteria"] == []
    assert "icdo3_topography_text" not in ann


def test_changes_are_logged_with_source_row():
    log = []
    annotate("C34", "8071-72", change_log=log)
    assert [(c.source_row, c.field, c.original, c.fixed, c.rule) for c in log
            if c.field.startswith("icdo3")] == [
        ("280", "icdo3_morphology", "8071-72", "8071-8072", "short_range")]


def test_label_changes_are_logged_and_search_label_set():
    log = []
    df = pd.DataFrame({"source_row": ["34"], "entity": ["Adenocarcinoma NOS"]})
    ann = annotate_table(df, "entity", "x.csv", id_column="source_row", change_log=log)["annotations"][0]
    assert ann["normalized_label"] == "adenocarcinoma, nos"
    assert ann["search_label"] == "adenocarcinoma"
    assert [(c.source_row, c.field, c.rule) for c in log] == [
        ("34", "normalized_label", "nos_comma"), ("34", "search_label", "nos_stripped")]


def test_label_flag_sets_review_reason():
    df = pd.DataFrame({"entity": ["Small cell ≠ NET"]})
    ann = annotate_table(df, "entity", "x.csv")["annotations"][0]
    assert "label: label says '≠ NET'" in ann["review_reason"]


def test_flags_set_needs_review_and_reason():
    ann = annotate("C75.0", "8510, -8512")
    assert ann["needs_review"] is True
    assert "ICD-O-3: morphology '-8512': range without a start" in ann["review_reason"]
    assert ann["icdo3_criteria"] == []


def test_borderline_note_is_set():
    assert annotate("C62", "8590-8592 borderline malignancy")["icdo3_morphology_note"] == "borderline"


def test_note_from_source_table_is_carried_over():
    ann = annotate("C64", None, note="no_icdo_code")
    assert ann["icdo3_morphology_note"] == "no_icdo_code"
    assert ann["icdo3_criteria"] == []
