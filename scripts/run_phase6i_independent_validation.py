from pathlib import Path
import argparse
import json
import sys


# =========================================================
# PROJECT ROOT
# =========================================================

ROOT = Path(__file__).resolve().parents[1]


sys.path.insert(
    0,
    str(
        ROOT
        / "src"
    ),
)


# =========================================================
# RUNNERS
# =========================================================

from genstress.simulation.fixedtime_runner import (
    run_fixedtime,
)

from genstress.simulation.maxpressure_runner import (
    run_maxpressure,
)

from genstress.simulation.coord_maxpressure_runner import (
    run_coord_maxpressure,
)


# =========================================================
# PATHS
# =========================================================

CONFIG_FILE = (
    ROOT
    / "configs"
    / "experiments"
    / "phase6i_independent_validation.json"
)


RUNS_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "experiments"
    / "phase6i_independent"
)


# =========================================================
# CONFIG
# =========================================================

def load_config():

    assert CONFIG_FILE.exists(), (
        f"Missing Phase 6I configuration: "
        f"{CONFIG_FILE}"
    )


    with CONFIG_FILE.open(
        encoding="utf-8"
    ) as file:

        config = json.load(
            file
        )


    assert (
        config["status"]
        == "FROZEN_BEFORE_EXECUTION"
    )


    assert (
        config[
            "retuning_after_execution"
        ]
        is False
    )


    return config


# =========================================================
# RUN C1
# =========================================================

def run_c1(
    *,
    seed,
    run_dir,
):

    run_fixedtime(
        root=ROOT,

        seed=seed,

        run_dir=run_dir,

        simulation_end_s=2400.0,

        step_length_s=0.5,
    )


# =========================================================
# RUN C2
# =========================================================

def run_c2(
    *,
    seed,
    run_dir,
    config,
):

    parameters = (
        config[
            "controllers"
        ][
            "C2"
        ]
    )


    run_maxpressure(
        root=ROOT,

        seed=seed,

        run_dir=run_dir,

        simulation_end_s=2400.0,

        step_length_s=0.5,

        decision_interval_s=
            float(
                parameters[
                    "decision_interval_s"
                ]
            ),

        min_green_s=
            float(
                parameters[
                    "min_green_s"
                ]
            ),

        max_green_s=
            float(
                parameters[
                    "max_green_s"
                ]
            ),
    )


# =========================================================
# RUN C3
# =========================================================

def run_c3(
    *,
    seed,
    run_dir,
    config,
):

    parameters = (
        config[
            "controllers"
        ][
            "C3"
        ]
    )


    run_coord_maxpressure(
        root=ROOT,

        seed=seed,

        coordination_weight=
            float(
                parameters[
                    "coordination_weight"
                ]
            ),

        run_dir=run_dir,

        simulation_end_s=2400.0,

        step_length_s=0.5,

        decision_interval_s=
            float(
                parameters[
                    "decision_interval_s"
                ]
            ),

        min_green_s=
            float(
                parameters[
                    "min_green_s"
                ]
            ),

        max_green_s=
            float(
                parameters[
                    "max_green_s"
                ]
            ),
    )


# =========================================================
# MAIN
# =========================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Run Phase 6I independent "
            "validation."
        )
    )


    parser.add_argument(
        "--controller",

        choices=[
            "C1",
            "C2",
            "C3",
            "all",
        ],

        default="all",

        help=(
            "Controller to run. "
            "Default: all."
        ),
    )


    parser.add_argument(
        "--seed",

        type=int,

        default=None,

        help=(
            "Run only one frozen Phase 6I "
            "seed. If omitted, all seeds "
            "are executed."
        ),
    )


    parser.add_argument(
        "--dry-run",

        action="store_true",

        help=(
            "Show the planned runs without "
            "starting SUMO."
        ),
    )


    args = parser.parse_args()


    # =====================================================
    # LOAD FROZEN PROTOCOL
    # =====================================================

    config = load_config()


    frozen_seeds = (
        config[
            "seeds"
        ]
    )


    # =====================================================
    # SELECT SEEDS
    # =====================================================

    if args.seed is None:

        seeds = frozen_seeds

    else:

        if (
            args.seed
            not in frozen_seeds
        ):

            raise ValueError(
                f"Seed {args.seed} is not "
                f"part of the frozen "
                f"Phase 6I protocol."
            )


        seeds = [
            args.seed
        ]


    # =====================================================
    # SELECT CONTROLLERS
    # =====================================================

    if (
        args.controller
        == "all"
    ):

        controllers = [
            "C1",
            "C2",
            "C3",
        ]

    else:

        controllers = [
            args.controller
        ]


    # =====================================================
    # PLAN
    # =====================================================

    planned_runs = [
        (
            controller,
            seed,
        )

        for controller
        in controllers

        for seed
        in seeds
    ]


    total_runs = len(
        planned_runs
    )


    print()
    print("=" * 78)
    print(
        "PHASE 6I - INDEPENDENT VALIDATION"
    )
    print("=" * 78)

    print(
        f"Protocol    : "
        f"{config['experiment']}"
    )

    print(
        f"Status      : "
        f"{config['status']}"
    )

    print(
        f"Controllers : "
        f"{', '.join(controllers)}"
    )

    print(
        f"Seeds       : "
        f"{len(seeds)}"
    )

    print(
        f"Total runs  : "
        f"{total_runs}"
    )


    # =====================================================
    # DRY RUN
    # =====================================================

    if args.dry_run:

        print()
        print(
            "DRY RUN - no simulations "
            "will be executed."
        )

        print()


        for index, (
            controller,
            seed,
        ) in enumerate(
            planned_runs,
            start=1,
        ):

            print(
                f"[{index:02d}/"
                f"{total_runs:02d}] "
                f"{controller} "
                f"seed={seed}"
            )


        return


    # =====================================================
    # EXECUTE
    # =====================================================

    for index, (
        controller,
        seed,
    ) in enumerate(
        planned_runs,
        start=1,
    ):

        print()
        print("=" * 78)

        print(
            f"[{index:02d}/"
            f"{total_runs:02d}] "
            f"{controller} "
            f"seed={seed}"
        )

        print("=" * 78)


        run_dir = (
            RUNS_DIR
            / controller
            / f"seed_{seed}"
        )


        if controller == "C1":

            run_c1(
                seed=seed,
                run_dir=run_dir,
            )


        elif controller == "C2":

            run_c2(
                seed=seed,
                run_dir=run_dir,
                config=config,
            )


        elif controller == "C3":

            run_c3(
                seed=seed,
                run_dir=run_dir,
                config=config,
            )


        else:

            raise RuntimeError(
                f"Unknown controller: "
                f"{controller}"
            )


    # =====================================================
    # DONE
    # =====================================================

    print()
    print("=" * 78)
    print(
        "PHASE 6I RUNS COMPLETED"
    )
    print("=" * 78)

    print(
        f"Completed runs: "
        f"{total_runs}"
    )

    print(
        f"Output root: "
        f"{RUNS_DIR}"
    )


if __name__ == "__main__":
    main()