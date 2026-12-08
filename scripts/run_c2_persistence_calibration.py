from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "src"),
)


from genstress.simulation.maxpressure_runner import (
    run_maxpressure,
)


# =========================================================
# DEVELOPMENT SEEDS
# =========================================================

SEEDS = [
    17,
    29,
    43,
    71,
    97,
]


# =========================================================
# CANDIDATES
# =========================================================

CANDIDATES = {
    "MP10": 10.0,
    "MP15": 15.0,
    "MP20": 20.0,
    "MP25": 25.0,
    "MP30": 30.0,
}


# =========================================================
# OUTPUT
# =========================================================

RUNS_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "experiments"
    / "c2_persistence"
    / "development"
)


def main():

    total_runs = (
        len(SEEDS)
        * len(CANDIDATES)
    )

    run_number = 0


    print()
    print("=" * 75)
    print(
        "C2 MAXPRESSURE "
        "PERSISTENCE CALIBRATION"
    )
    print("=" * 75)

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


    for candidate_id, min_green in (
        CANDIDATES.items()
    ):

        for seed in SEEDS:

            run_number += 1

            print()
            print(
                f"[{run_number:02d}/"
                f"{total_runs:02d}] "
                f"{candidate_id} "
                f"minGreen={min_green:.0f}s "
                f"seed={seed}"
            )


            run_dir = (
                RUNS_DIR
                / candidate_id
                / f"seed_{seed}"
            )


            run_maxpressure(
                root=ROOT,

                seed=seed,

                run_dir=run_dir,

                simulation_end_s=2400.0,

                step_length_s=0.5,

                decision_interval_s=5.0,

                min_green_s=
                    min_green,

                max_green_s=60.0,
            )


    print()
    print("=" * 75)
    print(
        "PERSISTENCE CALIBRATION "
        "COMPLETED"
    )
    print("=" * 75)


if __name__ == "__main__":
    main()