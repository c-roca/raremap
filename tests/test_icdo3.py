"""ICD-O-3 cell parser (Task 2, step 2b).

Examples are real RARECAREnet cells, named by source_row. Long code lists
are shortened; the part each test is about is kept as in the source.
"""

from raremap.icdo3 import parse_icdo3


def rules(result):
    return [(c.field, c.original, c.fixed, c.rule) for c in result.changes]


# -- topography fixes --------------------------------------------------------

def test_missing_comma_between_topography_codes_row_102():
    r = parse_icdo3("C00.0-C00.9 C02.0-C02.3, C02.9", "8000-8001, 8003", "102")
    assert rules(r) == [("icdo3_topography", "C00.0-C00.9 C02.0-C02.3",
                         "C00.0-C00.9, C02.0-C02.3", "missing_comma")]
    assert r.criteria[0]["topography"] == ["C00.0-C00.9", "C02.0-C02.3", "C02.9"]


def test_and_becomes_comma_in_topography_row_634():
    r = parse_icdo3("all cancers sites except C56, C58 and C62", "9060-9063, 9064", "634")
    assert rules(r) == [("icdo3_topography", "C58 and C62", "C58, C62", "and_to_comma")]
    assert r.criteria == [{"excluded_topography": ["C56", "C58", "C62"],
                           "morphology": ["9060-9063", "9064"]}]


def test_double_c_row_764():
    r = parse_icdo3("C44.0-C44.9, CC51.0-C51.9, C60.0", "8013, 8041", "764")
    assert ("icdo3_topography", "CC51.0-C51.9", "C51.0-C51.9", "double_c") in rules(r)


def test_trailing_dot_topography_row_785():
    r = parse_icdo3("C75.0.", "8000-8001, 8010-8012", "785")
    assert rules(r) == [("icdo3_topography", "C75.0.", "C75.0", "trailing_dot")]
    assert r.criteria[0]["topography"] == ["C75.0"]


def test_range_gets_c_on_right_end_row_744():
    # site list inside the morphology cell
    r = parse_icdo3("", "C34.0-34.9: 8240, 8249, C74.0-74.9: 8700", "744")
    assert rules(r) == [
        ("icdo3_morphology", "C34.0-34.9", "C34.0-C34.9", "range_add_c"),
        ("icdo3_morphology", "C74.0-74.9", "C74.0-C74.9", "range_add_c"),
    ]
    assert r.criteria == [{"topography": ["C34.0-C34.9"], "morphology": ["8240", "8249"]},
                          {"topography": ["C74.0-C74.9"], "morphology": ["8700"]}]


def test_missing_comma_and_double_c_together_row_765():
    r = parse_icdo3("C44.0-C44.9, CC51.0-C51.9, C60.0, C60.9 C63.2", "8013, 8041", "765")
    assert r.criteria[0]["topography"] == ["C44.0-C44.9", "C51.0-C51.9", "C60.0", "C60.9", "C63.2"]


# -- morphology fixes --------------------------------------------------------

def test_short_range_is_written_in_full_row_280():
    r = parse_icdo3("C34", "8012, 8014, 8034, 8071-72, 8123", "280")
    assert rules(r) == [("icdo3_morphology", "8071-72", "8071-8072", "short_range")]
    assert r.criteria == [{"topography": ["C34"],
                           "morphology": ["8012", "8014", "8034", "8071-8072", "8123"]}]


def test_semicolon_becomes_comma_row_517():
    r = parse_icdo3("C65.9, C66.9", "8004, 8051-8076; 8123", "517")
    assert rules(r) == [("icdo3_morphology", "8051-8076;", "8051-8076,", "semicolon")]
    assert r.criteria[0]["morphology"] == ["8004", "8051-8076", "8123"]


def test_semicolons_without_spaces_row_632():
    r = parse_icdo3("", "9270; 9290;9330; 9342", "632")
    assert [c.rule for c in r.changes] == ["semicolon"] * 3
    assert r.criteria == [{"morphology": ["9270", "9290", "9330", "9342"]}]


def test_missing_comma_between_morphology_codes_row_260():
    r = parse_icdo3("C18", "8250, 8254 8255", "260")
    assert rules(r) == [("icdo3_morphology", "8254 8255", "8254, 8255", "missing_comma")]


def test_trailing_dot_morphology_row_28():
    r = parse_icdo3("C32", "8980, 8981, 8982.", "28")
    assert rules(r) == [("icdo3_morphology", "8982.", "8982", "trailing_dot")]


