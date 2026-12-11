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


from genstress.stress.turning import (
    generate_turning_stress,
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
    / "turning"
)


def load_config():

    with SPEC_FILE.open(
        encoding="utf-8"
    ) as file:

        spec = yaml.safe_load(
            file
        )


    turning = (
        spec[
            "genstress"
        ][
            "stress_dimensions"
        ][
            "turning"
        ]
    )


    return (
        turning[
            "levels"
        ],
        float(
            turning[
                "max_transfer_fraction"
            ]
        ),
    )


def main():

    (
        levels,
        max_transfer_fraction,
    ) = load_config()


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
    print("=" * 78)
    print(
        "GENSTRESS TURNING GENERATION"
    )
    print("=" * 78)


    for (
        level,
        parameters,
    ) in selected.items():

        output_dir = (
            OUTPUT_ROOT
            / level
        )


        output_file = (
            output_dir
            / (
                f"demand_"
                f"{level.lower()}"
                f".rou.xml"
            )
        )


        manifest_file = (
            output_dir
            / "manifest.json"
        )


        result = (
            generate_turning_stress(
                baseline_file=
                    BASELINE_FILE,

                output_file=
                    output_file,

                manifest_file=
                    manifest_file,

                level=
                    level,

                stress_value=
                    float(
                        parameters[
                            "stress_value"
                        ]
                    ),

                target=
                    parameters[
                        "target"
                    ],

                max_transfer_fraction=
                    max_transfer_fraction,
            )
        )


        print()
        print(level)

        print(
            f"Target       : "
            f"{result['target']}"
        )

        print(
            f"Stress value : "
            f"{result['stress_value']:.2f}"
        )

        print(
            f"Vehicles     : "
            f"{result['generated_count']}"
        )

        print(
            f"Transferred  : "
            f"{result['total_transferred']}"
        )


    print()
    print("=" * 78)
    print(
        "GENSTRESS TURNING GENERATION COMPLETE"
    )
    print("=" * 78)


if __name__ == "__main__":
    main()