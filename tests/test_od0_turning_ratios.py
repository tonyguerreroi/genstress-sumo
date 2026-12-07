from pathlib import Path
import json


ROOT = Path(__file__).resolve().parents[1]

FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "od0_turning_ratios.json"
)


def load_data():

    assert FILE.exists()

    with FILE.open(
        encoding="utf-8"
    ) as file:

        return json.load(file)


def test_turning_ratios_sum_to_one():

    data = load_data()

    for approach in (
        data["approaches"]
        .values()
    ):

        total = sum(
            approach[
                "ratios"
            ].values()
        )

        assert abs(
            total - 1.0
        ) < 1e-9


def test_all_24_approaches_present():

    data = load_data()

    assert len(
        data["approaches"]
    ) == 24


def test_cross_street_nominal_ratios():

    data = load_data()

    approaches = data[
        "approaches"
    ]

    for i in range(1, 7):

        north = approaches[
            f"N{i}_J{i}"
        ]["ratios"]

        south = approaches[
            f"S{i}_J{i}"
        ]["ratios"]

        assert sorted(
            round(x, 2)
            for x in north.values()
        ) == [
            0.15,
            0.15,
            0.70,
        ]

        assert sorted(
            round(x, 2)
            for x in south.values()
        ) == [
            0.15,
            0.15,
            0.70,
        ]