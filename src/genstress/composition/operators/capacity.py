from dataclasses import dataclass
from pathlib import Path

import json
import math
import shutil


from genstress.composition.contract import (
    C_LEVELS,
    NORMALIZED_COORDINATES,
)

from genstress.composition.state import (
    CompositionState,
    DemandSnapshot,
    sha256_file,
)


# =========================================================
# ERROR
# =========================================================

class CapacityStageError(
    RuntimeError
):
    pass


# =========================================================
# RESULT
# =========================================================

@dataclass(frozen=True)
class CapacityStageResult:

    level: str

    stress_value: float

    speed_factor: float

    canonical_source_file: str

    canonical_source_sha256: str

    output_file: str

    output_sha256: str

    network_sha256: str

    demand_sha256: str

    target_lane_count: int

    directionally_symmetric: bool

    canonical_equivalent: bool


# =========================================================
# CANONICAL ARTIFACTS
# =========================================================

def canonical_capacity_artifact(
    *,
    genstress_root,
    level,
):

    if level not in C_LEVELS:

        raise CapacityStageError(
            f"Invalid Capacity Stress "
            f"level {level!r}. "
            f"Allowed: {C_LEVELS}"
        )

    file = (
        Path(genstress_root)
        / "capacity"
        / level
        / (
            f"capacity_"
            f"{level.lower()}"
            f".add.xml"
        )
    )

    if not file.exists():

        raise FileNotFoundError(
            file
        )

    return file


def canonical_capacity_manifest(
    *,
    genstress_root,
    level,
):

    file = (
        Path(genstress_root)
        / "capacity"
        / level
        / "manifest.json"
    )

    if not file.exists():

        raise FileNotFoundError(
            file
        )

    return file


# =========================================================
# MANIFEST VALIDATION
# =========================================================

def validate_capacity_manifest(
    *,
    manifest,
    level,
    network_sha256,
):

    z_c = float(
        NORMALIZED_COORDINATES[
            "C"
        ][
            level
        ]
    )

    expected_speed_factor = (
        1.0
        -
        0.60
        * z_c
    )

    if (
        manifest.get(
            "level"
        )
        != level
    ):

        raise CapacityStageError(
            "Capacity manifest level "
            "does not match requested level."
        )

    if not math.isclose(
        float(
            manifest.get(
                "stress_value",
                float("nan"),
            )
        ),
        z_c,
        abs_tol=1e-12,
    ):

        raise CapacityStageError(
            "Capacity manifest stress_value "
            "does not match composition "
            "contract."
        )

    if not math.isclose(
        float(
            manifest.get(
                "speed_factor",
                float("nan"),
            )
        ),
        expected_speed_factor,
        abs_tol=1e-12,
    ):

        raise CapacityStageError(
            "Capacity manifest speed_factor "
            "does not match composition "
            "contract."
        )

    if (
        manifest.get(
            "net_sha256"
        )
        != network_sha256
    ):

        raise CapacityStageError(
            "Capacity artifact was generated "
            "for a different network SHA256."
        )

    if (
        int(
            manifest.get(
                "target_lane_count",
                -1,
            )
        )
        != 4
    ):

        raise CapacityStageError(
            "Capacity manifest does not "
            "contain four target lanes."
        )

    if (
        manifest.get(
            "directionally_symmetric"
        )
        is not True
    ):

        raise CapacityStageError(
            "Capacity artifact is not "
            "directionally symmetric."
        )

    if (
        manifest.get(
            "network_topology_modified"
        )
        is not False
    ):

        raise CapacityStageError(
            "Capacity manifest indicates "
            "network topology modification."
        )

    if (
        manifest.get(
            "lane_availability_modified"
        )
        is not False
    ):

        raise CapacityStageError(
            "Capacity manifest indicates "
            "lane availability modification."
        )

    return {
        "stress_value":
            z_c,

        "speed_factor":
            expected_speed_factor,

        "target_lane_count":
            4,

        "directionally_symmetric":
            True,
    }


# =========================================================
# APPLY CAPACITY STAGE
# =========================================================

