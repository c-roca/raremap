"""Read any input table and write raremap results."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import yaml


def read_table(path: str | Path, sheet: str | int = 0) -> pd.DataFrame:
    """Read a CSV, TSV or Excel file into a DataFrame of strings."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(path, sheet_name=sheet, dtype=str)
    if suffix == ".tsv":
        return pd.read_csv(path, sep="\t", dtype=str)
    if suffix == ".csv":
        return pd.read_csv(path, dtype=str)
    raise ValueError(f"Unsupported file type: {suffix} (use .csv, .tsv or .xlsx)")


def write_yaml(data: dict, path: str | Path) -> None:
    """Write the annotation set as YAML (the format the LinkML schema validates)."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(data, fh, sort_keys=False, allow_unicode=True)


def flatten_cell(value: object) -> object:
    """One TSV cell: lists of codes joined by ";", nested objects as compact JSON.

    >>> flatten_cell(["C30.0", "C31"])
    'C30.0;C31'
    >>> flatten_cell([{"topography": ["C11"]}])
    '[{"topography":["C11"]}]'
    """
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return ";".join(value)
    if isinstance(value, (list, dict)):
        return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    return value


def write_annotated_table(df: pd.DataFrame, annotations: list[dict], path: str | Path) -> None:
    """Write the original table with the new code columns appended (TSV)."""
    flat = []
    for ann in annotations:
        row = {}
        for key, value in ann.items():
            if key in {"input_label", "tier", "family"}:
                continue  # already in the original table
            row[f"raremap_{key}"] = flatten_cell(value)
        flat.append(row)
    out = pd.concat([df.reset_index(drop=True), pd.DataFrame(flat)], axis=1)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(path, sep="\t", index=False)


CHANGE_LOG_COLUMNS = ["source_row", "field", "original", "fixed", "rule"]


def write_change_log(changes: list, path: str | Path) -> None:
    """Write content changes (source_row, field, original, fixed, rule) as TSV."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    rows = [[getattr(c, col) for col in CHANGE_LOG_COLUMNS] for c in changes]
    pd.DataFrame(rows, columns=CHANGE_LOG_COLUMNS).to_csv(path, sep="\t", index=False)
