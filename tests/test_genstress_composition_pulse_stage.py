from pathlib import Path

import pytest


from genstress.composition.contract import (
    P_LEVELS,
)

from genstress.composition.operators.asymmetry import (
    apply_asymmetry_stage,
    describe_asymmetry,
)

from genstress.composition.operators.demand import (
    apply_demand_stage,
)

from genstress.composition.operators.pulse import (
    PulseStageError,
    SHIFT_FRACTION,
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


def apply_d_a_t(
    *,
    state,
    d_level,
    a_level,
    t_level,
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

    apply_turning_stage(
        state=
            state,

        level=
            t_level,

        output_file=
            t_file,

        genstress_root=
            GENSTRESS_ROOT,
    )

    return t_file


# =========================================================
# BACKWARD EQUIVALENCE P0-P4
# =========================================================

@pytest.mark.parametrize(
    "level",
    P_LEVELS,
)
def test_p_stage_matches_phase7b_after_d0_a0_t0(
    tmp_path,
    level,
):

    state = make_state()

    apply_d_a_t(
        state=
            state,

        d_level="D0",
        a_level="A0",
        t_level="T0",

        tmp_path=
            tmp_path,
    )

    output = (
        tmp_path
        / (
            f"P_{level}.xml"
        )
    )

    result = apply_pulse_stage(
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
        / "pulse"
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
# STATEFUL D4 -> AE2 -> TR2 -> P4
# =========================================================

def test_d4_ae2_tr2_p4_stateful(
    tmp_path,
):

    state = make_state()

    input_file = apply_d_a_t(
        state=
            state,

        d_level=
            "D4",

        a_level=
            "AE2",

        t_level=
            "TR2",

        tmp_path=
            tmp_path,
    )

    before_snapshot = (
        DemandSnapshot.from_file(
            input_file
        )
    )

    before_pulse = (
        describe_pulse(
            input_file
        )
    )

    before_a = (
        describe_asymmetry(
            input_file
        )
    )

    before_t = (
        describe_turning(
            input_file
        )
    )

    output = (
        tmp_path
        / "D4_AE2_TR2_P4.xml"
    )

    result = apply_pulse_stage(
        state=
            state,

        level=
            "P4",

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

    after_pulse = (
        describe_pulse(
            output
        )
    )

    after_a = (
        describe_asymmetry(
            output
        )
    )

    after_t = (
        describe_turning(
            output
        )
    )

    expected_moved = int(
        (
            SHIFT_FRACTION[
                "P4"
            ]
            *
            before_pulse[
                "source_count"
            ]
        )
        + 0.5
    )

    # ---------------------------------------------
    # P semantics
    # ---------------------------------------------

    assert (
        result.moved
        ==
        expected_moved
    )

    assert (
        after_pulse[
            "pulse_count"
        ]
        ==
        before_pulse[
            "pulse_count"
        ]
        +
        expected_moved
    )

    assert (
        after_pulse[
            "source_count"
        ]
        ==
        before_pulse[
            "source_count"
        ]
        -
        expected_moved
    )

    # ---------------------------------------------
    # Identity / spatial invariants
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
        after_snapshot.route_counts
        ==
        before_snapshot.route_counts
    )

    assert (
        after_snapshot.active_routes
        ==
        before_snapshot.active_routes
    )

    # ---------------------------------------------
    # A must survive P
    # ---------------------------------------------

    assert (
        after_a[
            "eastbound"
        ]
        ==
        before_a[
            "eastbound"
        ]
    )

    assert (
        after_a[
            "westbound"
        ]
        ==
        before_a[
            "westbound"
        ]
    )

    assert (
        after_a[
            "other"
        ]
        ==
        before_a[
            "other"
        ]
    )

    # ---------------------------------------------
    # T must survive P
    # ---------------------------------------------

    assert (
        after_t[
            "approach_movement"
        ]
        ==
        before_t[
            "approach_movement"
        ]
    )

    assert (
        after_t[
            "approach_totals"
        ]
        ==
        before_t[
            "approach_totals"
        ]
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


# =========================================================
# P0 EXACT NO-OP
# =========================================================

def test_p0_is_exact_noop_on_stateful_input(
    tmp_path,
):

    state = make_state()

    input_file = apply_d_a_t(
        state=
            state,

        d_level=
            "D4",

        a_level=
            "AE2",

        t_level=
            "TR2",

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
        / "P0.xml"
    )

    result = apply_pulse_stage(
        state=
            state,

        level=
            "P0",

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
        result.moved
        == 0
    )


# =========================================================
# DETERMINISM
# =========================================================

def test_stateful_pulse_is_deterministic(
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

        apply_d_a_t(
            state=
                state,

            d_level=
                "D4",

            a_level=
                "AW2",

            t_level=
                "TL2",

            tmp_path=
                directory,
        )

        output = (
            directory
            / "result.xml"
        )

        apply_pulse_stage(
            state=
                state,

            level=
                "P4",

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

def test_p_stage_rejects_wrong_stage(
    tmp_path,
):

    state = make_state()

    with pytest.raises(
        PulseStageError
    ):

        apply_pulse_stage(
            state=
                state,

            level=
                "P2",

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

def test_invalid_p_level_rejected(
    tmp_path,
):

    state = make_state()

    apply_d_a_t(
        state=
            state,

        d_level=
            "D2",

        a_level=
            "A0",

        t_level=
            "T0",

        tmp_path=
            tmp_path,
    )

    with pytest.raises(
        PulseStageError
    ):

        apply_pulse_stage(
            state=
                state,

            level=
                "P9",

            output_file=
                (
                    tmp_path
                    / "invalid.xml"
                ),

            genstress_root=
                GENSTRESS_ROOT,
        )