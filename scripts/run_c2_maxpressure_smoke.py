from collections import defaultdict
from pathlib import Path
import csv
import json
import sys


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "src"),
)


import sumolib
import traci


from genstress.controllers.maxpressure import (
    EW,
    NS,
    MaxPressureController,
)


# =========================================================
# PATHS
# =========================================================

NETWORK_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
)

NET_FILE = (
    NETWORK_DIR
    / "N1.net.xml"
)

ROUTE_FILE = (
    NETWORK_DIR
    / "demand_od0.rou.xml"
)

DETECTOR_FILE = (
    NETWORK_DIR
    / "detectors_e2_c2.add.xml"
)

TLS_FILE = (
    NETWORK_DIR
    / "controllers"
    / "C2_MAXPRESSURE_v1.add.xml"
)

TURNING_FILE = (
    NETWORK_DIR
    / "od0_turning_ratios.json"
)

E2_MANIFEST = (
    NETWORK_DIR
    / "e2_manifest.json"
)

OUTPUT_DIR = (
    NETWORK_DIR
    / "output"
)

DECISION_LOG = (
    ROOT
    / "data"
    / "raw"
    / "c2_maxpressure_smoke_decisions.csv"
)


# =========================================================
# CONTROLLER PARAMETERS
# =========================================================

STEP_LENGTH = 0.5

DECISION_INTERVAL = 5.0

MIN_GREEN = 10.0
MAX_GREEN = 60.0

SIM_END = 300.0

SEED = 17


TLS_IDS = [
    "J1",
    "J2",
    "J3",
    "J4",
    "J5",
    "J6",
]


PHASE_EW_GREEN = 0
PHASE_EW_YELLOW = 1

PHASE_NS_GREEN = 3
PHASE_NS_YELLOW = 4


PROGRAM_ID = (
    "C2_MAXPRESSURE_v1"
)


# =========================================================
# DETECTOR MAP
# =========================================================

def load_detector_map():

    with E2_MANIFEST.open(
        encoding="utf-8"
    ) as file:

        manifest = json.load(
            file
        )


    detectors = defaultdict(list)


    for detector in manifest[
        "detectors"
    ]:

        detectors[
            detector["approach"]
        ].append(
            detector["id"]
        )


    return dict(detectors)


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
# MAIN
# =========================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    DECISION_LOG.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    detector_map = (
        load_detector_map()
    )


    controller = (
        MaxPressureController
        .from_json(
            TURNING_FILE,
            min_green_s=MIN_GREEN,
            max_green_s=MAX_GREEN,
            hysteresis=0.0,
        )
    )


    sumo_binary = (
        sumolib.checkBinary(
            "sumo"
        )
    )


    additional_files = (
        f"{DETECTOR_FILE},"
        f"{TLS_FILE}"
    )


    sumo_command = [
        sumo_binary,

        "--net-file",
        str(NET_FILE),

        "--route-files",
        str(ROUTE_FILE),

        "--additional-files",
        additional_files,

        "--begin",
        "0",

        "--end",
        str(SIM_END),

        "--step-length",
        str(STEP_LENGTH),

        "--seed",
        str(SEED),

        "--tripinfo-output",
        str(
            OUTPUT_DIR
            / "tripinfo_c2_smoke.xml"
        ),

        "--summary-output",
        str(
            OUTPUT_DIR
            / "summary_c2_smoke.xml"
        ),

        "--statistic-output",
        str(
            OUTPUT_DIR
            / "statistics_c2_smoke.xml"
        ),

        "--no-step-log",
        "true",
    ]


    print()
    print("=" * 70)
    print("C2 MAXPRESSURE SMOKE TEST")
    print("=" * 70)

    print(
        f"Simulation end : "
        f"{SIM_END} s"
    )

    print(
        f"Decision step  : "
        f"{DECISION_INTERVAL} s"
    )

    print(
        f"Min green      : "
        f"{MIN_GREEN} s"
    )

    print(
        f"Max green      : "
        f"{MAX_GREEN} s"
    )


    traci.start(
        sumo_command
    )


    # -----------------------------------------------------
    # Controller state
    # -----------------------------------------------------

    state = {}


    try:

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
                    DECISION_INTERVAL,

                "previous_phase":
                    PHASE_EW_GREEN,
            }


        # -------------------------------------------------
        # Decision log
        # -------------------------------------------------

        with DECISION_LOG.open(
            "w",
            newline="",
            encoding="utf-8",
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "time_s",
                    "junction",
                    "phase",
                    "current_action",
                    "green_elapsed_s",
                    "pressure_ew",
                    "pressure_ns",
                    "desired_action",
                    "reason",
                    "switched",
                ],
            )

            writer.writeheader()


            # ---------------------------------------------
            # Simulation loop
            # ---------------------------------------------

            while (
                traci.simulation
                .getTime()
                < SIM_END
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


                    # -------------------------------------
                    # Detect beginning of new green
                    # -------------------------------------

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
                                + DECISION_INTERVAL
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
                                + DECISION_INTERVAL
                            )


                    # -------------------------------------
                    # Decisions only during green
                    # -------------------------------------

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
                                controller
                                .decide(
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
                                )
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


                                print(
                                    f"t={sim_time:6.1f} "
                                    f"{tls_id} "
                                    f"{tls_state['action']}"
                                    f" -> "
                                    f"{decision.desired_action} "
                                    f"P_EW="
                                    f"{decision.pressure_ew:.2f} "
                                    f"P_NS="
                                    f"{decision.pressure_ns:.2f} "
                                    f"reason="
                                    f"{decision.reason}"
                                )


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

                                    "pressure_ew":
                                        decision
                                        .pressure_ew,

                                    "pressure_ns":
                                        decision
                                        .pressure_ns,

                                    "desired_action":
                                        decision
                                        .desired_action,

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
                                + DECISION_INTERVAL
                            )


                    tls_state[
                        "previous_phase"
                    ] = phase


    finally:

        traci.close()


    print()
    print("=" * 70)
    print("C2 SMOKE TEST COMPLETED")
    print("=" * 70)

    print(
        f"Decision log: "
        f"{DECISION_LOG}"
    )


if __name__ == "__main__":
    main()