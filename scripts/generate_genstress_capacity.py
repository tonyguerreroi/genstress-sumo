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


from genstress.stress.capacity import (
    generate_capacity_stress,
)


SPEC_FILE = (
    ROOT
    / "configs"
    / "genstress"
    / "genstress_v1.yaml"
)


NET_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "N1.net.xml"
)


OUTPUT_ROOT = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "genstress_v1"
    / "capacity"
)


def load_config():

    with SPEC_FILE.open(
        encoding="utf-8"
    ) as file:

        spec = yaml.safe_load(
            file
        )


    capacity = (
        spec[
            "genstress"
        ][
            "stress_dimensions"
        ][
            "capacity"
        ]
    )


    return capacity


def main():

    capacity = load_config()


    levels = capacity[
        "levels"
    ]


    target_lanes = capacity[
        "target_lanes"
    ]


    begin_s = float(
        capacity[
            "event"
        ][
            "begin_s"
        ]
    )


    end_s = float(
        capacity[
            "event"
        ][
            "end_s"
        ]
    )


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
    print("=" * 82)
    print(
        "GENSTRESS CAPACITY GENERATION"
    )
    print("=" * 82)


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
                f"capacity_"
                f"{level.lower()}"
                f".add.xml"
            )
        )


        manifest_file = (
            output_dir
            / "manifest.json"
        )


        result = (
            generate_capacity_stress(
                net_file=
                    NET_FILE,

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

                speed_factor=
                    float(
                        parameters[
                            "speed_factor"
                        ]
                    ),

                target_lanes=
                    target_lanes,

                begin_s=
                    begin_s,

                end_s=
                    end_s,
            )
        )


        print()
        print(level)

        print(
            f"Active        : "
            f"{result['active']}"
        )

        print(
            f"Stress value  : "
            f"{result['stress_value']:.2f}"
        )

        print(
            f"Speed factor  : "
            f"{result['speed_factor']:.2f}"
        )

        print(
            f"Baseline      : "
            f"{result['baseline_speed_mps']:.3f} m/s "
            f"({result['baseline_speed_kmh']:.1f} km/h)"
        )

        print(
            f"Stressed      : "
            f"{result['stressed_speed_mps']:.3f} m/s "
            f"({result['stressed_speed_kmh']:.1f} km/h)"
        )

        print(
            f"Window        : "
            f"{result['begin_s']:.0f}"
            f"-"
            f"{result['end_s']:.0f} s"
        )

        print(
            f"Target lanes  : "
            f"{result['target_lane_count']}"
        )


    print()
    print("=" * 82)
    print(
        "GENSTRESS CAPACITY GENERATION COMPLETE"
    )
    print("=" * 82)


if __name__ == "__main__":
    main()