def test_dedupe_within_a_criterion():
    # no duplicate in the real list; made-up example
    r = parse_icdo3("C34, C34", "8012, 8012", "x")
    assert r.criteria == [{"topography": ["C34"], "morphology": ["8012"]}]
    assert [c.rule for c in r.changes] == ["dedupe", "dedupe"]


# -- exclusions --------------------------------------------------------------

def test_not_in_is_read_as_exclusion():
    # row 163 without its unreadable item (see the flag test below)
    r = parse_icdo3("C18.0, C19 (NOT in C18.1)", "8480/3-8481", "163")
    assert r.criteria == [{"topography": ["C18.0", "C19"], "excluded_topography": ["C18.1"],
                           "morphology": ["8480/3-8481"]}]
    assert r.flags == []


def test_all_sites_except_in_a_segment_head_row_744():
    r = parse_icdo3("", "8700 all cancer sites except: C15.0-C26.9, C73.9: 8002, 8013", "744")
    assert r.criteria[-1] == {"excluded_topography": ["C15.0-C26.9", "C73.9"],
                              "morphology": ["8002", "8013"]}


# -- site segments -----------------------------------------------------------

def test_codes_before_first_segment_pair_with_topography_row_102():
    r = parse_icdo3("C00.0-C00.9, C02.9", "8000-8001, 8003 C00.0-C00.9: 8090, 8091", "102")
    assert r.criteria == [
        {"topography": ["C00.0-C00.9", "C02.9"], "morphology": ["8000-8001", "8003"]},
        {"topography": ["C00.0-C00.9"], "morphology": ["8090", "8091"]},
    ]


def test_fully_segmented_cell_ignores_topography_union_row_700():
    r = parse_icdo3("C51.0-C52.9, C56.9-C57.9",
                    "C51.0-C52.9, C56.9-C57.9: 8710-8711, 8800-8902 C51.0-C52.9: 8940", "700")
    assert r.criteria == [
        {"topography": ["C51.0-C52.9", "C56.9-C57.9"], "morphology": ["8710-8711", "8800-8902"]},
        {"topography": ["C51.0-C52.9"], "morphology": ["8940"]},
    ]


# -- flagged, never fixed ----------------------------------------------------

def test_topography_without_c_is_flagged_row_163():
    r = parse_icdo3("C18.0, 18.2-18.9, C19 (NOT in C18.1)", "8480/3-8481", "163")
    assert r.criteria == []
    assert "topography '18.2-18.9': topography code without C" in r.flags
    assert r.changes == []


def test_range_without_start_is_flagged_row_785():
    r = parse_icdo3("C75.0", "8504, 8510, -8512, 8514", "785")
    assert r.criteria == []
    assert "morphology '-8512': range without a start" in r.flags


def test_two_digit_behaviour_is_flagged_row_815():
    r = parse_icdo3("C71, C72, C75.3", "C75.3: 9362 C71, C72: 9392/34, 9470-9474", "815")
    assert r.criteria == [{"topography": ["C75.3"], "morphology": ["9362"]}]
    assert "morphology '9392/34': behaviour code with more than one digit" in r.flags
    assert "criterion left out: segment 'C71, C72'" in r.flags


def test_poorly_diff_free_text_is_flagged_row_744():
    r = parse_icdo3("all sites (except poorly diff in the lung C34.0-34.9)", "C73.9: 8002", "744")
    assert r.criteria == [{"topography": ["C73.9"], "morphology": ["8002"]}]
    assert any("free text" in f for f in r.flags)
    assert r.changes == []  # the C34.0-34.9 inside free text is not fixed


def test_other_free_text_is_flagged_row_764():
    r = parse_icdo3("C44.0-C44.9", "8013, 8041, 8246 and 8247 in all sites", "764")
    assert r.criteria == []
    assert ("icdo3_morphology", "8246 and 8247", "8246, 8247", "and_to_comma") in rules(r)
    assert "morphology '8247 in all sites': free text" in r.flags


def test_one_digit_sites_are_flagged_with_likely_codes_row_28():
    r = parse_icdo3("C32", "C32: 8140; C7, C8: 8000", "28")
    assert r.criteria == [{"topography": ["C32"], "morphology": ["8140"]}]
    assert "topography 'C7, C8' not valid ICD-O-3; likely C07, C08" in r.flags
    assert "criterion left out: segment 'C7, C8'" in r.flags
    assert not any("C07" in c.fixed for c in r.changes)  # never fixed


def test_one_digit_range_is_flagged_with_likely_codes_row_660():
    r = parse_icdo3("", "8700 all cancer sites except C40.0-C41.9, C7-C8, C60: 8940", "660")
    assert "topography 'C7-C8' not valid ICD-O-3; likely C07-C08" in r.flags


