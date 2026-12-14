from pathlib import Path

import pytest


from genstress.composition.contract import (
    C_LEVELS,
)

from genstress.composition.operators.asymmetry import (
    apply_asymmetry_stage,
    describe_asymmetry,
)

from genstress.composition.operators.capacity import (
    CapacityStageError,
    apply_capacity_stage,
)

from genstress.composition.operators.demand import (
    apply_demand_stage,
)

from genstress.composition.operators.pulse import (
    apply_pulse_stage,
    describe_pulse,
)

from genstress.composition.operators.turning import (
    apply_turning_stage,
    describe_turning,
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


# =========================================================
# FULL DEMAND CHAIN
# =========================================================

def apply_full_demand_chain(
    *,
    state,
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

    t_file = (
        tmp_path
        / "stage_T.xml"
    )

    p_file = (
        tmp_path
        / "stage_P.xml"
    )

    apply_demand_stage(
        state=
            state,

        level="D4",

        output_file=
            d_file,

        genstress_root=
            GENSTRESS_ROOT,
    )

    apply_asymmetry_stage(
        state=
            state,

        level="AE2",

        output_file=
            a_file,

        genstress_root=
            GENSTRESS_ROOT,
    )

    apply_turning_stage(
        state=
            state,

        level="TR2",

        output_file=
            t_file,

        genstress_root=
            GENSTRESS_ROOT,
    )

    apply_pulse_stage(
        state=
            state,

        level="P4",

        output_file=
            p_file,

        genstress_root=
            GENSTRESS_ROOT,
    )

    return p_file


# =========================================================
# C0-C4 MUST BE EXACT 7B ARTIFACTS
# =========================================================

@pytest.mark.parametrize(
    "level",
    C_LEVELS,
)
def test_capacity_stage_matches_phase7b(
    tmp_path,
    level,
):

    state = make_state()

    output = (
        tmp_path
        / level
        / "capacity.add.xml"
    )

    result = apply_capacity_stage(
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
        / "capacity"
        / level
        / (
            f"capacity_"
            f"{level.lower()}"
            f".add.xml"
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
        result.canonical_equivalent
        is True
    )

    assert (
        state.capacity_file
        ==
        str(
            output
        )
    )

    # C is orthogonal: it does not move the demand stage.

    assert (
        state.current_stage
        == "BASELINE"
    )

    assert (
        len(
            state.trace
        )
        == 0
    )


# =========================================================
# FULL VECTOR ORTHOGONALITY
# =========================================================

def test_c4_preserves_full_composed_demand(
    tmp_path,
):

    state = make_state()

    demand_file = (
        apply_full_demand_chain(
            state=
                state,

            tmp_path=
                tmp_path,
        )
    )

    before_snapshot = (
        DemandSnapshot.from_file(
            demand_file
        )
    )

    before_a = (
        describe_asymmetry(
            demand_file
        )
    )

    before_t = (
        describe_turning(
            demand_file
        )
    )

    before_p = (
        describe_pulse(
            demand_file
        )
    )

    network_hash_before = (
        sha256_file(
            NET_FILE
        )
    )

    trace_before = list(
        state.trace
    )

    assert (
        state.current_stage
        == "P"
    )

    assert (
        len(
            state.trace
        )
        == 4
    )

    output = (
        tmp_path
        / "capacity_C4.add.xml"
    )

    result = apply_capacity_stage(
        state=
            state,

        level=
            "C4",

        output_file=
            output,

        genstress_root=
            GENSTRESS_ROOT,
    )

    after_snapshot = (
        DemandSnapshot.from_file(
            demand_file
        )
    )

    after_a = (
        describe_asymmetry(
            demand_file
        )
    )

    after_t = (
        describe_turning(
            demand_file
        )
    )

    after_p = (
        describe_pulse(
            demand_file
        )
    )

    # ---------------------------------------------
    # Demand artifact unchanged
    # ---------------------------------------------

    assert (
        after_snapshot.sha256
        ==
        before_snapshot.sha256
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
        after_snapshot.route_counts
        ==
        before_snapshot.route_counts
    )

    assert (
        after_snapshot.departures_by_id
        ==
        before_snapshot.departures_by_id
    )

    # ---------------------------------------------
    # A / T / P semantics survive exactly
    # ---------------------------------------------

    assert (
        after_a
        ==
        before_a
    )

    assert (
        after_t
        ==
        before_t
    )

    assert (
        after_p
        ==
        before_p
    )

    # ---------------------------------------------
    # Network remains immutable
    # ---------------------------------------------

    assert (
        sha256_file(
            NET_FILE
        )
        ==
        network_hash_before
    )

    # ---------------------------------------------
    # Demand trace remains unchanged
    # ---------------------------------------------

    assert (
        state.current_stage
        == "P"
    )

    assert (
        state.trace
        ==
        trace_before
    )

    assert (
        len(
            state.trace
        )
        == 4
    )

    # ---------------------------------------------
    # Capacity metadata
    # ---------------------------------------------

    assert (
        state.capacity_file
        ==
        str(
            output
        )
    )

    assert (
        result.stress_value
        == 1.0
    )

    assert (
        result.speed_factor
        == 0.40
    )

    assert (
        result.target_lane_count
        == 4
    )

    assert (
        result.directionally_symmetric
        is True
    )


# =========================================================
# CAPACITY CAN ONLY BE ATTACHED ONCE
# =========================================================

def test_capacity_cannot_be_attached_twice(
    tmp_path,
):

    state = make_state()

    apply_capacity_stage(
        state=
            state,

        level=
            "C2",

        output_file=
            (
                tmp_path
                / "first.add.xml"
            ),

        genstress_root=
            GENSTRESS_ROOT,
    )

    with pytest.raises(
        CapacityStageError
    ):

        apply_capacity_stage(
            state=
                state,

            level=
                "C3",

            output_file=
                (
                    tmp_path
                    / "second.add.xml"
                ),

            genstress_root=
                GENSTRESS_ROOT,
        )


# =========================================================
# INVALID LEVEL
# =========================================================

def test_invalid_capacity_level_rejected(
    tmp_path,
):

    state = make_state()

    with pytest.raises(
        CapacityStageError
    ):

        apply_capacity_stage(
            state=
                state,

            level=
                "C9",

            output_file=
                (
                    tmp_path
                    / "invalid.add.xml"
                ),

            genstress_root=
                GENSTRESS_ROOT,
        )


# =========================================================
# DETERMINISM
# =========================================================

def test_capacity_integration_is_deterministic(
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

        output = (
            directory
            / "capacity.add.xml"
        )

        apply_capacity_stage(
            state=
                state,

            level=
                "C3",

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