def apply_capacity_stage(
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

    if level not in C_LEVELS:

        raise CapacityStageError(
            f"Invalid Capacity Stress "
            f"level {level!r}."
        )

    # =====================================================
    # C IS ORTHOGONAL
    #
    # It does NOT require a particular current demand stage.
    # It also does NOT modify current_stage.
    #
    # But only one capacity artifact may be attached to a
    # composition state.
    # =====================================================

    if (
        state.capacity_file
        is not None
    ):

        raise CapacityStageError(
            "CompositionState already has "
            "a Capacity Stress artifact."
        )

    network_file = Path(
        state.network_file
    )

    if not network_file.exists():

        raise FileNotFoundError(
            network_file
        )

    current_demand_file = Path(
        state.current_demand_file
    )

    if not current_demand_file.exists():

        raise FileNotFoundError(
            current_demand_file
        )

    # =====================================================
    # BEFORE SNAPSHOTS
    # =====================================================

    network_hash_before = (
        sha256_file(
            network_file
        )
    )

    demand_before = (
        DemandSnapshot.from_file(
            current_demand_file
        )
    )

    current_stage_before = (
        state.current_stage
    )

    trace_length_before = len(
        state.trace
    )

    # =====================================================
    # RESOLVE CANONICAL 7B CAPACITY ARTIFACT
    # =====================================================

    canonical_file = (
        canonical_capacity_artifact(
            genstress_root=
                genstress_root,

            level=
                level,
        )
    )

    canonical_manifest_file = (
        canonical_capacity_manifest(
            genstress_root=
                genstress_root,

            level=
                level,
        )
    )

    with canonical_manifest_file.open(
        encoding="utf-8"
    ) as file:

        manifest = json.load(
            file
        )

    metadata = (
        validate_capacity_manifest(
            manifest=
                manifest,

            level=
                level,

            network_sha256=
                network_hash_before,
        )
    )

    canonical_hash = (
        sha256_file(
            canonical_file
        )
    )

    # =====================================================
    # COPY CANONICAL 7B ARTIFACT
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

    output_hash = (
        sha256_file(
            output_file
        )
    )

    # =====================================================
    # BYTE-FOR-BYTE GATE
    # =====================================================

    if (
        output_hash
        != canonical_hash
    ):

        raise CapacityStageError(
            "Composed Capacity artifact "
            "is not byte-identical to "
            "canonical Phase 7B artifact."
        )

    # =====================================================
    # ORTHOGONALITY GATES
    # =====================================================

    network_hash_after = (
        sha256_file(
            network_file
        )
    )

    demand_after = (
        DemandSnapshot.from_file(
            current_demand_file
        )
    )

    if (
        network_hash_after
        != network_hash_before
    ):

        raise CapacityStageError(
            "Capacity integration modified "
            "N1.net.xml."
        )

    if (
        demand_after.sha256
        != demand_before.sha256
    ):

        raise CapacityStageError(
            "Capacity integration modified "
            "the composed demand."
        )

    if (
        state.current_stage
        != current_stage_before
    ):

        raise CapacityStageError(
            "Capacity integration changed "
            "the demand composition stage."
        )

    if (
        len(
            state.trace
        )
        != trace_length_before
    ):

        raise CapacityStageError(
            "Capacity integration changed "
            "the demand stage trace."
        )

    # =====================================================
    # ATTACH ORTHOGONAL ARTIFACT
    # =====================================================

    state.attach_capacity(
        output_file
    )

    # =====================================================
    # RESULT
    # =====================================================

    return CapacityStageResult(
        level=
            level,

        stress_value=
            metadata[
                "stress_value"
            ],

        speed_factor=
            metadata[
                "speed_factor"
            ],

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
            output_hash,

        network_sha256=
            network_hash_after,

        demand_sha256=
            demand_after.sha256,

        target_lane_count=
            metadata[
                "target_lane_count"
            ],

        directionally_symmetric=
            metadata[
                "directionally_symmetric"
            ],

        canonical_equivalent=
            True,
    )