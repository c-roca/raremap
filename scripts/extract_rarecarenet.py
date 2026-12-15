"""Extract the RARECAREnet list of rare cancers into a clean CSV.

Input: the RARECAREnet spreadsheet (one sheet, header row with "Tumour").
Output: CSV with columns

    source_row, tier, family, entity, has_footnote, is_rare,
    icdo3_topography, icdo3_morphology, icdo3_morphology_note

``source_row`` is the Excel row number: a stable id for provenance, because
entity labels repeat across families.

Only names and ICD-O-3 codes are kept. The incidence columns are never read.

The CSV keeps the source content. Only formatting is normalised: whitespace,
spacing around separators, and the trailing "*" recorded in ``has_footnote``.
No code is ever changed here, even when it looks wrong. Content fixes (Task 2
label rules and ICD-O-3 code parser) happen later and are each logged as
(source_row, field, original, fixed, rule).

How the source sheet is laid out (checked by hand, Dec 2015 version):
- "R=rare" column: "R" for rare entities, empty otherwise. Tier-3 rows are
  always empty here; they take their rarity from the tier-2 row above them.
- "Tier" column: 1, 2 or 3. Tier-1 labels are UPPER CASE and name the family.
- Some cells are blank in the source (e.g. topography for lymphoid diseases).
  Blank stays blank: we do not fill in codes from other rows.
- Footnote rows sit inside the table; they have no tier and are skipped.
  Labels that point to a footnote end with "*" (``has_footnote``).
- Some morphology cells hold a note instead of codes. We keep a short
  category (``icdo3_morphology_note``), never the source text.

Usage:
    python scripts/extract_rarecarenet.py data/raw/rarecarenet_list_dec15.xlsx \
        --out data/rarecarenet/rarecarenet_list.csv --sample 10
"""

from __future__ import annotations

import argparse
import csv
import random
import re
import sys
from pathlib import Path

import openpyxl

OUTPUT_COLUMNS = [
    "source_row",
    "tier",
    "family",
    "entity",
    "has_footnote",
    "is_rare",
    "icdo3_topography",
    "icdo3_morphology",
    "icdo3_morphology_note",
]

# Header text in the source sheet -> our short key. Only these columns are read.
SOURCE_COLUMNS = {
    "R=rare": "rare",
    "Tier": "tier",
    "Tumour": "label",
    "ICD-O-3 Topography code": "topography",
    "ICD-O-3 Morphology code": "morphology",
}

TOPOGRAPHY_CODE = re.compile(r"\bC\d{2}")
MORPHOLOGY_CODE = re.compile(r"\b\d{4}\b")

# Notes found in morphology cells -> short category. Compared lower case,
# without spaces at the ends or a final full stop.
MORPHOLOGY_NOTES = {
    "malignancy without icd-o morphology code": "no_icdo_code",
    "new morphology. icd-o code not available": "new_morphology",
    # Row 872 (blastic plasmacytoid dendritic cell neoplasm): a WHO 2008 entity,
    # newer than ICD-O-3 first edition, like the "new morphology" rows.
    "icd-o code not available": "new_morphology",
}
OTHER_NOTE = "other_note"


def read_rows(path: str | Path) -> list[dict]:
    """Read the sheet and return one dict per non-blank row below the header.

    Each dict has the keys of SOURCE_COLUMNS plus ``row`` (the Excel row number).
    """
    ws = openpyxl.load_workbook(path, read_only=True, data_only=True).active
    columns: dict[int, str] | None = None
    rows = []
    for row_number, values in enumerate(ws.iter_rows(values_only=True), start=1):
        if columns is None:
            headers = [str(v).strip() if v is not None else "" for v in values]
            if "Tumour" in headers:
                columns = {i: SOURCE_COLUMNS[h] for i, h in enumerate(headers) if h in SOURCE_COLUMNS}
            continue
        record = {key: values[i] if i < len(values) else None for i, key in columns.items()}
        if all(_is_blank(v) for v in record.values()):
            continue
        record["row"] = row_number
        rows.append(record)
    if columns is None:
        raise ValueError(f"No header row with 'Tumour' found in {path}")
    return rows


def _is_blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def clean_label(value: object) -> str:
    """Strip spaces and a trailing footnote marker; collapse inner spaces.

    >>> clean_label("   Soft tissue sarcoma of heart * ")
    'Soft tissue sarcoma of heart'
    """
    if _is_blank(value):
        return ""
    text = re.sub(r"\s+", " ", str(value)).strip()
    return re.sub(r"\s*\*$", "", text)


def has_footnote(value: object) -> bool:
    """True if the label ends with a footnote marker "*".

    >>> has_footnote("Soft tissue sarcoma of heart * ")
    True
    """
    return not _is_blank(value) and str(value).rstrip().endswith("*")


