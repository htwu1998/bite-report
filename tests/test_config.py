import pytest
import yaml

from bite_report import config


def test_the_config_we_ship_is_valid():
    config.load()


@pytest.mark.parametrize(
    "change,problem",
    [
        (lambda c: c["weights"].update(wind=50), "add up to"),
        (lambda c: c["curves"].update(tide=[[5, 100], [1, 20]]), "rising order"),
        (lambda c: c["curves"].update(moon=[[0, 140], [7, 0]]), "outside 0 to 100"),
        (lambda c: c["weights"].pop("moon"), "exactly"),
    ],
)
def test_mistakes_are_caught(tmp_path, change, problem):
    c = config.load()
    change(c)
    p = tmp_path / "scoring.yml"
    p.write_text(yaml.safe_dump(c))
    with pytest.raises(ValueError, match=problem):
        config.load(p)
