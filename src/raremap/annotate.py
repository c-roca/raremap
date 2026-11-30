"""Turn each input row into a DiseaseAnnotation (see schema/raremap.yaml)."""

from __future__ import annotations

from datetime import date

import pandas as pd

from . import __version__
from .normalize import normalize_label, split_codes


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
) -> dict:
    """Build the AnnotationSet for a table.

    For now this only normalises labels and carries over the RARECAREnet
    columns. Lookups (OLS, Orphanet) and the optional LLM step are added in
    later tasks; see CLAUDE.md.
    """
    if label_column not in df.columns:
        raise KeyError(f"Column '{label_column}' not found. Columns: {list(df.columns)}")

    annotations = []
    for i, row in df.iterrows():
        label = str(row[label_column]).strip()
        ann = empty_annotation(f"row-{i + 1:04d}", label)
        if tier_column and pd.notna(row.get(tier_column)):
            ann["tier"] = int(row[tier_column])
        if family_column and pd.notna(row.get(family_column)):
            ann["family"] = str(row[family_column]).strip()
        if topography_column:
            # Simple split for now; the ICD-O-3 cell parser (Task 2, step 2)
            # will build criteria from both topography and morphology cells.
            codes = split_codes(row.get(topography_column))
            if codes:
                ann["icdo3_topography_text"] = str(row[topography_column]).strip()
            # A row with no codes gets an empty list, never an empty criterion.
            ann["icdo3_criteria"] = [{"topography": codes}] if codes else []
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
