from dataclasses import dataclass
from pathlib import Path

import shutil


from genstress.composition.contract import (
    D_LEVELS,
)

from genstress.composition.state import (
    CompositionState,
    DemandSnapshot,
    sha256_file,
)


# =========================================================
# ERROR
# =========================================================

class DemandStageError(
    RuntimeError
):
    pass


# =========================================================
# RESULT
# =========================================================

@dataclass(frozen=True)
class DemandStageResult:

    level: str

    canonical_source_file: str

    canonical_source_sha256: str

    output_file: str

    output_sha256: str

    vehicle_count: int

    route_group_count: int


# =========================================================
# CANONICAL ARTIFACT
# =========================================================

def canonical_demand_artifact(
    *,
    genstress_root,
    level,
):

    if level not in D_LEVELS:

        raise DemandStageError(
            f"Invalid Demand Stress level "
            f"{level!r}. "
            f"Allowed: {D_LEVELS}"
        )


    genstress_root = Path(
        genstress_root
    )


    file = (
        genstress_root
        / "demand"
        / level
        / (
            f"demand_"
            f"{level.lower()}"
            f".rou.xml"
        )
    )


    if not file.exists():

        raise FileNotFoundError(
            file
        )


    return file


# =========================================================
# APPLY D STAGE
# =========================================================

def apply_demand_stage(
    *,
    state,
    level,
    output_file,
    genstress_root,
):

    if not isinstance(
        state,
        CompositionState,
    ):

        raise TypeError(
            "state must be a "
            "CompositionState."
        )


    # =====================================================
    # D MUST BE FIRST
    # =====================================================

    if (
        state.current_stage
        != "BASELINE"
    ):

        raise DemandStageError(
            "Demand Stress must be the first "
            "demand-composition stage. "
            f"Current stage is "
            f"{state.current_stage!r}."
        )


    # =====================================================
    # VERIFY CURRENT STATE IS STILL BASELINE
    # =====================================================

    baseline = (
        DemandSnapshot.from_file(
            state.baseline_demand_file
        )
    )


    current = (
        state.snapshot()
    )


    if (
        current.sha256
        != baseline.sha256
    ):

        raise DemandStageError(
            "CompositionState is marked as "
            "BASELINE but current demand "
            "does not match baseline SHA256."
        )


    # =====================================================
    # RESOLVE CANONICAL 7B ARTIFACT
    # =====================================================

    canonical_file = (
        canonical_demand_artifact(
            genstress_root=
                genstress_root,

            level=
                level,
        )
    )


    canonical_hash = (
        sha256_file(
            canonical_file
        )
    )


    canonical_snapshot = (
        DemandSnapshot.from_file(
            canonical_file
        )
    )


    # =====================================================
    # COPY INTO COMPOSED WORKSPACE
    # =====================================================

    output_file = Path(
        output_file
    )


    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    shutil.copy2(
        canonical_file,
        output_file,
    )


    copied_hash = (
        sha256_file(
            output_file
        )
    )


    # =====================================================
    # HARD BACKWARD-EQUIVALENCE GATE
    # =====================================================

    if (
        copied_hash
        != canonical_hash
    ):

        raise DemandStageError(
            "D-stage output is not "
            "byte-identical to canonical "
            "Phase 7B artifact."
        )


    # =====================================================
    # ADVANCE COMPOSITION STATE
    # =====================================================

    output_snapshot = (
        state.advance_demand(
            operator="D",
            output_file=
                output_file,
        )
    )


    if (
        output_snapshot.sha256
        != canonical_hash
    ):

        raise DemandStageError(
            "CompositionState snapshot hash "
            "does not match canonical "
            "Demand Stress artifact."
        )


    # =====================================================
    # RESULT
    # =====================================================

    return DemandStageResult(
        level=
            level,

        canonical_source_file=
            str(
                canonical_file
            ),

        canonical_source_sha256=
            canonical_hash,

        output_file=
            str(
                output_file
            ),

        output_sha256=
            output_snapshot.sha256,

        vehicle_count=
            output_snapshot.vehicle_count,

        route_group_count=
            len(
                output_snapshot.active_routes
            ),
    )