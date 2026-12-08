from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "src"),
)


from genstress.simulation.coord_maxpressure_runner import (
    run_coord_maxpressure,
)


SEEDS = [
    17,
    29,
    43,
    71,
    97,
]


CANDIDATES = {
    "CMP0": 0.0,
    "CMP1": 1.0,
    "CMP2": 2.0,
    "CMP3": 3.0,
    "CMP4": 4.0,
}


RUNS_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "experiments"
    / "coord_maxpressure"
    / "development"
)


def main():

    total_runs = (
        len(SEEDS)
        * len(CANDIDATES)
    )

    run_number = 0


    print()
    print("=" * 78)
    print(
        "COORDINATION-AWARE MAXPRESSURE "
        "CALIBRATION"
    )
    print("=" * 78)

    print(
        f"Candidates : "
        f"{len(CANDIDATES)}"
    )

    print(
        f"Seeds      : "
        f"{len(SEEDS)}"
    )

    print(
        f"Total runs : "
        f"{total_runs}"
    )


    for candidate, weight in (
        CANDIDATES.items()
    ):

        for seed in SEEDS:

            run_number += 1


            print()
            print(
                f"[{run_number:02d}/"
                f"{total_runs:02d}] "
                f"{candidate} "
                f"lambda={weight:.1f} "
                f"seed={seed}"
            )


            run_dir = (
                RUNS_DIR
                / candidate
                / f"seed_{seed}"
            )


            run_coord_maxpressure(
                root=ROOT,

                seed=seed,

                coordination_weight=
                    weight,

                run_dir=run_dir,

                simulation_end_s=2400.0,

                step_length_s=0.5,

                decision_interval_s=5.0,

                min_green_s=10.0,

                max_green_s=60.0,
            )


    print()
    print("=" * 78)
    print(
        "CA-MP CALIBRATION COMPLETED"
    )
    print("=" * 78)


if __name__ == "__main__":
    main()