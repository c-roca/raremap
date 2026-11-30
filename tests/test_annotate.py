import pandas as pd

from raremap.annotate import annotate_table


def annotate(topography):
    df = pd.DataFrame({"entity": ["Some tumour"], "icdo3_topography": [topography]})
    return annotate_table(df, "entity", "x.csv", topography_column="icdo3_topography")["annotations"][0]


def test_codes_become_one_criterion_and_text_is_kept():
    ann = annotate("C30.0;C31")
    assert ann["icdo3_topography_text"] == "C30.0;C31"
    assert ann["icdo3_criteria"] == [{"topography": ["C30.0", "C31"]}]


def test_row_without_codes_gets_empty_criteria_list():
    ann = annotate(None)
    assert ann["icdo3_criteria"] == []
    assert "icdo3_topography_text" not in ann
