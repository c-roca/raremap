"""Tests for scripts/extract_rarecarenet.py.

All rows here are made-up placeholders shaped like the source sheet;
no real data is used and no network or real file is needed.
"""

import csv
import sys
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import extract_rarecarenet as ex  # noqa: E402


def row(n, rare=None, tier=None, label=None, topo=None, morph=None):
    return {"row": n, "rare": rare, "tier": tier, "label": label, "topography": topo, "morphology": morph}


# --- clean_label -------------------------------------------------------------

def test_clean_label_strips_indent_and_inner_spaces():
    assert ex.clean_label("       Tumour  of   site ") == "Tumour of site"


def test_clean_label_removes_trailing_footnote_marker():
    assert ex.clean_label("Sarcoma of site *") == "Sarcoma of site"
    assert ex.clean_label("Sarcoma of site*") == "Sarcoma of site"


def test_clean_label_blank():
    assert ex.clean_label(None) == ""
    assert ex.clean_label("   ") == ""


# --- clean_codes -------------------------------------------------------------

def test_clean_codes_tidies_separators_and_ranges():
    assert ex.clean_codes("8000- 8001, 8003,8004,  8010") == "8000-8001, 8003, 8004, 8010"


def test_clean_codes_accepts_numbers():
    assert ex.clean_codes(8070) == "8070"


def test_clean_codes_keeps_site_prefix_as_written():
    assert ex.clean_codes("C18, C19: 8020-8022,8140") == "C18, C19: 8020-8022, 8140"


def test_clean_codes_topography():
    assert ex.clean_codes("C30.0,C31", ex.TOPOGRAPHY_CODE) == "C30.0, C31"


def test_clean_codes_note_without_codes_becomes_blank():
    assert ex.clean_codes("new morphology, no code yet") == ""
    assert ex.clean_codes(None) == ""


# --- has_footnote ------------------------------------------------------------

@pytest.mark.parametrize(
    "label, expected",
    [("Sarcoma of site *", True), ("Sarcoma of site*  ", True), ("Sarcoma of site", False), (None, False)],
)
def test_has_footnote(label, expected):
    assert ex.has_footnote(label) is expected


# --- morphology_note ---------------------------------------------------------

@pytest.mark.parametrize(
    "cell, expected",
    [
        ("malignancy without ICD-O morphology code", "no_icdo_code"),
        ("Malignancy without ICD-O  morphology code ", "no_icdo_code"),
        ("new morphology. ICD-O code not available", "new_morphology"),
        ("new morphology. ICD-O code not available.", "new_morphology"),
        ("ICD-O code not available", "new_morphology"),
        ("some note we have not seen", ex.OTHER_NOTE),
        ("8070, 8071", ""),
        (8070, ""),
        (None, ""),
    ],
)
def test_morphology_note(cell, expected):
    assert ex.morphology_note(cell) == expected


# --- classify_row ------------------------------------------------------------

@pytest.mark.parametrize(
    "r, expected",
    [
        (row(1, "R", 1, "FAMILY A"), (1, True)),
        (row(1, "R", 2, "Entity a"), (2, True)),
        (row(1, None, 1, "FAMILY B"), (1, False)),
        (row(1, None, 2, "Entity b"), (2, False)),
        (row(1, None, 3, "   Subtype"), (3, False)),
        (row(1, None, None, "FAMILY WITHOUT TIER"), (1, False)),  # upper case -> tier 1
        (row(1, None, None, "* a footnote"), None),
        (row(1, None, "Abbrev = text", None), None),
    ],
)
def test_classify_row(r, expected):
    assert ex.classify_row(r) == expected


# --- build_records -----------------------------------------------------------

def test_build_records_carries_family_and_rarity():
    rows = [
        row(5, "R", 1, "FAMILY A", "C01", "8000-8001"),
        row(6, "R", 2, "Entity a1", "C01", "8010"),
        row(7, None, 3, "   Subtype a1x", "C01", 8011),
        row(8, None, 2, "Entity a2 (common)", "C01", "8020"),
        row(9, None, 3, "   Subtype a2x", None, 8021),
        row(10, None, 1, "FAMILY B", None, "9000"),
    ]
    records, skipped, notes = ex.build_records(rows)
    assert skipped == [] and notes == []
    by_entity = {r["entity"]: r for r in records}
    assert by_entity["Subtype a1x"]["family"] == "FAMILY A"
    assert by_entity["Subtype a1x"]["is_rare"] == "true"  # from rare tier-2 parent
    assert by_entity["Subtype a2x"]["is_rare"] == "false"  # from common tier-2 parent
    assert by_entity["FAMILY B"]["family"] == "FAMILY B"


