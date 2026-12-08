from pathlib import Path
import json


ROOT = Path(__file__).resolve().parents[1]


CONFIG_FILE = (
    ROOT
    / "configs"
    / "experiments"
    / "phase6i_independent_validation.json"
)


# =========================================================
# SEEDS USED BEFORE PHASE 6I
# =========================================================

PREVIOUS_SEEDS = {

    # Development / calibration
    17,
    29,
    43,
    71,
    97,

    # Previous holdout
    11,
    13,
    19,
    23,
    31,
    37,
    41,
    53,
    59,
    61,
}


def load_config():

    assert CONFIG_FILE.exists()

    with CONFIG_FILE.open(
        encoding="utf-8"
    ) as file:

        return json.load(file)


def test_phase6i_protocol_is_frozen():

    config = load_config()

    assert (
        config["status"]
        == "FROZEN_BEFORE_EXECUTION"
    )


def test_phase6i_has_twenty_seeds():

    config = load_config()

    seeds = config[
        "seeds"
    ]

    assert len(seeds) == 20


def test_phase6i_seeds_are_unique():

    config = load_config()

    seeds = config[
        "seeds"
    ]

    assert len(seeds) == len(
        set(seeds)
    )


def test_phase6i_seeds_are_unseen():

    config = load_config()

    phase6i_seeds = set(
        config[
            "seeds"
        ]
    )

    assert phase6i_seeds.isdisjoint(
        PREVIOUS_SEEDS
    )


def test_phase6i_has_three_controllers():

    config = load_config()

    controllers = config[
        "controllers"
    ]

    assert set(
        controllers
    ) == {
        "C1",
        "C2",
        "C3",
    }


def test_phase6i_c3_is_lambda4():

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


def test_phase6i_retuning_is_disabled():

    config = load_config()

    assert (
        config[
            "retuning_after_execution"
        ]
        is False
    )