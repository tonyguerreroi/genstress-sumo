from pathlib import Path
import argparse
import sys


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "src"),
)


from genstress.simulation.maxpressure_runner import (
    run_maxpressure,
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


RUNS_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "experiments"
    / "c2_maxpressure"
    / "holdout"
)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help=(
            "Run only one seed. "
            "If omitted, run all holdout seeds."
        ),
    )

    args = parser.parse_args()


    if args.seed is None:

        seeds = SEEDS

    else:

        seeds = [
            args.seed
        ]


    print()
    print("=" * 72)
    print("C2 MAXPRESSURE HOLDOUT")
    print("=" * 72)

    print(
        f"Runs: {len(seeds)}"
    )


    for index, seed in enumerate(
        seeds,
        start=1,
    ):

        print()
        print(
            f"[{index:02d}/"
            f"{len(seeds):02d}] "
            f"seed={seed}"
        )


        run_dir = (
            RUNS_DIR
            / f"seed_{seed}"
        )


        run_maxpressure(
            root=ROOT,

            seed=seed,

            run_dir=run_dir,

            simulation_end_s=2400.0,

            step_length_s=0.5,

            decision_interval_s=5.0,

            min_green_s=10.0,

            max_green_s=60.0,
        )


    print()
    print("=" * 72)
    print(
        "C2 HOLDOUT RUNS COMPLETED"
    )
    print("=" * 72)


if __name__ == "__main__":
    main()