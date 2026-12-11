from pathlib import Path
import argparse
import sys

import yaml


ROOT = Path(__file__).resolve().parents[1]


sys.path.insert(
    0,
    str(
        ROOT
        / "src"
    ),
)


from genstress.stress.demand import (
    generate_demand_stress,
)


SPEC_FILE = (
    ROOT
    / "configs"
    / "genstress"
    / "genstress_v1.yaml"
)


BASELINE_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_od0.rou.xml"
)


OUTPUT_ROOT = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "genstress_v1"
    / "demand"
)


def load_levels():

    with SPEC_FILE.open(
        encoding="utf-8"
    ) as file:

        spec = yaml.safe_load(
            file
        )


    demand = (
        spec[
            "genstress"
        ][
            "stress_dimensions"
        ][
            "demand"
        ]
    )


    base = float(
        demand[
            "multiplier"
        ][
            "base"
        ]
    )


    amplitude = float(
        demand[
            "multiplier"
        ][
            "amplitude"
        ]
    )


    levels = {}


    for (
        level,
        stress_value,
    ) in demand[
        "levels"
    ].items():

        multiplier = (
            base
            + amplitude
            * float(
                stress_value
            )
        )


        levels[
            level
        ] = multiplier


    return levels


def main():

    levels = load_levels()


    parser = argparse.ArgumentParser()


    parser.add_argument(
        "--level",
        choices=[
            *levels.keys(),
            "all",
        ],
        default="all",
    )


    args = parser.parse_args()


    if args.level == "all":

        selected = levels

    else:

        selected = {
            args.level:
                levels[
                    args.level
                ]
        }


    print()
    print("=" * 75)
    print(
        "GENSTRESS DEMAND GENERATION"
    )
    print("=" * 75)


    for level, multiplier in (
        selected.items()
    ):

        output_dir = (
            OUTPUT_ROOT
            / level
        )


        output_file = (
            output_dir
            / f"demand_{level.lower()}.rou.xml"
        )


        manifest_file = (
            output_dir
            / "manifest.json"
        )


        result = (
            generate_demand_stress(
                baseline_file=
                    BASELINE_FILE,

                output_file=
                    output_file,

                manifest_file=
                    manifest_file,

                level=
                    level,

                multiplier=
                    multiplier,
            )
        )


        print()
        print(
            f"{level}"
        )

        print(
            f"Multiplier : "
            f"{multiplier:.2f}"
        )

        print(
            f"Vehicles   : "
            f"{result['generated_count']}"
        )

        print(
            f"Mode       : "
            f"{result['mode']}"
        )


    print()
    print("=" * 75)
    print(
        "GENSTRESS DEMAND GENERATION COMPLETE"
    )
    print("=" * 75)


if __name__ == "__main__":
    main()