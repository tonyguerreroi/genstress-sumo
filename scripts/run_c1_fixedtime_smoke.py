from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]


sys.path.insert(
    0,
    str(
        ROOT
        / "src"
    ),
)


from genstress.simulation.fixedtime_runner import (
    run_fixedtime,
)


def main():

    run_dir = (
        ROOT
        / "networks"
        / "N1_corridor6"
        / "experiments"
        / "phase6i_smoke"
        / "C1"
        / "seed_17"
    )


    run_fixedtime(
        root=ROOT,

        seed=17,

        run_dir=run_dir,

        simulation_end_s=2400.0,

        step_length_s=0.5,
    )


if __name__ == "__main__":
    main()