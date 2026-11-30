"""The schema accepts ICD-O-3 codes and ranges, and rejects malformed items."""

from pathlib import Path

import pytest
from linkml.validator import validate

SCHEMA = str(Path(__file__).resolve().parents[1] / "schema" / "raremap.yaml")


def errors(criterion: dict) -> list[str]:
    report = validate(criterion, SCHEMA, target_class="Icdo3Criterion")
    return [r.message for r in report.results]


@pytest.mark.parametrize("item", ["C56", "C30.0", "C18-C20", "C38.1-C38.3", "C30.0-C31"])
def test_topography_accepts_codes_and_ranges(item):
    assert errors({"topography": [item], "excluded_topography": [item]}) == []


@pytest.mark.parametrize("item", [
    "18.2-18.9",   # no "C": flagged for review, never fixed
    "CC51.0",      # double C: fixed by the parser before validation
    "C51.0.",      # trailing dot
    "C18-19",      # right end without C
    "C5",
    "C30.00",
])
def test_topography_rejects_malformed(item):
    assert errors({"topography": [item]}) != []
    assert errors({"excluded_topography": [item]}) != []


@pytest.mark.parametrize("item", [
    "8480/3", "8620", "8010-8020", "8010/3-8020/3",
    "8480/3-8481",  # behaviour on one end only: real source data (row 163)
])
def test_morphology_accepts_codes_and_ranges(item):
    assert errors({"morphology": [item]}) == []


@pytest.mark.parametrize("item", [
    "8071-72",     # short right end: the parser expands it to 8071-8072
    "/34",
    "8480/34",
    "848",
    "-8512",
    "poorly diff",
])
def test_morphology_rejects_malformed(item):
    assert errors({"morphology": [item]}) != []


@pytest.mark.parametrize("criterion", [
    {},
    {"excluded_topography": ["C31.2"]},       # exclusion alone is not enough
    {"topography": []},
    {"topography": [], "morphology": []},
    {"topography": ["C11"], "morphology": []},  # empty lists are never written
])
def test_criterion_needs_topography_or_morphology(criterion):
    assert errors(criterion) != []


@pytest.mark.parametrize("criterion", [
    {"topography": ["C11"]},
    {"morphology": ["8082/3"]},
    {"topography": ["C11"], "excluded_topography": ["C11.1"], "morphology": ["8082/3"]},
])
def test_criterion_with_topography_or_morphology_is_valid(criterion):
    assert errors(criterion) == []


def annotation_set_with(**fields) -> dict:
    annotation = {
        "row_id": "row-0001", "input_label": "x",
        "confidence": "none", "match_method": "no_match", "needs_review": True,
        **fields,
    }
    return {"source_file": "x.csv", "label_column": "entity", "tool_version": "0.1.0",
            "annotations": [annotation]}


def test_row_without_codes_has_empty_criteria_list():
    # e.g. Excel row 872: no ICD-O-3 code at all
    report = validate(annotation_set_with(icdo3_criteria=[]), SCHEMA, target_class="AnnotationSet")
    assert [r.message for r in report.results] == []


def test_row_without_codes_rejects_empty_criterion():
    report = validate(annotation_set_with(icdo3_criteria=[{}]), SCHEMA, target_class="AnnotationSet")
    assert report.results


def test_annotation_holds_one_criterion_per_segment():
    annotation_set = {
        "source_file": "x.csv", "label_column": "entity", "tool_version": "0.1.0",
        "annotations": [{
            "row_id": "row-0001", "input_label": "x",
            "confidence": "none", "match_method": "no_match", "needs_review": True,
            "icdo3_topography_text": "C18, C19, C20",
            "icdo3_morphology_text": "C18, C19: 8020/3; C20: 8140/3",
            "icdo3_criteria": [
                {"topography": ["C18", "C19"], "morphology": ["8020/3"]},
                {"topography": ["C20"], "morphology": ["8140/3"]},
            ],
        }],
    }
    report = validate(annotation_set, SCHEMA, target_class="AnnotationSet")
    assert [r.message for r in report.results] == []


def test_flat_icdo3_slots_are_gone():
    annotation_set = {
        "source_file": "x.csv", "label_column": "entity", "tool_version": "0.1.0",
        "annotations": [{
            "row_id": "row-0001", "input_label": "x",
            "confidence": "none", "match_method": "no_match", "needs_review": True,
            "icdo3_topography": ["C18"],
        }],
    }
    report = validate(annotation_set, SCHEMA, target_class="AnnotationSet")
    assert report.results  # unknown slot is an error


def test_morphology_note_values():
    ok = validate(annotation_set_with(icdo3_morphology_note="borderline"), SCHEMA,
                  target_class="AnnotationSet")
    assert ok.results == []
    bad = validate(annotation_set_with(icdo3_morphology_note="something else"), SCHEMA,
                   target_class="AnnotationSet")
    assert bad.results
