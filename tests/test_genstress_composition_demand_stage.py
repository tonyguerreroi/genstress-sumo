from pathlib import Path

import pytest


from genstress.composition.contract import (
    D_LEVELS,
)

from genstress.composition.operators.demand import (
    DemandStageError,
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
# EXPECTED COUNTS
# =========================================================

EXPECTED_COUNTS = {
    "D0": 720,
    "D1": 828,
    "D2": 936,
    "D3": 1044,
    "D4": 1152,
}


# =========================================================
# STATE FACTORY
# =========================================================

def make_state():

    return CompositionState(
        scenario_id=
            "TEST",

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
# BACKWARD EQUIVALENCE
# =========================================================

@pytest.mark.parametrize(
    "level",
    D_LEVELS,
)
def test_d_stage_is_byte_equivalent_to_phase7b(
    tmp_path,
    level,
):

    state = make_state()


    output_file = (
        tmp_path
        / level
        / "demand.rou.xml"
    )


    result = apply_demand_stage(
        state=
            state,

        level=
            level,

        output_file=
            output_file,

        genstress_root=
            GENSTRESS_ROOT,
    )


    canonical_file = (
        GENSTRESS_ROOT
        / "demand"
        / level
        / (
            f"demand_"
            f"{level.lower()}"
            f".rou.xml"
        )
    )


    assert (
        sha256_file(
            output_file
        )
        ==
        sha256_file(
            canonical_file
        )
    )


    assert (
        result.output_sha256
        ==
        result.canonical_source_sha256
    )


    assert (
        result.vehicle_count
        ==
        EXPECTED_COUNTS[
            level
        ]
    )


    assert (
        result.route_group_count
        == 62
    )


# =========================================================
# STATE ADVANCEMENT
# =========================================================

def test_d_stage_advances_composition_state(
    tmp_path,
):

    state = make_state()


    output_file = (
        tmp_path
        / "demand.rou.xml"
    )


    result = apply_demand_stage(
        state=
            state,

        level=
            "D2",

        output_file=
            output_file,

        genstress_root=
            GENSTRESS_ROOT,
    )


    assert (
        state.current_stage
        == "D"
    )


    assert (
        Path(
            state.current_demand_file
        )
        ==
        output_file
    )


    assert (
        len(
            state.trace
        )
        == 1
    )


    trace = state.trace[0]


    assert (
        trace.operator
        == "D"
    )


    assert (
        trace.output_sha256
        ==
        result.output_sha256
    )


# =========================================================
# D CANNOT BE APPLIED TWICE
# =========================================================

def test_d_stage_cannot_be_applied_twice(
    tmp_path,
):

    state = make_state()


    first = (
        tmp_path
        / "first.xml"
    )


    second = (
        tmp_path
        / "second.xml"
    )


    apply_demand_stage(
        state=
            state,

        level=
            "D2",

        output_file=
            first,

        genstress_root=
            GENSTRESS_ROOT,
    )


    with pytest.raises(
        DemandStageError
    ):

        apply_demand_stage(
            state=
                state,

            level=
                "D3",

            output_file=
                second,

            genstress_root=
                GENSTRESS_ROOT,
        )


# =========================================================
# INVALID LEVEL
# =========================================================

def test_invalid_d_level_rejected(
    tmp_path,
):

    state = make_state()


    with pytest.raises(
        DemandStageError
    ):

        apply_demand_stage(
            state=
                state,

            level=
                "D9",

            output_file=
                (
                    tmp_path
                    / "invalid.xml"
                ),

            genstress_root=
                GENSTRESS_ROOT,
        )