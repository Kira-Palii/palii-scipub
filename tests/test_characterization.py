from pathlib import Path

from scipub.services.pipeline import Pipeline, PipelineStats
from scipub.sources.json_array import JsonSource


def test_output_is_stable() -> None:
    source = JsonSource(Path("data/publications.json"))
    rows = list(Pipeline([source]).stream(PipelineStats()))
    assert len(rows) == 9
    assert rows[0].title == "deep learning in science"
    assert rows[0].year == 2024
    assert rows[1].year is None  # було 0
