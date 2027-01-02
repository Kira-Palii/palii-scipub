from pathlib import Path

from scipub.services.pipeline import Pipeline, PipelineStats
from scipub.sources.json_array import JsonSource

DATA = Path(__file__).parents[1] / "data" / "publications.json"


def test_output_is_stable() -> None:
    rows = list(Pipeline([JsonSource(DATA)]).stream(PipelineStats()))
    assert len(rows) == 9
    assert rows[0].title == "deep learning in science"
    assert rows[0].year == 2024
    assert rows[1].year is None  # було 0
