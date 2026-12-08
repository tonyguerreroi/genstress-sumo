from collections import defaultdict
from pathlib import Path
import csv
import json
import xml.etree.ElementTree as ET

import sumolib
import traci

from genstress.controllers.maxpressure import (
    EW,
    NS,
    get_approach_groups,
)

from genstress.controllers.coord_maxpressure import (
    CoordinationAwareMaxPressureController,
)


TLS_IDS = [
    "J1",
    "J2",
    "J3",
    "J4",
    "J5",
    "J6",
]


PROGRAM_ID = "C2_MAXPRESSURE_v1"


PHASE_EW_GREEN = 0
PHASE_EW_YELLOW = 1

PHASE_NS_GREEN = 3
PHASE_NS_YELLOW = 4


# =========================================================
# DETECTOR HELPERS
# =========================================================

def load_detector_map(
    manifest_file,
):

    with Path(
        manifest_file
    ).open(
        encoding="utf-8"
    ) as file:

        manifest = json.load(
            file
        )


    detector_map = defaultdict(
        list
    )


    for detector in manifest[
        "detectors"
    ]:

        detector_map[
            detector["approach"]
        ].append(
            detector["id"]
        )


    return dict(
        detector_map
    )


def prepare_detector_file(
    source_file,
    destination_file,
    e2_output_file,
):

    root = ET.parse(
        source_file
    ).getroot()


    output_path = (
        Path(e2_output_file)
        .resolve()
        .as_posix()
    )


    for detector in root.findall(
        "laneAreaDetector"
    ):

        detector.set(
            "file",
            output_path,
        )


    ET.indent(
        root,
        space="    ",
    )


    ET.ElementTree(
        root
    ).write(
        destination_file,
        encoding="UTF-8",
        xml_declaration=True,
    )


def read_queues(
    detector_map,
):

    queues = {}


    for (
        approach,
        detector_ids,
    ) in detector_map.items():

        queues[
            approach
        ] = sum(

            traci.lanearea
            .getJamLengthVehicle(
                detector_id
            )

            for detector_id
            in detector_ids
        )


    return queues


# =========================================================
# RAW PRESSURE PREFERENCE
# =========================================================

def raw_pressure_preference(
    pressure_ew,
    pressure_ns,
    current_action,
):
    """
    What vanilla MaxPressure would prefer
    before adding coordination.

    Tie -> keep current action.
    """

    if pressure_ew > pressure_ns:
        return EW

    if pressure_ns > pressure_ew:
        return NS

    return current_action


# =========================================================
# RUNNER
# =========================================================

