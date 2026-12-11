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


PULSE_ROOT = (
    NETWORK_DIR
    / "genstress_v1"
    / "pulse"
)


OUTPUT_ROOT = (
    NETWORK_DIR
    / "genstress_v1"
    / "smoke"
    / "pulse"
)


RESULTS_FILE = (
    ROOT
    / "results"
    / "genstress_pulse_smoke.csv"
)


LEVELS = [
    "P0",
    "P1",
    "P2",
    "P3",
    "P4",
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


    return {
        "tripinfo":
            len(trips),

        "completed":
            completed,

        "unfinished":
            len(trips)
            - completed,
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


    rows = []


    print()
    print("=" * 86)
    print(
        "GENSTRESS PULSE - SUMO SMOKE TEST"
    )
    print("=" * 86)


    for level in LEVELS:

        demand_file = (
            PULSE_ROOT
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


        statistics_file = (
            run_dir
            / "statistics.xml"
        )


        summary_file = (
            run_dir
            / "summary.xml"
        )


        stdout_file = (
            run_dir
            / "stdout.log"
        )


        stderr_file = (
            run_dir
            / "stderr.log"
        )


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
        print("-" * 86)
        print(level)
        print("-" * 86)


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
        # SUMO EXECUTION GATE
        # =================================================

        if result.returncode != 0:

            raise RuntimeError(
                f"{level}: SUMO failed.\n"
                f"Return code: "
                f"{result.returncode}\n"
                f"See {stderr_file}"
            )


        required = [
            tripinfo_file,
            statistics_file,
            summary_file,
        ]


        for file in required:

            if not file.exists():

                raise RuntimeError(
                    f"{level}: expected output "
                    f"not generated: {file}"
                )


        # =================================================
        # PARSE RESULTS
        # =================================================

        trip = parse_tripinfo(
            tripinfo_file
        )


        statistics = (
            parse_statistics(
                statistics_file
            )
        )


        # =================================================
        # HARD DEMAND GATE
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

                **statistics,

                "sumo_return_code":
                    result.returncode,

                "load_valid":
                    True,
            }
        )


    # =====================================================
    # SAVE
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
    # HARD ASSERTIONS
    # =====================================================

    assert len(
        dataframe
    ) == 5


    assert (
        dataframe[
            "tripinfo"
        ]
        == 720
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
    print("=" * 94)
    print(
        "GENSTRESS PULSE - SUMO SMOKE SUMMARY"
    )
    print("=" * 94)


    print()
    print(
        dataframe[
            [
                "level",
                "tripinfo",
                "completed",
                "unfinished",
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
        "ALL PULSE-STRESS DEMAND FILES "
        "LOAD AND EXECUTE IN SUMO."
    )


    print()
    print(
        f"Results: "
        f"{RESULTS_FILE}"
    )


if __name__ == "__main__":
    main()