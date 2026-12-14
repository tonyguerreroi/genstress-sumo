from pathlib import Path

import pytest


from genstress.composition.contract import (
    T_LEVELS,
)

from genstress.composition.operators.asymmetry import (
    apply_asymmetry_stage,
    describe_asymmetry,
)

from genstress.composition.operators.demand import (
    apply_demand_stage,
)

from genstress.composition.operators.turning import (
    TARGET_MOVEMENT,
    TRANSFER_FRACTION,
    TurningStageError,
    apply_turning_stage,
    describe_turning,
    round_half_up,
)

from genstress.composition.state import (
    CompositionState,
    DemandSnapshot,
    sha256_file,
)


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


def apply_d_a(
    *,
    state,
    d_level,
    a_level,
    tmp_path,
):

    d_file = (
        tmp_path
        / "stage_D.xml"
    )

    a_file = (
        tmp_path
        / "stage_A.xml"
    )

    apply_demand_stage(
        state=
            state,

        level=
            d_level,

        output_file=
            d_file,

        genstress_root=
            GENSTRESS_ROOT,
    )

    apply_asymmetry_stage(
        state=
            state,

        level=
            a_level,

        output_file=
            a_file,

        genstress_root=
            GENSTRESS_ROOT,
    )

    return a_file


# =========================================================
# BACKWARD EQUIVALENCE
# =========================================================

@pytest.mark.parametrize(
    "level",
    T_LEVELS,
)
def test_t_stage_matches_phase7b_after_d0_a0(
    tmp_path,
    level,
):

    state = make_state()

    apply_d_a(
        state=
            state,

        d_level=
            "D0",

        a_level=
            "A0",

        tmp_path=
            tmp_path,
    )

    output = (
        tmp_path
        / (
            f"T_{level}.xml"
        )
    )

    result = apply_turning_stage(
        state=
            state,

        level=
            level,

        output_file=
            output,

        genstress_root=
            GENSTRESS_ROOT,
    )

    canonical = (
        GENSTRESS_ROOT
        / "turning"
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
# STATEFUL D4 -> AE2 -> TR2
# =========================================================

def test_d4_ae2_tr2_stateful(
    tmp_path,
):

    state = make_state()

    input_file = apply_d_a(
        state=
            state,

        d_level=
            "D4",

        a_level=
            "AE2",

        tmp_path=
            tmp_path,
    )

    before_snapshot = (
        DemandSnapshot.from_file(
            input_file
        )
    )

    before_turning = (
        describe_turning(
            input_file
        )
    )

    before_asymmetry = (
        describe_asymmetry(
            input_file
        )
    )

    output = (
        tmp_path
        / "D4_AE2_TR2.xml"
    )

    result = apply_turning_stage(
        state=
            state,

        level=
            "TR2",

        output_file=
            output,

        genstress_root=
            GENSTRESS_ROOT,
    )

    after_snapshot = (
        DemandSnapshot.from_file(
            output
        )
    )

    after_turning = (
        describe_turning(
            output
        )
    )

    after_asymmetry = (
        describe_asymmetry(
            output
        )
    )

    # ---------------------------------------------
    # Core invariants
    # ---------------------------------------------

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
        after_turning[
            "approach_totals"
        ]
        ==
        before_turning[
            "approach_totals"
        ]
    )

    assert (
        after_asymmetry[
            "eastbound"
        ]
        ==
        before_asymmetry[
            "eastbound"
        ]
    )

    assert (
        after_asymmetry[
            "westbound"
        ]
        ==
        before_asymmetry[
            "westbound"
        ]
    )

    assert (
        after_asymmetry[
            "other"
        ]
        ==
        before_asymmetry[
            "other"
        ]
    )

    # ---------------------------------------------
    # Verify each approach independently.
    # ---------------------------------------------

    total_expected_transfer = 0

    for approach in (
        before_turning[
            "approach_movement"
        ]
    ):

        before = (
            before_turning[
                "approach_movement"
            ][
                approach
            ]
        )

        after = (
            after_turning[
                "approach_movement"
            ][
                approach
            ]
        )

        transfer = (
            round_half_up(
                0.30
                * before[
                    "THROUGH"
                ]
            )
        )

        total_expected_transfer += (
            transfer
        )

        assert (
            after[
                "LEFT"
            ]
            ==
            before[
                "LEFT"
            ]
        )

        assert (
            after[
                "THROUGH"
            ]
            ==
            before[
                "THROUGH"
            ]
            -
            transfer
        )

        assert (
            after[
                "RIGHT"
            ]
            ==
            before[
                "RIGHT"
            ]
            +
            transfer
        )

    assert (
        result.transferred
        ==
        total_expected_transfer
    )

    assert (
        state.current_stage
        == "T"
    )

    assert (
        len(
            state.trace
        )
        == 3
    )


# =========================================================
# T0 IS EXACT NO-OP ON STATEFUL INPUT
# =========================================================

def test_t0_is_exact_noop_after_d4_ae2(
    tmp_path,
):

    state = make_state()

    input_file = apply_d_a(
        state=
            state,

        d_level=
            "D4",

        a_level=
            "AE2",

        tmp_path=
            tmp_path,
    )

    input_hash = (
        sha256_file(
            input_file
        )
    )

    output = (
        tmp_path
        / "T0.xml"
    )

    result = apply_turning_stage(
        state=
            state,

        level=
            "T0",

        output_file=
            output,

        genstress_root=
            GENSTRESS_ROOT,
    )

    assert (
        sha256_file(
            output
        )
        ==
        input_hash
    )

    assert (
        result.transferred
        == 0
    )


# =========================================================
# DETERMINISM
# =========================================================

def test_stateful_turning_is_deterministic(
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

        apply_d_a(
            state=
                state,

            d_level=
                "D4",

            a_level=
                "AW2",

            tmp_path=
                directory,
        )

        output = (
            directory
            / "result.xml"
        )

        apply_turning_stage(
            state=
                state,

            level=
                "TL2",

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
# WRONG STAGE
# =========================================================

def test_t_stage_rejects_wrong_stage(
    tmp_path,
):

    state = make_state()

    with pytest.raises(
        TurningStageError
    ):

        apply_turning_stage(
            state=
                state,

            level=
                "TR1",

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

def test_invalid_t_level_rejected(
    tmp_path,
):

    state = make_state()

    apply_d_a(
        state=
            state,

        d_level=
            "D2",

        a_level=
            "A0",

        tmp_path=
            tmp_path,
    )

    with pytest.raises(
        TurningStageError
    ):

        apply_turning_stage(
            state=
                state,

            level=
                "T9",

            output_file=
                (
                    tmp_path
                    / "invalid.xml"
                ),

            genstress_root=
                GENSTRESS_ROOT,
        )