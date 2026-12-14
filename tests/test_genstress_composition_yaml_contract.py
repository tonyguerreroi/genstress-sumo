from pathlib import Path

import yaml


from genstress.composition.contract import (
    A_LEVELS,
    C_LEVELS,
    D_LEVELS,
    DEMAND_OPERATOR_ORDER,
    INFRASTRUCTURE_OPERATORS,
    NEUTRAL_LEVELS,
    NORMALIZED_COORDINATES,
    P_LEVELS,
    STRESS_VECTOR_ORDER,
    T_LEVELS,
)


ROOT = Path(__file__).resolve().parents[1]


SPEC_FILE = (
    ROOT
    / "configs"
    / "genstress"
    / "genstress_v1.yaml"
)


def load_composition():

    with SPEC_FILE.open(
        encoding="utf-8"
    ) as file:

        spec = yaml.safe_load(
            file
        )

    return (
        spec[
            "genstress"
        ][
            "composition"
        ]
    )


def test_yaml_stress_vector_order():

    composition = load_composition()

    assert tuple(
        composition[
            "model"
        ][
            "stress_vector"
        ]
    ) == STRESS_VECTOR_ORDER


def test_yaml_demand_operator_order():

    composition = load_composition()

    assert tuple(
        composition[
            "demand_operator_order"
        ]
    ) == DEMAND_OPERATOR_ORDER


def test_yaml_infrastructure_operator():

    composition = load_composition()

    assert tuple(
        composition[
            "infrastructure_operator"
        ]
    ) == INFRASTRUCTURE_OPERATORS


def test_yaml_canonical_id_order():

    composition = load_composition()

    assert tuple(
        composition[
            "canonical_id_order"
        ]
    ) == STRESS_VECTOR_ORDER


def test_yaml_neutral_vector():

    composition = load_composition()

    assert (
        composition[
            "neutral_vector"
        ]
        ==
        NEUTRAL_LEVELS
    )


def test_yaml_level_sets_match_contract():

    composition = load_composition()

    coordinates = (
        composition[
            "normalized_coordinates"
        ]
    )

    assert tuple(
        coordinates["D"]
    ) == D_LEVELS

    assert tuple(
        coordinates["A"]
    ) == A_LEVELS

    assert tuple(
        coordinates["T"]
    ) == T_LEVELS

    assert tuple(
        coordinates["C"]
    ) == C_LEVELS

    assert tuple(
        coordinates["P"]
    ) == P_LEVELS


def test_yaml_normalized_coordinates_match_contract():

    composition = load_composition()

    yaml_coordinates = (
        composition[
            "normalized_coordinates"
        ]
    )

    for dimension in (
        STRESS_VECTOR_ORDER
    ):

        assert set(
            yaml_coordinates[
                dimension
            ]
        ) == set(
            NORMALIZED_COORDINATES[
                dimension
            ]
        )

        for (
            level,
            expected_value,
        ) in NORMALIZED_COORDINATES[
            dimension
        ].items():

            observed = float(
                yaml_coordinates[
                    dimension
                ][
                    level
                ]
            )

            assert (
                observed
                ==
                expected_value
            )


def test_yaml_reference_tag():

    composition = load_composition()

    assert (
        composition[
            "reproducibility"
        ][
            "reference_tag"
        ]
        ==
        "genstress-v1-phase7b"
    )