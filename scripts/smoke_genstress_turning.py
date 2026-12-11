from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

import pandas as pd
import sumolib


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]


NETWORK_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
)


NET_FILE = (
    NETWORK_DIR
    / "N1.net.xml"
)


CONTROLLER_FILE = (
    NETWORK_DIR
    / "controllers"
    / "C1_FIXEDTIME_v1.add.xml"
)


TURNING_ROOT = (
    NETWORK_DIR
    / "genstress_v1"
    / "turning"
)


OUTPUT_ROOT = (
    NETWORK_DIR
    / "genstress_v1"
    / "smoke"
    / "turning"
)


RESULTS_FILE = (
    ROOT
    / "results"
    / "genstress_turning_smoke.csv"
)


# =========================================================
# SCENARIOS
# =========================================================

LEVELS = [
    "TL2",
    "TL1",
    "T0",
    "TR1",
    "TR2",
]


EXPECTED_VEHICLES = 720


# =========================================================
# TRIPINFO
# =========================================================

def parse_tripinfo(
    file,
):

    root = ET.parse(
        file
    ).getroot()


    trips = root.findall(
        "tripinfo"
    )


    completed = sum(
        float(
            trip.attrib.get(
                "arrival",
                "-1",
            )
        ) >= 0

        for trip
        in trips
    )


    unfinished = (
        len(trips)
        - completed
    )


    return {
        "tripinfo":
            len(trips),

        "completed":
            completed,

        "unfinished":
            unfinished,
    }


# =========================================================
# SUMMARY
# =========================================================

def parse_summary(
    file,
):

    root = ET.parse(
        file
    ).getroot()


    steps = root.findall(
        "step"
    )


    if not steps:

        raise RuntimeError(
            f"No <step> records found "
            f"in {file}"
        )


    last = steps[-1]


    return {
        "running":
            int(
                float(
                    last.attrib.get(
                        "running",
                        0,
                    )
                )
            ),

        "waiting":
            int(
                float(
                    last.attrib.get(
                        "waiting",
                        0,
                    )
                )
            ),

        "ended":
            int(
                float(
                    last.attrib.get(
                        "ended",
                        0,
                    )
                )
            ),
    }


# =========================================================
# STATISTICS
# =========================================================

def parse_statistics(
    file,
):

    root = ET.parse(
        file
    ).getroot()


    teleports_element = (
        root.find(
            "teleports"
        )
    )


    safety_element = (
        root.find(
            "safety"
        )
    )


    teleports = 0

    collisions = 0


    if teleports_element is not None:

        teleports = int(
            float(
                teleports_element.attrib.get(
                    "total",
                    0,
                )
            )
        )


    if safety_element is not None:

        collisions = int(
            float(
                safety_element.attrib.get(
                    "collisions",
                    0,
                )
            )
        )


    return {
        "teleports":
            teleports,

        "collisions":
            collisions,
    }


# =========================================================
# MAIN
# =========================================================

