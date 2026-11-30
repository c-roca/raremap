import subprocess
from pathlib import Path

import yaml

from raremap.cli import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "data" / "examples" / "example_input.csv"
SCHEMA = ROOT / "schema" / "raremap.yaml"


def test_annotate_writes_valid_output(tmp_path):
    code = main([
        "annotate", str(EXAMPLE), "--column", "entity", "--out", str(tmp_path),
        "--topography-column", "icdo3_topography", "--tier-column", "tier", "--family-column", "family",
    ])
    assert code == 0
    yaml_out = tmp_path / "annotations.yaml"
    assert yaml_out.exists() and (tmp_path / "annotated.tsv").exists()
    assert (tmp_path / "changes.tsv").read_text().startswith("source_row\tfield\toriginal\tfixed\trule")
    result = subprocess.run(
        ["linkml-validate", "-s", str(SCHEMA), "-C", "AnnotationSet", str(yaml_out)],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    first = yaml.safe_load(yaml_out.read_text())["annotations"][0]
    assert first["icdo3_topography_text"] == "C30.0, C31"
    assert first["icdo3_criteria"] == [{"topography": ["C30.0", "C31"]}]
    assert "icdo3_topography" not in first


def test_example_output_is_valid():
    result = subprocess.run(
        ["linkml-validate", "-s", str(SCHEMA), "-C", "AnnotationSet",
         str(ROOT / "data" / "examples" / "example_output.yaml")],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
