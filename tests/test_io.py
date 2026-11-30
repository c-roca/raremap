from raremap.io import flatten_cell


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