def main():

    sumo_binary = (
        sumolib.checkBinary(
            "sumo"
        )
    )


    print()
    print("=" * 82)
    print(
        "GENSTRESS TURNING - SUMO SMOKE TEST"
    )
    print("=" * 82)


    rows = []


    for level in LEVELS:

        # =================================================
        # INPUT
        # =================================================

        demand_file = (
            TURNING_ROOT
            / level
            / (
                f"demand_"
                f"{level.lower()}"
                f".rou.xml"
            )
        )


        if not demand_file.exists():

            raise FileNotFoundError(
                demand_file
            )


        # =================================================
        # OUTPUT DIRECTORY
        # =================================================

        run_dir = (
            OUTPUT_ROOT
            / level
        )


        run_dir.mkdir(
            parents=True,
            exist_ok=True,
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


        stdout_file = (
            run_dir
            / "stdout.log"
        )


        stderr_file = (
            run_dir
            / "stderr.log"
        )


        # =================================================
        # SUMO COMMAND
        # =================================================

        command = [
            sumo_binary,

            "--net-file",
            str(
                NET_FILE
            ),

            "--route-files",
            str(
                demand_file
            ),

            "--additional-files",
            str(
                CONTROLLER_FILE
            ),

            "--begin",
            "0",

            "--end",
            "2400",

            "--step-length",
            "0.5",

            "--seed",
            "17",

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


        print()
        print("-" * 82)

        print(
            f"{level}"
        )

        print("-" * 82)


        # =================================================
        # EXECUTE
        # =================================================

        result = subprocess.run(
            command,

            cwd=NETWORK_DIR,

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


        # =================================================
        # HARD SUMO GATE
        # =================================================

        if result.returncode != 0:

            raise RuntimeError(
                f"{level}: SUMO failed.\n"
                f"Return code: "
                f"{result.returncode}\n"
                f"See:\n"
                f"{stderr_file}"
            )


        required_outputs = [
            tripinfo_file,
            summary_file,
            statistics_file,
        ]


        for output in required_outputs:

            if not output.exists():

                raise RuntimeError(
                    f"{level}: missing "
                    f"expected output "
                    f"{output}"
                )


        # =================================================
        # PARSE
        # =================================================

        trip = parse_tripinfo(
            tripinfo_file
        )


        summary = parse_summary(
            summary_file
        )


        statistics = (
            parse_statistics(
                statistics_file
            )
        )


        # =================================================
        # CRITICAL DEMAND CHECK
        # =================================================

        if (
            trip[
                "tripinfo"
            ]
            != EXPECTED_VEHICLES
        ):

            raise RuntimeError(
                f"{level}: expected "
                f"{EXPECTED_VEHICLES} "
                f"tripinfo records, "
                f"found "
                f"{trip['tripinfo']}."
            )


        # =================================================
        # REPORT
        # =================================================

        print(
            f"Tripinfo    : "
            f"{trip['tripinfo']}"
        )

        print(
            f"Completed   : "
            f"{trip['completed']}"
        )

        print(
            f"Unfinished  : "
            f"{trip['unfinished']}"
        )

        print(
            f"Running     : "
            f"{summary['running']}"
        )

        print(
            f"Waiting     : "
            f"{summary['waiting']}"
        )

        print(
            f"Ended       : "
            f"{summary['ended']}"
        )

        print(
            f"Teleports   : "
            f"{statistics['teleports']}"
        )

        print(
            f"Collisions  : "
            f"{statistics['collisions']}"
        )


        rows.append(
            {
                "level":
                    level,

                "expected":
                    EXPECTED_VEHICLES,

                **trip,

                **summary,

                **statistics,

                "sumo_return_code":
                    result.returncode,

                "load_valid":
                    True,
            }
        )


    # =====================================================
    # SAVE SUMMARY
    # =====================================================

    dataframe = pd.DataFrame(
        rows
    )


    RESULTS_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    dataframe.to_csv(
        RESULTS_FILE,
        index=False,
    )


    # =====================================================
    # FINAL HARD ASSERTIONS
    # =====================================================

    assert len(
        dataframe
    ) == 5


    assert (
        dataframe[
            "tripinfo"
        ]
        == EXPECTED_VEHICLES
    ).all()


    assert (
        dataframe[
            "sumo_return_code"
        ]
        == 0
    ).all()


    assert (
        dataframe[
            "load_valid"
        ]
    ).all()


    # =====================================================
    # FINAL REPORT
    # =====================================================

    print()
    print("=" * 100)
    print(
        "GENSTRESS TURNING - "
        "SUMO SMOKE SUMMARY"
    )
    print("=" * 100)


    print()
    print(
        dataframe[
            [
                "level",
                "tripinfo",
                "completed",
                "unfinished",
                "running",
                "waiting",
                "teleports",
                "collisions",
                "load_valid",
            ]
        ].to_string(
            index=False
        )
    )


    print()
    print(
        "ALL TURNING-STRESS DEMAND FILES "
        "LOAD AND EXECUTE IN SUMO."
    )


    print()
    print(
        f"Results: "
        f"{RESULTS_FILE}"
    )


if __name__ == "__main__":
    main()