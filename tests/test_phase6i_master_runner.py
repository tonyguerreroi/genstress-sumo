from pathlib import Path
import json


ROOT = Path(__file__).resolve().parents[1]


CONFIG_FILE = (
    ROOT
    / "configs"
    / "experiments"
    / "phase6i_independent_validation.json"
)


EXPECTED_CONTROLLERS = {
    "C1",
    "C2",
    "C3",
}


EXPECTED_SEEDS = {
    67,
    73,
    79,
    83,
    89,
    101,
    103,
    107,
    109,
    113,
    127,
    131,
    137,
    139,
    149,
    151,
    157,
    163,
    167,
    173,
}


def load_config():

    with CONFIG_FILE.open(
        encoding="utf-8"
    ) as file:

        return json.load(file)


def test_phase6i_expected_controllers():

    config = load_config()

    assert set(
        config[
            "controllers"
        ]
    ) == EXPECTED_CONTROLLERS


def test_phase6i_expected_seeds():

    config = load_config()

    assert set(
        config[
            "seeds"
        ]
    ) == EXPECTED_SEEDS


def test_phase6i_total_runs_is_sixty():

    config = load_config()

    controllers = config[
        "controllers"
    ]

    seeds = config[
        "seeds"
    ]

    total_runs = (
        len(controllers)
        * len(seeds)
    )

    assert total_runs == 60


def test_phase6i_c1_parameters():

    config = load_config()

    c1 = config[
        "controllers"
    ][
        "C1"
    ]

    assert (
        c1[
            "ew_green_s"
        ]
        == 40
    )

    assert (
        c1[
            "ns_green_s"
        ]
        == 10
    )

    assert (
        c1[
            "cycle_s"
        ]
        == 58
    )

    assert (
        c1[
            "offsets_s"
        ]
        == [
            0,
            29,
            0,
            29,
            0,
            29,
        ]
    )


def test_phase6i_c2_parameters():

    config = load_config()

    c2 = config[
        "controllers"
    ][
        "C2"
    ]

    assert (
        c2[
            "min_green_s"
        ]
        == 10
    )

    assert (
        c2[
            "max_green_s"
        ]
        == 60
    )

    assert (
        c2[
            "decision_interval_s"
        ]
        == 5
    )

    assert (
        c2[
            "hysteresis"
        ]
        == 0
    )


def test_phase6i_c3_parameters():

    config = load_config()

    c3 = config[
        "controllers"
    ][
        "C3"
    ]

    assert (
        c3[
            "coordination_weight"
        ]
        == 4
    )

    assert (
        c3[
            "min_green_s"
        ]
        == 10
    )

    assert (
        c3[
            "max_green_s"
        ]
        == 60
    )

    assert (
        c3[
            "decision_interval_s"
        ]
        == 5
    )