def morphology_note(value: object) -> str:
    """Return a short category for a morphology cell that holds a note.

    Returns "" when the cell is blank or holds codes. A note we do not know
    yet becomes OTHER_NOTE, so it is easy to find and review.

    >>> morphology_note("malignancy without ICD-O morphology code")
    'no_icdo_code'
    >>> morphology_note("8070")
    ''
    """
    if _is_blank(value) or MORPHOLOGY_CODE.search(str(value)):
        return ""
    key = re.sub(r"\s+", " ", str(value)).strip().rstrip(".").lower()
    return MORPHOLOGY_NOTES.get(key, OTHER_NOTE)


def clean_codes(value: object, pattern: re.Pattern = MORPHOLOGY_CODE) -> str:
    """Tidy a code list: ", " between items, no spaces inside ranges.

    The text is otherwise kept as written (e.g. site prefixes like "C18, C19: ...").
    A cell with no code at all (a free-text note) becomes "".

    >>> clean_codes("8000- 8001, 8003,8004")
    '8000-8001, 8003, 8004'
    >>> clean_codes(8070)
    '8070'
    """
    if _is_blank(value):
        return ""
    text = str(value)
    if not pattern.search(text):
        return ""
    text = re.sub(r"\s*-\s*", "-", text)
    text = re.sub(r"\s*,\s*", ", ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" ,")


def classify_row(row: dict) -> tuple[int, bool] | None:
    """Return (tier, marked_rare) or None if the row is not an entity.

    A row with no tier but an UPPER CASE label is taken as tier 1 (this
    happens once in the source: "EPITHELIAL TUMOUR OF LUNG"). The caller
    reports these so they can be checked by hand.
    """
    label = clean_label(row.get("label"))
    if not label:
        return None
    tier = row.get("tier")
    marked_rare = str(row.get("rare") or "").strip().upper() == "R"
    if tier in (1, 2, 3):
        return int(tier), marked_rare
    if _is_blank(tier) and label.isupper():
        return 1, marked_rare
    return None


def build_records(rows: list[dict]) -> tuple[list[dict], list[tuple[int, str]], list[tuple[int, str]]]:
    """Turn source rows into output records.

    Returns (records, skipped, notes). ``skipped`` and ``notes`` are lists of
    (excel_row, reason) to show to the reviewer.
    """
    records, skipped, notes = [], [], []
    family = ""
    tier2_rare = False
    for row in rows:
        kind = classify_row(row)
        if kind is None:
            skipped.append((row["row"], "no tier or no label (footnote?)"))
            continue
        tier, marked_rare = kind
        label = clean_label(row["label"])
        if _is_blank(row.get("tier")):
            notes.append((row["row"], f"tier missing in source, taken as tier 1: {label}"))

        if tier == 1:
            family = label
            is_rare = marked_rare
        elif tier == 2:
            tier2_rare = marked_rare
            is_rare = marked_rare
        else:
            # Tier-3 rows never carry the "R" flag; they belong to the tier-2 row above.
            is_rare = tier2_rare

        morphology = clean_codes(row.get("morphology"), MORPHOLOGY_CODE)
        note = morphology_note(row.get("morphology"))
        if note == OTHER_NOTE:
            notes.append((row["row"], f"unknown morphology note, marked {OTHER_NOTE}: please review"))

        records.append(
            {
                "source_row": row["row"],
                "tier": tier,
                "family": family,
                "entity": label,
                "has_footnote": "true" if has_footnote(row["label"]) else "false",
                "is_rare": "true" if is_rare else "false",
                "icdo3_topography": clean_codes(row.get("topography"), TOPOGRAPHY_CODE),
                "icdo3_morphology": morphology,
                "icdo3_morphology_note": note,
            }
        )
    return records, skipped, notes


def write_csv(records: list[dict], path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows(records)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("xlsx", help="RARECAREnet spreadsheet")
    parser.add_argument("--out", default="data/rarecarenet/rarecarenet_list.csv")
    parser.add_argument("--sample", type=int, default=0, help="print N random rows to check by hand")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    rows = read_rows(args.xlsx)
    records, skipped, notes = build_records(rows)
    write_csv(records, args.out)

    print(f"Wrote {len(records)} rows to {args.out}")
    for tier in (1, 2, 3):
        in_tier = [r for r in records if r["tier"] == tier]
        rare = sum(r["is_rare"] == "true" for r in in_tier)
        print(f"  tier {tier}: {len(in_tier)} rows ({rare} rare)")
    for row_number, reason in skipped:
        print(f"  skipped Excel row {row_number}: {reason}")
    for category in sorted(set(MORPHOLOGY_NOTES.values())) + [OTHER_NOTE]:
        count = sum(r["icdo3_morphology_note"] == category for r in records)
        print(f"  icdo3_morphology_note={category}: {count} rows")
    print(f"  has_footnote=true: {sum(r['has_footnote'] == 'true' for r in records)} rows")
    for row_number, reason in notes:
        print(f"  note Excel row {row_number}: {reason}")

    if args.sample:
        print(f"\nRandom sample (seed {args.seed}):")
        rng = random.Random(args.seed)
        for r in rng.sample(records, min(args.sample, len(records))):
            print("  " + " | ".join(str(r[c]) for c in OUTPUT_COLUMNS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
