from pathlib import Path

import pytest


from genstress.composition.contract import (
    A_LEVELS,
)

from genstress.composition.operators.asymmetry import (
    AsymmetryStageError,
    TARGET_INDEX,
    apply_asymmetry_stage,
    describe_asymmetry,
    target_direction_counts,
)

from genstress.composition.operators.demand import (
    apply_demand_stage,
)

from genstress.composition.state import (
    CompositionState,
    DemandSnapshot,
    sha256_file,
)


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]


NETWORK_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
)


BASELINE_FILE = (
    NETWORK_DIR
    / "demand_od0.rou.xml"
)


NET_FILE = (
    NETWORK_DIR
    / "N1.net.xml"
)


GENSTRESS_ROOT = (
    NETWORK_DIR
    / "genstress_v1"
)


# =========================================================
# STATE FACTORY
# =========================================================

def make_state():

    return CompositionState(
        scenario_id="TEST",

        baseline_demand_file=
            str(
                BASELINE_FILE
            ),

        network_file=
            str(
                NET_FILE
            ),

        current_demand_file=
            str(
                BASELINE_FILE
            ),
    )


# =========================================================
# APPLY D HELPER
# =========================================================

def apply_d(
    *,
    state,
    level,
    tmp_path,
):

    output = (
        tmp_path
        / (
            f"{level}_stage.xml"
        )
    )

    apply_demand_stage(
        state=
            state,

        level=
            level,

        output_file=
            output,

        genstress_root=
            GENSTRESS_ROOT,
    )

    return output


# =========================================================
# 7B BACKWARD EQUIVALENCE
# =========================================================

@pytest.mark.parametrize(
    "level",
    A_LEVELS,
)
def test_a_stage_matches_phase7b_after_d0(
    tmp_path,
    level,
):

    state = make_state()

    apply_d(
        state=
            state,

        level=
            "D0",

        tmp_path=
            tmp_path,
    )

    output = (
        tmp_path
        / (
            f"A_{level}.xml"
        )
    )

    result = (
        apply_asymmetry_stage(
            state=
                state,

            level=
                level,

            output_file=
                output,

            genstress_root=
                GENSTRESS_ROOT,
        )
    )

    canonical = (
        GENSTRESS_ROOT
        / "asymmetry"
        / level
        / (
            f"demand_"
            f"{level.lower()}"
            f".rou.xml"
        )
    )

    assert (
        sha256_file(
            output
        )
        ==
        sha256_file(
            canonical
        )
    )

    assert (
        result.backward_equivalent
        is True
    )


# =========================================================
# STATEFUL D4 -> AE2
# =========================================================

def test_d4_ae2_stateful_target(
    tmp_path,
):

    state = make_state()

    d_file = apply_d(
        state=
            state,

        level=
            "D4",

        tmp_path=
            tmp_path,
    )

    before_snapshot = (
        DemandSnapshot.from_file(
            d_file
        )
    )

    before = (
        describe_asymmetry(
            d_file
        )
    )

    output = (
        tmp_path
        / "D4_AE2.xml"
    )

    result = (
        apply_asymmetry_stage(
            state=
                state,

            level=
                "AE2",

            output_file=
                output,

            genstress_root=
                GENSTRESS_ROOT,
        )
    )

    after_snapshot = (
        DemandSnapshot.from_file(
            output
        )
    )

    after = (
        describe_asymmetry(
            output
        )
    )

    expected_e, expected_w = (
        target_direction_counts(
            arterial_count=
                before[
                    "arterial"
                ],

            target_index=
                TARGET_INDEX[
                    "AE2"
                ],
        )
    )

    assert (
        after[
            "eastbound"
        ]
        == expected_e
    )

    assert (
        after[
            "westbound"
        ]
        == expected_w
    )

    assert (
        after[
            "other"
        ]
        ==
        before[
            "other"
        ]
    )

    assert (
        after_snapshot.vehicle_count
        ==
        before_snapshot.vehicle_count
    )

    assert (
        after_snapshot.vehicle_ids
        ==
        before_snapshot.vehicle_ids
    )

    assert (
        after_snapshot.departures_by_id
        ==
        before_snapshot.departures_by_id
    )

    assert (
        after_snapshot.active_routes
        ==
        before_snapshot.active_routes
    )

    assert (
        result.backward_equivalent
        is False
    )

    assert (
        state.current_stage
        == "A"
    )

    assert (
        len(
            state.trace
        )
        == 2
    )


# =========================================================
# NEUTRAL A0 AFTER D4
# =========================================================

def test_a0_is_neutral_after_balanced_d4(
    tmp_path,
):

    state = make_state()

    d_file = apply_d(
        state=
            state,

        level=
            "D4",

        tmp_path=
            tmp_path,
    )

    before = (
        describe_asymmetry(
            d_file
        )
    )

    assert (
        before[
            "eastbound"
        ]
        ==
        before[
            "westbound"
        ]
    )

    input_hash = (
        sha256_file(
            d_file
        )
    )

    output = (
        tmp_path
        / "D4_A0.xml"
    )

    result = (
        apply_asymmetry_stage(
            state=
                state,

            level=
                "A0",

            output_file=
                output,

            genstress_root=
                GENSTRESS_ROOT,
        )
    )

    assert (
        result.transferred
        == 0
    )

    assert (
        sha256_file(
            output
        )
        ==
        input_hash
    )


# =========================================================
# DETERMINISM
# =========================================================

def test_stateful_asymmetry_is_deterministic(
    tmp_path,
):

    hashes = []

    for run in (
        "run1",
        "run2",
    ):

        directory = (
            tmp_path
            / run
        )

        directory.mkdir()

        state = make_state()

        apply_d(
            state=
                state,

            level=
                "D4",

            tmp_path=
                directory,
        )

        output = (
            directory
            / "result.xml"
        )

        apply_asymmetry_stage(
            state=
                state,

            level=
                "AW2",

            output_file=
                output,

            genstress_root=
                GENSTRESS_ROOT,
        )

        hashes.append(
            sha256_file(
                output
            )
        )

    assert (
        hashes[0]
        ==
        hashes[1]
    )


# =========================================================
# A MUST FOLLOW D
# =========================================================

def test_a_stage_rejects_wrong_stage(
    tmp_path,
):

    state = make_state()

    with pytest.raises(
        AsymmetryStageError
    ):

        apply_asymmetry_stage(
            state=
                state,

            level=
                "AE1",

            output_file=
                (
                    tmp_path
                    / "invalid.xml"
                ),

            genstress_root=
                GENSTRESS_ROOT,
        )


# =========================================================
# INVALID LEVEL
# =========================================================

def test_invalid_a_level_rejected(
    tmp_path,
):

    state = make_state()

    apply_d(
        state=
            state,

        level=
            "D2",

        tmp_path=
            tmp_path,
    )

    with pytest.raises(
        AsymmetryStageError
    ):

        apply_asymmetry_stage(
            state=
                state,

            level=
                "A9",

            output_file=
                (
                    tmp_path
                    / "invalid.xml"
                ),

            genstress_root=
                GENSTRESS_ROOT,
        )