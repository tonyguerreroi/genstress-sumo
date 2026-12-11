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


from genstress.stress.pulse import (
    generate_pulse_stress,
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
    / "pulse"
)


def load_config():

    with SPEC_FILE.open(
        encoding="utf-8"
    ) as file:

        spec = yaml.safe_load(
            file
        )


    return (
        spec[
            "genstress"
        ][
            "stress_dimensions"
        ][
            "pulse"
        ]
    )


def main():

    pulse = load_config()


    levels = pulse[
        "levels"
    ]


    pulse_begin_s = float(
        pulse[
            "pulse_window"
        ][
            "begin_s"
        ]
    )


    pulse_end_s = float(
        pulse[
            "pulse_window"
        ][
            "end_s"
        ]
    )


    source_begin_s = float(
        pulse[
            "source_window"
        ][
            "begin_s"
        ]
    )


    source_end_s = float(
        pulse[
            "source_window"
        ][
            "end_s"
        ]
    )


    max_shift_fraction = float(
        pulse[
            "max_shift_fraction"
        ]
    )


    depart_quantum_s = float(
        pulse[
            "depart_quantum_s"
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
        "GENSTRESS PULSE GENERATION"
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
                f"demand_"
                f"{level.lower()}"
                f".rou.xml"
            )
        )


        manifest_file = (
            output_dir
            / "manifest.json"
        )


        result = generate_pulse_stress(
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

            max_shift_fraction=
                max_shift_fraction,

            pulse_begin_s=
                pulse_begin_s,

            pulse_end_s=
                pulse_end_s,

            source_begin_s=
                source_begin_s,

            source_end_s=
                source_end_s,

            depart_quantum_s=
                depart_quantum_s,
        )


        print()
        print(level)

        print(
            f"Stress value : "
            f"{result['stress_value']:.2f}"
        )

        print(
            f"Vehicles     : "
            f"{result['generated_count']}"
        )

        print(
            f"Moved        : "
            f"{result['moved_count']}"
        )

        print(
            f"Pulse count  : "
            f"{result['pulse_window']['generated_count']}"
        )

        print(
            f"Pulse factor : "
            f"{result['pulse_window']['pulse_factor']:.2f}"
        )

        print(
            f"Source count : "
            f"{result['source_window']['generated_count']}"
        )

        print(
            f"Routes       : "
            f"{result['generated_route_groups']}"
        )


    print()
    print("=" * 82)
    print(
        "GENSTRESS PULSE GENERATION COMPLETE"
    )
    print("=" * 82)


if __name__ == "__main__":
    main()