# -- rules added after review ------------------------------------------------

def test_and_becomes_comma_in_morphology_row_750():
    r = parse_icdo3("C15-C26, C48", "8152 and 8157", "750")
    assert ("icdo3_morphology", "8152 and 8157", "8152, 8157", "and_to_comma") in rules(r)
    assert r.criteria == [{"topography": ["C15-C26", "C48"], "morphology": ["8152", "8157"]}]


def test_all_sites_except_is_case_insensitive_row_770():
    r = parse_icdo3("All cancer sites except C15-C26, C34, C63.2", "8013, 8041-8045", "770")
    assert r.criteria == [{"excluded_topography": ["C15-C26", "C34", "C63.2"],
                           "morphology": ["8013", "8041-8045"]}]


def test_borderline_text_after_slash_1_is_dropped_row_801():
    r = parse_icdo3("C71, C72", "9421/1 bordeline tumour", "801")
    assert rules(r) == [("icdo3_morphology", "9421/1 bordeline tumour", "9421/1",
                         "borderline_text_dropped")]
    assert r.criteria == [{"topography": ["C71", "C72"], "morphology": ["9421/1"]}]
    assert r.morphology_note == "" and r.flags == []


def test_borderline_malignancy_after_slash_1_is_dropped_row_810():
    r = parse_icdo3("C71, C72", "9383/1 borderline malignancy", "810")
    assert [c.rule for c in r.changes] == ["borderline_text_dropped"]
    assert r.criteria[0]["morphology"] == ["9383/1"]


def test_borderline_without_behaviour_sets_note_row_481():
    r = parse_icdo3("C62", "8590-8592 borderline malignancy", "481")
    assert rules(r) == [("icdo3_morphology", "8590-8592 borderline malignancy", "8590-8592",
                         "borderline_note")]
    assert r.criteria == [{"topography": ["C62"], "morphology": ["8590-8592"]}]  # no /1 added
    assert r.morphology_note == "borderline" and r.flags == []


def test_borderline_with_invalid_code_is_flagged_row_668():
    r = parse_icdo3("C47.0", "8825.1 borderline malignancy", "668")
    assert r.criteria == [] and r.changes == []
    assert "morphology '8825.1 borderline malignancy': '8825.1' is not a valid ICD-O-3 code" in r.flags


def test_borderline_excluded_from_analyses_row_412():
    cell = ("8620/1 this is included in the list however it will not be included "
            "in the analyses because border line")
    r = parse_icdo3("C56", cell, "412")
    assert r.criteria == [{"topography": ["C56"], "morphology": ["8620/1"]}]
    assert [c.rule for c in r.changes] == ["borderline_excluded_from_analyses"]
    assert r.morphology_note == "borderline"
    assert r.flags == ["source says included in list but excluded from analyses (borderline)"]


def test_not_in_moves_code_to_own_criterion_row_52():
    r = parse_icdo3("C00-C06, C30.0, C31", "8140, 8144 (not in C30.0, C31), 8147", "52")
    assert r.criteria == [
        {"topography": ["C00-C06", "C30.0", "C31"], "morphology": ["8140", "8147"]},
        {"topography": ["C00-C06", "C30.0", "C31"], "excluded_topography": ["C30.0", "C31"],
         "morphology": ["8144"]},
    ]
    assert rules(r) == [("icdo3_morphology", "8144 (not in C30.0, C31)",
                         "8144 (own criterion, excluded_topography: C30.0, C31)",
                         "not_in_own_criterion")]
    assert r.flags == []


def test_not_in_inside_a_segment_row_28():
    r = parse_icdo3("C00-C14", "C00-C06, C31: 8140, 8144 (not in C30.0, C31), 8147", "28")
    assert r.criteria[1] == {"topography": ["C00-C06", "C31"],
                             "excluded_topography": ["C30.0", "C31"], "morphology": ["8144"]}


# -- rows without codes ------------------------------------------------------

def test_no_icdo_code_note_gives_no_criterion_row_465():
    r = parse_icdo3("C63.0, C63.1", "", "465", morphology_note="no_icdo_code")
    assert r.criteria == [] and r.flags == []


def test_empty_cells_give_no_criterion_row_872():
    r = parse_icdo3("", "", "872", morphology_note="new_morphology")
    assert r.criteria == [] and r.flags == [] and r.changes == []


def test_topography_only_row_is_one_criterion():
    assert parse_icdo3("C30.0, C31", "").criteria == [{"topography": ["C30.0", "C31"]}]
