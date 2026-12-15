import json
from pathlib import Path

import pytest


from genstress.composition.composer import (
    GenStressComposer,
    GenStressComposerError,
)

from genstress.composition.contract import (
    CompositionContractError,
)

from genstress.composition.operators.asymmetry import (
    describe_asymmetry,
)

from genstress.composition.operators.pulse import (
    describe_pulse,
)

from genstress.composition.operators.turning import (
    describe_turning,
)

from genstress.composition.state import (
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


# =========================================================
# FACTORY
# =========================================================

def make_composer(
    output_root,
):

    return GenStressComposer(
        project_root=
            ROOT,

        output_root=
            output_root,
    )


# =========================================================
# NEUTRAL SCENARIO
# =========================================================

def test_neutral_scenario_reproduces_baseline(
    tmp_path,
):

    composer = make_composer(
        tmp_path
        / "composed"
    )

    result = composer.compose(
        "D0_A0_T0_C0_P0"
    )

    assert (
        sha256_file(
            result.demand_file
        )
        ==
        sha256_file(
            BASELINE_FILE
        )
    )

    assert (
        result.current_stage
        == "P"
    )

    assert (
        result.trace_length
        == 4
    )


# =========================================================
# OUTPUT STRUCTURE
# =========================================================

def test_composer_creates_expected_structure(
    tmp_path,
):

    composer = make_composer(
        tmp_path
        / "composed"
    )

    result = composer.compose(
        "D2_AE1_TR1_C2_P3"
    )

    scenario_dir = Path(
        result.scenario_dir
    )

    assert (
        scenario_dir.name
        ==
        "D2_AE1_TR1_C2_P3"
    )

    expected = [
        scenario_dir
        / "demand.rou.xml",

        scenario_dir
        / "capacity.add.xml",

        scenario_dir
        / "manifest.json",

        scenario_dir
        / "stages"
        / "01_D"
        / "demand.rou.xml",

        scenario_dir
        / "stages"
        / "02_A"
        / "demand.rou.xml",

        scenario_dir
        / "stages"
        / "03_T"
        / "demand.rou.xml",

        scenario_dir
        / "stages"
        / "04_P"
        / "demand.rou.xml",
    ]

    for file in expected:

        assert file.exists()


# =========================================================
# FULL VECTOR
# =========================================================

def test_composer_generates_full_stress_vector(
    tmp_path,
):

    composer = make_composer(
        tmp_path
        / "composed"
    )

    result = composer.compose(
        "D4_AE2_TR2_C4_P4"
    )

    snapshot = (
        DemandSnapshot.from_file(
            result.demand_file
        )
    )

    asymmetry = (
        describe_asymmetry(
            result.demand_file
        )
    )

    turning = (
        describe_turning(
            result.demand_file
        )
    )

    pulse = (
        describe_pulse(
            result.demand_file
        )
    )

    assert (
        snapshot.vehicle_count
        == 1152
    )

    assert (
        asymmetry[
            "eastbound"
        ]
        == 252
    )

    assert (
        asymmetry[
            "westbound"
        ]
        == 136
    )

    assert (
        asymmetry[
            "other"
        ]
        == 764
    )

    assert (
        turning[
            "global"
        ]
        ==
        {
            "LEFT": 172,
            "THROUGH": 560,
            "RIGHT": 420,
        }
    )

    assert (
        pulse[
            "pulse_count"
        ]
        == 472
    )

    assert (
        pulse[
            "source_count"
        ]
        == 118
    )

    assert (
        sha256_file(
            NET_FILE
        )
        ==
        result.network_sha256
    )


# =========================================================
# MANIFEST
# =========================================================

def test_manifest_contains_composition_trace(
    tmp_path,
):

    composer = make_composer(
        tmp_path
        / "composed"
    )

    result = composer.compose(
        "D2_AE1_TR1_C2_P3"
    )

    with Path(
        result.manifest_file
    ).open(
        encoding="utf-8"
    ) as file:

        manifest = json.load(
            file
        )

    assert (
        manifest[
            "scenario_id"
        ]
        ==
        "D2_AE1_TR1_C2_P3"
    )

    assert (
        manifest[
            "stress_vector"
        ]
        ==
        {
            "D": "D2",
            "A": "AE1",
            "T": "TR1",
            "C": "C2",
            "P": "P3",
        }
    )

    assert (
        len(
            manifest[
                "composition_trace"
            ]
        )
        == 4
    )

    assert [
        entry[
            "operator"
        ]
        for entry
        in manifest[
            "composition_trace"
        ]
    ] == [
        "D",
        "A",
        "T",
        "P",
    ]

    assert (
        manifest[
            "final_state"
        ][
            "current_stage"
        ]
        == "P"
    )

    assert (
        manifest[
            "final_state"
        ][
            "capacity_attached"
        ]
        is True
    )

    assert (
        manifest[
            "reference_tag"
        ]
        ==
        "genstress-v1-phase7b"
    )


# =========================================================
# FINAL DEMAND == P STAGE
# =========================================================

def test_final_demand_equals_p_stage(
    tmp_path,
):

    composer = make_composer(
        tmp_path
        / "composed"
    )

    result = composer.compose(
        "D3_AW1_TL1_C3_P2"
    )

    scenario_dir = Path(
        result.scenario_dir
    )

    p_stage = (
        scenario_dir
        / "stages"
        / "04_P"
        / "demand.rou.xml"
    )

    assert (
        sha256_file(
            result.demand_file
        )
        ==
        sha256_file(
            p_stage
        )
    )


# =========================================================
# DETERMINISM
# =========================================================

def test_composer_is_deterministic(
    tmp_path,
):

    first_root = (
        tmp_path
        / "run1"
    )

    second_root = (
        tmp_path
        / "run2"
    )

    first = (
        make_composer(
            first_root
        )
        .compose(
            "D4_AW2_TL2_C4_P4"
        )
    )

    second = (
        make_composer(
            second_root
        )
        .compose(
            "D4_AW2_TL2_C4_P4"
        )
    )

    assert (
        first.demand_sha256
        ==
        second.demand_sha256
    )

    assert (
        first.capacity_sha256
        ==
        second.capacity_sha256
    )

    assert (
        sha256_file(
            first.manifest_file
        )
        ==
        sha256_file(
            second.manifest_file
        )
    )


# =========================================================
# EXISTING SCENARIO
# =========================================================

def test_existing_scenario_requires_overwrite(
    tmp_path,
):

    composer = make_composer(
        tmp_path
        / "composed"
    )

    scenario = (
        "D2_A0_T0_C0_P0"
    )

    composer.compose(
        scenario
    )

    with pytest.raises(
        GenStressComposerError
    ):

        composer.compose(
            scenario
        )


# =========================================================
# OVERWRITE
# =========================================================

def test_overwrite_regenerates_identically(
    tmp_path,
):

    composer = make_composer(
        tmp_path
        / "composed"
    )

    scenario = (
        "D3_AE1_TR1_C2_P3"
    )

    first = composer.compose(
        scenario
    )

    first_demand_hash = (
        first.demand_sha256
    )

    first_capacity_hash = (
        first.capacity_sha256
    )

    first_manifest_hash = (
        sha256_file(
            first.manifest_file
        )
    )

    second = composer.compose(
        scenario,
        overwrite=True,
    )

    assert (
        second.demand_sha256
        ==
        first_demand_hash
    )

    assert (
        second.capacity_sha256
        ==
        first_capacity_hash
    )

    assert (
        sha256_file(
            second.manifest_file
        )
        ==
        first_manifest_hash
    )


# =========================================================
# INVALID SCENARIO ID
# =========================================================

def test_invalid_scenario_is_rejected(
    tmp_path,
):

    composer = make_composer(
        tmp_path
        / "composed"
    )

    with pytest.raises(
        CompositionContractError
    ):

        composer.compose(
            "D9_A0_T0_C0_P0"
        )