def run_coord_maxpressure(
    *,
    root,
    seed,
    coordination_weight,
    run_dir,
    simulation_end_s=2400.0,
    step_length_s=0.5,
    decision_interval_s=5.0,
    min_green_s=10.0,
    max_green_s=60.0,
):

    root = Path(root)

    run_dir = Path(
        run_dir
    )

    run_dir.mkdir(
        parents=True,
        exist_ok=True,
    )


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

    base_detector_file = (
        network_dir
        / "detectors_e2.add.xml"
    )

    detector_manifest = (
        network_dir
        / "e2_manifest.json"
    )

    tls_file = (
        network_dir
        / "controllers"
        / "C2_MAXPRESSURE_v1.add.xml"
    )

    turning_file = (
        network_dir
        / "od0_turning_ratios.json"
    )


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

    decisions_file = (
        run_dir
        / "decisions.csv"
    )

    metadata_file = (
        run_dir
        / "metadata.json"
    )


    # =====================================================
    # DETECTORS
    # =====================================================

    prepare_detector_file(
        source_file=
            base_detector_file,

        destination_file=
            detector_file,

        e2_output_file=
            e2_file,
    )


    detector_map = (
        load_detector_map(
            detector_manifest
        )
    )


    # =====================================================
    # CONTROLLER
    # =====================================================

    with turning_file.open(
        encoding="utf-8"
    ) as file:

        turning_ratios = (
            json.load(file)
        )


    controller = (
        CoordinationAwareMaxPressureController(
            turning_ratios,

            coordination_weight=
                coordination_weight,

            min_green_s=
                min_green_s,

            max_green_s=
                max_green_s,

            hysteresis=
                0.0,
        )
    )


    # =====================================================
    # SUMO
    # =====================================================

    sumo_binary = (
        sumolib.checkBinary(
            "sumo"
        )
    )


    additional_files = (
        f"{detector_file},"
        f"{tls_file}"
    )


    sumo_command = [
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
        str(tripinfo_file),

        "--tripinfo-output.write-unfinished",
        "true",

        "--summary-output",
        str(summary_file),

        "--summary-output.period",
        "10",

        "--statistic-output",
        str(statistics_file),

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
            "C2_COORDMP_v1",

        "base_controller":
            "C2_MAXPRESSURE_v1",

        "seed":
            seed,

        "coordination_weight":
            coordination_weight,

        "simulation_end_s":
            simulation_end_s,

        "step_length_s":
            step_length_s,

        "decision_interval_s":
            decision_interval_s,

        "min_green_s":
            min_green_s,

        "max_green_s":
            max_green_s,

        "demand":
            "OD0_v1",

        "network":
            "N1_corridor6",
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


    print()
    print("=" * 75)
    print(
        "COORDINATION-AWARE MAXPRESSURE"
    )
    print("=" * 75)

    print(
        f"Seed                : {seed}"
    )

    print(
        f"Coordination weight : "
        f"{coordination_weight}"
    )


    traci.start(
        sumo_command
    )


    state = {}


    try:

        # =================================================
        # INITIALIZATION
        # =================================================

        for tls_id in TLS_IDS:

            traci.trafficlight.setProgram(
                tls_id,
                PROGRAM_ID,
            )

            traci.trafficlight.setPhase(
                tls_id,
                PHASE_EW_GREEN,
            )


            state[
                tls_id
            ] = {

                "action":
                    EW,

                "green_start":
                    0.0,

                "next_decision":
                    decision_interval_s,

                "previous_phase":
                    PHASE_EW_GREEN,
            }


        # =================================================
        # DECISION LOG
        # =================================================

        with decisions_file.open(
            "w",
            newline="",
            encoding="utf-8",
        ) as file:

            fieldnames = [
                "time_s",
                "junction",

                "phase",
                "current_action",

                "green_elapsed_s",

                "queue_ew_a",
                "queue_ew_b",
                "queue_n",
                "queue_s",

                "pressure_ew",
                "pressure_ns",

                "raw_pressure_preference",

                "coordination_preference",
                "coordination_weight",

                "score_ew",
                "score_ns",

                "desired_action",

                "coordination_overrode_pressure",

                "reason",
                "switched",
            ]


            writer = csv.DictWriter(
                file,
                fieldnames=fieldnames,
            )

            writer.writeheader()


            # =============================================
            # SIMULATION LOOP
            # =============================================

            while (
                traci.simulation
                .getTime()
                < simulation_end_s
            ):

                traci.simulationStep()


                sim_time = (
                    traci.simulation
                    .getTime()
                )


                queues = (
                    read_queues(
                        detector_map
                    )
                )


                for tls_id in TLS_IDS:

                    tls_state = (
                        state[
                            tls_id
                        ]
                    )


                    phase = (
                        traci
                        .trafficlight
                        .getPhase(
                            tls_id
                        )
                    )


                    # =====================================
                    # DETECT NEW GREEN
                    # =====================================

                    if (
                        phase
                        != tls_state[
                            "previous_phase"
                        ]
                    ):

                        if (
                            phase
                            == PHASE_EW_GREEN
                        ):

                            tls_state[
                                "action"
                            ] = EW

                            tls_state[
                                "green_start"
                            ] = sim_time

                            tls_state[
                                "next_decision"
                            ] = (
                                sim_time
                                + decision_interval_s
                            )


                        elif (
                            phase
                            == PHASE_NS_GREEN
                        ):

                            tls_state[
                                "action"
                            ] = NS

                            tls_state[
                                "green_start"
                            ] = sim_time

                            tls_state[
                                "next_decision"
                            ] = (
                                sim_time
                                + decision_interval_s
                            )


                    # =====================================
                    # DECISIONS ONLY DURING GREEN
                    # =====================================

                    if phase in (
                        PHASE_EW_GREEN,
                        PHASE_NS_GREEN,
                    ):

                        if (
                            sim_time
                            + 1e-9
                            >= tls_state[
                                "next_decision"
                            ]
                        ):

                            elapsed = (
                                sim_time
                                - tls_state[
                                    "green_start"
                                ]
                            )


                            decision = (
                                controller.decide(
                                    junction_id=
                                        tls_id,

                                    current_action=
                                        tls_state[
                                            "action"
                                        ],

                                    green_elapsed_s=
                                        elapsed,

                                    queues=
                                        queues,

                                    sim_time_s=
                                        sim_time,
                                )
                            )


                            raw_preference = (
                                raw_pressure_preference(
                                    decision.pressure_ew,
                                    decision.pressure_ns,
                                    tls_state[
                                        "action"
                                    ],
                                )
                            )


                            # Only call it a coordination override
                            # when normal decision-making is legal.
                            # min_green and max_green take precedence.

                            coordination_override = (
                                elapsed
                                >= min_green_s

                                and elapsed
                                < max_green_s

                                and decision
                                .desired_action
                                != raw_preference
                            )


                            groups = (
                                get_approach_groups(
                                    tls_id
                                )
                            )


                            ew_a = (
                                groups[EW][0]
                            )

                            ew_b = (
                                groups[EW][1]
                            )

                            north = (
                                groups[NS][0]
                            )

                            south = (
                                groups[NS][1]
                            )


                            switched = False


                            if (
                                decision
                                .desired_action
                                != tls_state[
                                    "action"
                                ]
                            ):

                                if (
                                    tls_state[
                                        "action"
                                    ]
                                    == EW
                                ):

                                    traci.trafficlight.setPhase(
                                        tls_id,
                                        PHASE_EW_YELLOW,
                                    )

                                else:

                                    traci.trafficlight.setPhase(
                                        tls_id,
                                        PHASE_NS_YELLOW,
                                    )


                                switched = True


                            writer.writerow(
                                {
                                    "time_s":
                                        sim_time,

                                    "junction":
                                        tls_id,

                                    "phase":
                                        phase,

                                    "current_action":
                                        tls_state[
                                            "action"
                                        ],

                                    "green_elapsed_s":
                                        elapsed,

                                    "queue_ew_a":
                                        queues.get(
                                            ew_a,
                                            0,
                                        ),

                                    "queue_ew_b":
                                        queues.get(
                                            ew_b,
                                            0,
                                        ),

                                    "queue_n":
                                        queues.get(
                                            north,
                                            0,
                                        ),

                                    "queue_s":
                                        queues.get(
                                            south,
                                            0,
                                        ),

                                    "pressure_ew":
                                        decision
                                        .pressure_ew,

                                    "pressure_ns":
                                        decision
                                        .pressure_ns,

                                    "raw_pressure_preference":
                                        raw_preference,

                                    "coordination_preference":
                                        decision
                                        .coordination_preference,

                                    "coordination_weight":
                                        coordination_weight,

                                    "score_ew":
                                        decision
                                        .score_ew,

                                    "score_ns":
                                        decision
                                        .score_ns,

                                    "desired_action":
                                        decision
                                        .desired_action,

                                    "coordination_overrode_pressure":
                                        coordination_override,

                                    "reason":
                                        decision
                                        .reason,

                                    "switched":
                                        switched,
                                }
                            )


                            tls_state[
                                "next_decision"
                            ] = (
                                sim_time
                                + decision_interval_s
                            )


                    tls_state[
                        "previous_phase"
                    ] = phase


    finally:

        traci.close()


    print()
    print(
        "CA-MP run completed."
    )

    print(
        f"Output: {run_dir}"
    )