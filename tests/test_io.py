from raremap.icdo3 import Change
from raremap.io import flatten_cell, write_change_log


def test_flatten_cell_joins_code_lists():
    assert flatten_cell(["C30.0", "C31"]) == "C30.0;C31"


def test_flatten_cell_writes_criteria_as_json():
    criteria = [{"topography": ["C18", "C19"], "morphology": ["8020/3"]}, {"topography": ["C20"]}]
    assert flatten_cell(criteria) == (
        '[{"topography":["C18","C19"],"morphology":["8020/3"]},{"topography":["C20"]}]'
    )


def test_flatten_cell_keeps_scalars():
    assert flatten_cell("high") == "high"
    assert flatten_cell(3) == 3


def test_write_change_log(tmp_path):
    path = tmp_path / "changes.tsv"
    write_change_log([Change("280", "icdo3_morphology", "8071-72", "8071-8072", "short_range")], path)
    assert path.read_text().splitlines() == [
        "source_row\tfield\toriginal\tfixed\trule",
        "280\ticdo3_morphology\t8071-72\t8071-8072\tshort_range",
    ]
