from pathlib import Path
import argparse
import sys


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "src"),
)


from genstress.simulation.coord_maxpressure_runner import (
    run_coord_maxpressure,
)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--lambda-value",
        type=float,
        required=True,
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=17,
    )

    args = parser.parse_args()


    weight_label = (
        str(args.lambda_value)
        .replace(".", "_")
    )


    run_dir = (
        ROOT
        / "networks"
        / "N1_corridor6"
        / "experiments"
        / "coord_maxpressure"
        / "smoke"
        / f"lambda_{weight_label}"
        / f"seed_{args.seed}"
    )


    run_coord_maxpressure(
        root=ROOT,

        seed=args.seed,

        coordination_weight=
            args.lambda_value,

        run_dir=run_dir,

        simulation_end_s=2400.0,

        step_length_s=0.5,

        decision_interval_s=5.0,

        min_green_s=10.0,

        max_green_s=60.0,
    )


if __name__ == "__main__":
    main()