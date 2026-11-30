"""Command-line interface: ``raremap annotate`` and ``raremap validate``."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from .annotate import annotate_table
from .io import read_table, write_annotated_table, write_change_log, write_yaml

SCHEMA = Path(__file__).resolve().parents[2] / "schema" / "raremap.yaml"


def cmd_annotate(args: argparse.Namespace) -> int:
    df = read_table(args.input, sheet=args.sheet)
    changes: list = []
    result = annotate_table(
        df,
        label_column=args.column,
        source_file=Path(args.input).name,
        topography_column=args.topography_column,
        tier_column=args.tier_column,
        family_column=args.family_column,
        morphology_column=args.morphology_column,
        note_column=args.note_column,
        id_column=args.id_column,
        change_log=changes,
    )
    out = Path(args.out)
    write_yaml(result, out / "annotations.yaml")
    write_annotated_table(df, result["annotations"], out / "annotated.tsv")
    write_change_log(changes, out / "changes.tsv")
    n = len(result["annotations"])
    flagged = sum(a["needs_review"] for a in result["annotations"])
    print(f"Annotated {n} rows; {flagged} flagged for review; "
          f"{len(changes)} content changes logged. Output in {out}/")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    """Validate an annotations.yaml file against the LinkML schema."""
    return subprocess.call(
        ["linkml-validate", "-s", str(args.schema), "-C", "AnnotationSet", str(args.file)]
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="raremap", description="Annotate disease tables with ontology codes.")
    sub = parser.add_subparsers(dest="command", required=True)

    a = sub.add_parser("annotate", help="Annotate a CSV/TSV/Excel table.")
    a.add_argument("input", help="Input table (.csv, .tsv, .xlsx)")
    a.add_argument("--column", required=True, help="Column with the disease label")
    a.add_argument("--out", default="results", help="Output folder (default: results)")
    a.add_argument("--sheet", default=0, help="Excel sheet name or index")
    a.add_argument("--topography-column", help="Column with ICD-O-3 topography codes")
    a.add_argument("--morphology-column", help="Column with ICD-O-3 morphology codes")
    a.add_argument("--note-column",
                   help="Column with a morphology note (e.g. no_icdo_code); such rows get no criterion")
    a.add_argument("--id-column", help="Column that identifies source rows in the change log (e.g. source_row)")
    a.add_argument("--tier-column", help="Column with the RARECAREnet tier")
    a.add_argument("--family-column", help="Column with the RARECAREnet family")
    a.set_defaults(func=cmd_annotate)

    v = sub.add_parser("validate", help="Validate an annotations.yaml file.")
    v.add_argument("file")
    v.add_argument("--schema", default=SCHEMA)
    v.set_defaults(func=cmd_validate)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
