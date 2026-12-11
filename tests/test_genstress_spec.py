from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


SPEC_FILE = (
    ROOT
    / "configs"
    / "genstress"
    / "genstress_v1.yaml"
)


def load_spec():

    with SPEC_FILE.open(
        encoding="utf-8"
    ) as file:

        return yaml.safe_load(file)


def test_genstress_spec_exists():

    assert SPEC_FILE.exists()


def test_genstress_has_five_dimensions():

    spec = load_spec()

    dimensions = (
        spec[
            "genstress"
        ][
            "stress_dimensions"
        ]
    )

    assert set(
        dimensions
    ) == {
        "demand",
        "asymmetry",
        "turning",
        "capacity",
        "pulse",
    }


def test_baseline_is_od0():

    spec = load_spec()

    baseline = (
        spec[
            "genstress"
        ][
            "baseline"
        ]
    )

    assert (
        baseline["network"]
        == "N1_corridor6"
    )

    assert (
        baseline["demand"]
        == "OD0_v1"
    )


def test_demand_stress_baseline_is_zero():

    spec = load_spec()

    demand = (
        spec[
            "genstress"
        ][
            "stress_dimensions"
        ][
            "demand"
        ]
    )

    assert (
        demand[
            "levels"
        ][
            "D0"
        ]
        == 0.0
    )


def test_controllers_are_frozen():

    spec = load_spec()

    controllers = (
        spec[
            "genstress"
        ][
            "experimental_policy"
        ][
            "controllers_frozen"
        ]
    )

    assert controllers == [
        "C1_FIXEDTIME_v1",
        "C2_MAXPRESSURE_v1",
        "C3_COORD_MAXPRESSURE_v1.0",
    ]