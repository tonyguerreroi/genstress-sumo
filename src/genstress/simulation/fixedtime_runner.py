from pathlib import Path
import json
import subprocess
import xml.etree.ElementTree as ET

import sumolib

from genstress.simulation.maxpressure_runner import (
    prepare_detector_file,
)


# =========================================================
# FROZEN C1 SPECIFICATION
# =========================================================

TLS_IDS = [
    "J1",
    "J2",
    "J3",
    "J4",
    "J5",
    "J6",
]


EXPECTED_OFFSETS = {
    "J1": 0,
    "J2": 29,
    "J3": 0,
    "J4": 29,
    "J5": 0,
    "J6": 29,
}


EXPECTED_PHASE_DURATIONS = [
    40.0,
    3.0,
    1.0,
    10.0,
    3.0,
    1.0,
]


# =========================================================
# CONTROLLER VALIDATION
# =========================================================

def validate_c1_controller(
    controller_file,
):
    """
    Verify that the frozen C1 file still contains
    exactly the controller selected during Phase 5.
    """

    controller_file = Path(
        controller_file
    )


    assert controller_file.exists(), (
        f"C1 controller not found: "
        f"{controller_file}"
    )


    root = ET.parse(
        controller_file
    ).getroot()


    tls_elements = root.findall(
        "tlLogic"
    )


    assert len(tls_elements) == 6, (
        f"Expected 6 traffic lights, "
        f"found {len(tls_elements)}"
    )


    actual_ids = {
        tls.attrib["id"]
        for tls in tls_elements
    }


    assert actual_ids == set(
        TLS_IDS
    )


    for tls in tls_elements:

        tls_id = tls.attrib[
            "id"
        ]


        offset = int(
            float(
                tls.attrib[
                    "offset"
                ]
            )
        )


        assert (
            offset
            == EXPECTED_OFFSETS[
                tls_id
            ]
        ), (
            f"{tls_id}: expected offset "
            f"{EXPECTED_OFFSETS[tls_id]}, "
            f"found {offset}"
        )


        phases = tls.findall(
            "phase"
        )


        assert len(phases) == 6


        durations = [
            float(
                phase.attrib[
                    "duration"
                ]
            )
            for phase in phases
        ]


        assert durations == (
            EXPECTED_PHASE_DURATIONS
        ), (
            f"{tls_id}: unexpected "
            f"phase durations {durations}"
        )


# =========================================================
# RUNNER
# =========================================================

def run_fixedtime(
    *,
    root,
    seed,
    run_dir,
    simulation_end_s=2400.0,
    step_length_s=0.5,
):

    root = Path(
        root
    )

    run_dir = Path(
        run_dir
    )


    run_dir.mkdir(
        parents=True,
        exist_ok=True,
    )


    # =====================================================
    # NETWORK FILES
    # =====================================================

    network_dir = (
        root
        / "networks"
        / "N1_corridor6"
    )


    net_file = (
        network_dir
        / "N1.net.xml"
    )


    route_file = (
        network_dir
        / "demand_od0.rou.xml"
    )


    controller_file = (
        network_dir
        / "controllers"
        / "C1_FIXEDTIME_v1.add.xml"
    )


    base_detector_file = (
        network_dir
        / "detectors_e2.add.xml"
    )


    # =====================================================
    # OUTPUT FILES
    # =====================================================

    tripinfo_file = (
        run_dir
        / "tripinfo.xml"
    )


    summary_file = (
        run_dir
        / "summary.xml"
    )


    statistics_file = (
        run_dir
        / "statistics.xml"
    )


    e2_file = (
        run_dir
        / "e2.xml"
    )


    detector_file = (
        run_dir
        / "detectors.add.xml"
    )


    metadata_file = (
        run_dir
        / "metadata.json"
    )


    stdout_file = (
        run_dir
        / "stdout.log"
    )


    stderr_file = (
        run_dir
        / "stderr.log"
    )


    # =====================================================
    # VALIDATE FROZEN CONTROLLER
    # =====================================================

    validate_c1_controller(
        controller_file
    )


    # =====================================================
    # GENERATE RUN-SPECIFIC E2 FILE
    # =====================================================

    prepare_detector_file(
        source_file=
            base_detector_file,

        destination_file=
            detector_file,

        e2_output_file=
            e2_file,
    )


    # =====================================================
    # SUMO COMMAND
    # =====================================================

    sumo_binary = (
        sumolib.checkBinary(
            "sumo"
        )
    )


    additional_files = (
        f"{detector_file},"
        f"{controller_file}"
    )


    command = [
        sumo_binary,

        "--net-file",
        str(net_file),

        "--route-files",
        str(route_file),

        "--additional-files",
        additional_files,

        "--begin",
        "0",

        "--end",
        str(
            simulation_end_s
        ),

        "--step-length",
        str(
            step_length_s
        ),

        "--seed",
        str(seed),

        "--tripinfo-output",
        str(
            tripinfo_file
        ),

        "--tripinfo-output.write-unfinished",
        "true",

        "--summary-output",
        str(
            summary_file
        ),

        "--summary-output.period",
        "10",

        "--statistic-output",
        str(
            statistics_file
        ),

        "--duration-log.statistics",
        "true",

        "--no-step-log",
        "true",
    ]


    # =====================================================
    # METADATA
    # =====================================================

    metadata = {
        "controller":
            "C1_FIXEDTIME_v1",

        "controller_family":
            "fixed_time",

        "seed":
            seed,

        "simulation_end_s":
            simulation_end_s,

        "step_length_s":
            step_length_s,

        "network":
            "N1_corridor6",

        "demand":
            "OD0_v1",

        "cycle_s":
            58.0,

        "ew_green_s":
            40.0,

        "ns_green_s":
            10.0,

        "offsets_s":
            EXPECTED_OFFSETS,
    }


    with metadata_file.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            metadata,
            file,
            indent=4,
        )


    # =====================================================
    # RUN
    # =====================================================

    print()
    print("=" * 72)
    print(
        f"C1 FIXED-TIME - seed {seed}"
    )
    print("=" * 72)


    result = subprocess.run(
        command,
        cwd=network_dir,
        capture_output=True,
        text=True,
    )


    stdout_file.write_text(
        result.stdout,
        encoding="utf-8",
    )


    stderr_file.write_text(
        result.stderr,
        encoding="utf-8",
    )


    if result.returncode != 0:

        raise RuntimeError(
            f"C1 simulation failed "
            f"for seed={seed}. "
            f"See {stderr_file}"
        )


    print(
        f"Completed seed {seed}"
    )

    print(
        f"Output: {run_dir}"
    )