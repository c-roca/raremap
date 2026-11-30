"""Turn each input row into a DiseaseAnnotation (see schema/raremap.yaml)."""

from __future__ import annotations

from datetime import date

import pandas as pd

from . import __version__
from .icdo3 import Change, parse_icdo3
from .normalize import clean_label, normalize_label


def empty_annotation(row_id: str, label: str) -> dict:
    """An annotation with no codes yet, flagged for review."""
    return {
        "row_id": row_id,
        "input_label": label,
        "normalized_label": normalize_label(label),
        "confidence": "none",
        "match_method": "no_match",
        "needs_review": True,
        "review_reason": "No lookup performed yet",
        "candidates_considered": 0,
    }


def annotate_table(
    df: pd.DataFrame,
    label_column: str,
    source_file: str,
    topography_column: str | None = None,
    tier_column: str | None = None,
    family_column: str | None = None,
    morphology_column: str | None = None,
    note_column: str | None = None,
    id_column: str | None = None,
    change_log: list[Change] | None = None,
) -> dict:
    """Build the AnnotationSet for a table.

    For now this normalises labels, parses the ICD-O-3 cells into criteria
    (see icdo3.py) and carries over the RARECAREnet columns. Lookups (OLS,
    Orphanet) and the optional LLM step are added in later tasks; see
    CLAUDE.md.

    ``id_column`` (e.g. source_row) identifies rows in the change log; when
    it is not given, the row_id is used. Every label and ICD-O-3 content
    change is appended to ``change_log`` when a list is passed.
    """
    if label_column not in df.columns:
        raise KeyError(f"Column '{label_column}' not found. Columns: {list(df.columns)}")

    annotations = []
    for i, row in df.iterrows():
        label = str(row[label_column]).strip()
        ann = empty_annotation(f"row-{i + 1:04d}", label)
        source_row = _cell(row, id_column) or ann["row_id"]
        cleaned = clean_label(label)
        ann["search_label"] = cleaned.search
        if cleaned.flags:
            ann["needs_review"] = True
            ann["review_reason"] += "; label: " + "; ".join(cleaned.flags)
        if change_log is not None:
            change_log.extend(Change(source_row, *c) for c in cleaned.changes)
        if tier_column and pd.notna(row.get(tier_column)):
            ann["tier"] = int(row[tier_column])
        if family_column and pd.notna(row.get(family_column)):
            ann["family"] = str(row[family_column]).strip()
        if topography_column or morphology_column:
            topography = _cell(row, topography_column)
            morphology = _cell(row, morphology_column)
            if topography:
                ann["icdo3_topography_text"] = topography
            if morphology:
                ann["icdo3_morphology_text"] = morphology
            note = _cell(row, note_column)
            parsed = parse_icdo3(topography, morphology, source_row, note)
            if parsed.morphology_note or note:
                ann["icdo3_morphology_note"] = parsed.morphology_note or note
            # A row with no codes gets an empty list, never an empty criterion.
            ann["icdo3_criteria"] = parsed.criteria
            if parsed.flags:
                ann["needs_review"] = True
                ann["review_reason"] += "; ICD-O-3: " + "; ".join(parsed.flags)
            if change_log is not None:
                change_log.extend(parsed.changes)
        # TODO task 3-5: search sources, expand xrefs, choose best candidate,
        # set confidence / match_method / needs_review accordingly.
        annotations.append(ann)

    return {
        "source_file": source_file,
        "label_column": label_column,
        "created_on": date.today().isoformat(),
        "tool_version": __version__,
        "annotations": annotations,
    }


def _cell(row: pd.Series, column: str | None) -> str:
    """The stripped text of a cell, or "" when the column is absent or blank."""
    if not column or pd.isna(row.get(column)):
        return ""
    return str(row[column]).strip()
