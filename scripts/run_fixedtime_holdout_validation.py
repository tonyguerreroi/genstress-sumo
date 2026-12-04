from pathlib import Path
import json
import subprocess

import sumolib


ROOT = Path(__file__).resolve().parents[1]

NETWORK_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
)

CALIBRATION_DIR = (
    NETWORK_DIR
    / "calibration"
    / "fixedtime"
    / "offsets"
)

RUNS_DIR = (
    CALIBRATION_DIR
    / "holdout_runs"
)

MANIFEST_FILE = (
    CALIBRATION_DIR
    / "offset_candidates.json"
)

NET_FILE = (
    NETWORK_DIR
    / "N1.net.xml"
)

ROUTE_FILE = (
    NETWORK_DIR
    / "demand_od0.rou.xml"
)


SEEDS = [
    11,
    13,
    19,
    23,
    31,
    37,
    41,
    53,
    59,
    61,
]


def main():

    with MANIFEST_FILE.open(
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)


    sumo_binary = (
        sumolib.checkBinary(
            "sumo"
        )
    )


    RUNS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )


    total_runs = (
        len(
            manifest["candidates"]
        )
        * len(SEEDS)
    )

    run_number = 0


    print()
    print("=" * 72)
    print(
        "FIXED-TIME HOLDOUT VALIDATION"
    )
    print("=" * 72)

    print(
        f"Candidates : "
        f"{len(manifest['candidates'])}"
    )

    print(
        f"Seeds      : "
        f"{len(SEEDS)}"
    )

    print(
        f"Total runs : "
        f"{total_runs}"
    )


    for candidate in (
        manifest["candidates"]
    ):

        candidate_id = (
            candidate["candidate"]
        )

        program_file = (
            ROOT
            / candidate["file"]
        )


        for seed in SEEDS:

            run_number += 1

            run_dir = (
                RUNS_DIR
                / candidate_id
                / f"seed_{seed}"
            )

            run_dir.mkdir(
                parents=True,
                exist_ok=True,
            )


            tripinfo = (
                run_dir
                / "tripinfo.xml"
            )

            summary = (
                run_dir
                / "summary.xml"
            )

            statistics = (
                run_dir
                / "statistics.xml"
            )


            command = [
                sumo_binary,

                "--net-file",
                str(NET_FILE),

                "--route-files",
                str(ROUTE_FILE),

                "--additional-files",
                str(program_file),

                "--begin",
                "0",

                "--end",
                "2400",

                "--step-length",
                "0.5",

                "--seed",
                str(seed),

                "--tripinfo-output",
                str(tripinfo),

                "--summary-output",
                str(summary),

                "--summary-output.period",
                "10",

                "--statistic-output",
                str(statistics),

                "--duration-log.statistics",
                "true",

                "--no-step-log",
                "true",
            ]


            print()
            print(
                f"[{run_number:02d}/"
                f"{total_runs:02d}] "
                f"{candidate_id} "
                f"seed={seed}"
            )


            result = subprocess.run(
                command,
                cwd=NETWORK_DIR,
                capture_output=True,
                text=True,
            )


            (
                run_dir
                / "stdout.log"
            ).write_text(
                result.stdout,
                encoding="utf-8",
            )


            (
                run_dir
                / "stderr.log"
            ).write_text(
                result.stderr,
                encoding="utf-8",
            )


            if result.returncode != 0:

                raise RuntimeError(
                    f"SUMO failed: "
                    f"{candidate_id}, "
                    f"seed={seed}"
                )


    print()
    print("=" * 72)
    print(
        "ALL HOLDOUT VALIDATION "
        "RUNS COMPLETED"
    )
    print("=" * 72)


if __name__ == "__main__":
    main()