import pytest


from genstress.composition.contract import (
    CompositionContractError,
    ScenarioVector,
    neutral_scenario,
    parse_scenario_id,
)


# =========================================================
# NEUTRAL VECTOR
# =========================================================

def test_neutral_scenario():

    scenario = neutral_scenario()

    assert (
        scenario.scenario_id
        ==
        "D0_A0_T0_C0_P0"
    )

    assert scenario.is_neutral

    assert (
        scenario.active_dimensions
        == ()
    )

    assert (
        scenario.stress_dimension_count
        == 0
    )


# =========================================================
# CANONICAL ID
# =========================================================

def test_canonical_scenario_id():

    scenario = ScenarioVector(
        D="D2",
        A="AE1",
        T="TR1",
        C="C2",
        P="P3",
    )

    assert (
        scenario.scenario_id
        ==
        "D2_AE1_TR1_C2_P3"
    )


# =========================================================
# NORMALIZED VECTOR
# =========================================================

def test_normalized_vector():

    scenario = ScenarioVector(
        D="D2",
        A="AE1",
        T="TR1",
        C="C2",
        P="P3",
    )

    assert (
        scenario.normalized()
        ==
        {
            "z_D": 0.50,
            "z_A": 0.50,
            "z_T": 0.50,
            "z_C": 0.50,
            "z_P": 0.75,
        }
    )


# =========================================================
# ACTIVE DIMENSIONS
# =========================================================

def test_active_dimensions():

    scenario = ScenarioVector(
        D="D4",
        A="A0",
        T="TR2",
        C="C0",
        P="P4",
    )

    assert (
        scenario.active_dimensions
        ==
        (
            "D",
            "T",
            "P",
        )
    )

    assert (
        scenario.stress_dimension_count
        == 3
    )


# =========================================================
# PARSER
# =========================================================

def test_parse_scenario_id():

    scenario = (
        parse_scenario_id(
            "D3_AW1_TL2_C4_P1"
        )
    )

    assert scenario.D == "D3"
    assert scenario.A == "AW1"
    assert scenario.T == "TL2"
    assert scenario.C == "C4"
    assert scenario.P == "P1"


# =========================================================
# ROUND TRIP
# =========================================================

def test_scenario_id_round_trip():

    original = ScenarioVector(
        D="D4",
        A="AE2",
        T="TL2",
        C="C4",
        P="P4",
    )

    restored = (
        parse_scenario_id(
            original.scenario_id
        )
    )

    assert restored == original


# =========================================================
# INVALID LEVEL
# =========================================================

def test_invalid_level_rejected():

    with pytest.raises(
        CompositionContractError
    ):

        ScenarioVector(
            D="D9",
            A="A0",
            T="T0",
            C="C0",
            P="P0",
        )


# =========================================================
# INVALID ID
# =========================================================

def test_invalid_scenario_id_rejected():

    with pytest.raises(
        CompositionContractError
    ):

        parse_scenario_id(
            "D0_A0_T0"
        )