def test_build_records_keeps_blank_topography_blank():
    records, _, _ = ex.build_records([
        row(5, "R", 2, "Entity", "C01", "8010"),
        row(6, None, 3, "   Subtype", None, "8011"),
    ])
    assert records[1]["icdo3_topography"] == ""  # not copied from the parent


def test_build_records_skips_footnotes_and_reports_notes():
    rows = [
        row(5, None, None, "FAMILY WITHOUT TIER", "C34", "8000"),
        row(6, None, 2, "Entity", None, "a note instead of codes"),
        row(7, None, None, "* footnote text"),
    ]
    records, skipped, notes = ex.build_records(rows)
    assert [r["entity"] for r in records] == ["FAMILY WITHOUT TIER", "Entity"]
    assert records[1]["icdo3_morphology"] == ""
    assert records[1]["icdo3_morphology_note"] == ex.OTHER_NOTE
    assert [n for n, _ in skipped] == [7]
    assert [n for n, _ in notes] == [5, 6]


def test_build_records_source_row_footnote_and_note_columns():
    records, _, notes = ex.build_records([
        row(12, "R", 2, "Sarcoma of site *", "C49", "8800"),
        row(13, None, 3, "   Subtype", "C49", "malignancy without ICD-O morphology code"),
    ])
    assert [r["source_row"] for r in records] == [12, 13]
    assert [r["has_footnote"] for r in records] == ["true", "false"]
    assert records[0]["entity"] == "Sarcoma of site"
    assert [r["icdo3_morphology_note"] for r in records] == ["", "no_icdo_code"]
    assert records[1]["icdo3_morphology"] == ""
    assert notes == []  # known notes are not reported as problems


def test_same_label_in_two_families_gets_distinct_source_rows():
    records, _, _ = ex.build_records([
        row(5, "R", 1, "FAMILY A"),
        row(6, None, 3, "   Squamous carcinoma", "C01", "8070"),
        row(7, "R", 1, "FAMILY B"),
        row(8, None, 3, "   Squamous carcinoma", "C02", "8070"),
    ])
    twins = [r for r in records if r["entity"] == "Squamous carcinoma"]
    assert [(r["family"], r["source_row"]) for r in twins] == [("FAMILY A", 6), ("FAMILY B", 8)]


# --- end to end on a tiny made-up workbook -------------------------------------

def test_main_writes_csv_without_incidence_columns(tmp_path, capsys):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append([None])  # blank rows above the header, as in the source
    ws.append(["R=rare", "Tier", "Tumour", "Crude incidence rate", "95% CI", None, None,
               "ICD-O-3 Topography code ", "ICD-O-3 Morphology code "])
    ws.append(["R", 1, "FAMILY A", 0.5, 0.4, 0.6, 99, "C01", "8000"])
    ws.append([None, 3, "   Subtype *", 111, None, None, None, "C01", 8001])
    ws.append([None, 3, "   Other subtype", 111, None, None, None, "C01",
               "new morphology. ICD-O code not available"])
    ws.append([None] * 9)
    xlsx = tmp_path / "in.xlsx"
    wb.save(xlsx)
    out = tmp_path / "out" / "list.csv"

    assert ex.main([str(xlsx), "--out", str(out), "--sample", "1"]) == 0

    with out.open() as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == ex.OUTPUT_COLUMNS
        rows = list(reader)
    assert rows == [
        {"source_row": "3", "tier": "1", "family": "FAMILY A", "entity": "FAMILY A",
         "has_footnote": "false", "is_rare": "true", "icdo3_topography": "C01",
         "icdo3_morphology": "8000", "icdo3_morphology_note": ""},
        {"source_row": "4", "tier": "3", "family": "FAMILY A", "entity": "Subtype",
         "has_footnote": "true", "is_rare": "false", "icdo3_topography": "C01",
         "icdo3_morphology": "8001", "icdo3_morphology_note": ""},
        {"source_row": "5", "tier": "3", "family": "FAMILY A", "entity": "Other subtype",
         "has_footnote": "false", "is_rare": "false", "icdo3_topography": "C01",
         "icdo3_morphology": "", "icdo3_morphology_note": "new_morphology"},
    ]
    text = out.read_text()
    assert "0.5" not in text
    assert "ICD-O code not available" not in text  # only the category, never the source text
    assert "Wrote 3 rows" in capsys.readouterr().out


def test_read_rows_requires_header(tmp_path):
    wb = openpyxl.Workbook()
    wb.active.append(["no", "header", "here"])
    xlsx = tmp_path / "bad.xlsx"
    wb.save(xlsx)
    with pytest.raises(ValueError):
        ex.read_rows(xlsx)
