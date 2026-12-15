from pathlib import Path

import argparse
import sys


ROOT = Path(__file__).resolve().parents[1]


SRC = (
    ROOT
    / "src"
)


if str(
    SRC
) not in sys.path:

    sys.path.insert(
        0,
        str(
            SRC
        ),
    )


from genstress.composition.composer import (
    GenStressComposer,
)


# =========================================================
# MAIN
# =========================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Generate a multidimensional "
            "GenStress v1 scenario."
        )
    )

    parser.add_argument(
        "--scenario",
        required=True,
        help=(
            "Canonical GenStress scenario ID, "
            "for example "
            "D2_AE1_TR1_C2_P3."
        ),
    )

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help=(
            "Replace an existing composed "
            "scenario."
        ),
    )

    args = parser.parse_args()

    composer = GenStressComposer(
        project_root=
            ROOT
    )

    result = composer.compose(
        args.scenario,
        overwrite=
            args.overwrite,
    )

    print()
    print("=" * 90)
    print(
        "GENSTRESS MULTIDIMENSIONAL COMPOSITION"
    )
    print("=" * 90)

    print()
    print(
        f"Scenario : "
        f"{result.scenario_id}"
    )

    print(
        f"Stage    : "
        f"{result.current_stage}"
    )

    print(
        f"Trace    : "
        f"{result.trace_length}"
    )

    print()
    print(
        f"Demand   : "
        f"{result.demand_file}"
    )

    print(
        f"Capacity : "
        f"{result.capacity_file}"
    )

    print(
        f"Manifest : "
        f"{result.manifest_file}"
    )

    print()
    print(
        f"Demand SHA256   : "
        f"{result.demand_sha256}"
    )

    print(
        f"Capacity SHA256 : "
        f"{result.capacity_sha256}"
    )

    print(
        f"Network SHA256  : "
        f"{result.network_sha256}"
    )

    print()
    print(
        "COMPOSITION COMPLETE."
    )


if __name__ == "__main__":

    main()