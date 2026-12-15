from pathlib import Path

import argparse
import sys


ROOT = Path(__file__).resolve().parents[1]

SRC = ROOT / "src"

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


from genstress.composition.composer import (
    GenStressComposer,
)

from genstress.composition.provenance import (
    ProvenanceError,
)


# =========================================================
# MAIN
# =========================================================

def main():

    parser = argparse.ArgumentParser(
        description=(
            "Generate a multidimensional "
            "GenStress v1 scenario."
        ),
    )

    # -----------------------------------------------------
    # Scenario ID
    # -----------------------------------------------------

    parser.add_argument(
        "--scenario",
        required=True,
        help=(
            "Canonical GenStress scenario ID, "
            "for example D2_AE1_TR1_C2_P3."
        ),
    )

    # -----------------------------------------------------
    # Overwrite
    # -----------------------------------------------------

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help=(
            "Replace an existing composed scenario."
        ),
    )

    # -----------------------------------------------------
    # Strict Git provenance
    # -----------------------------------------------------

    parser.add_argument(
        "--require-clean-git",
        dest="require_clean_git",
        action="store_true",
        default=False,
        help=(
            "Require a clean Git repository "
            "and verifiable code provenance."
        ),
    )

    # =====================================================
    # PARSE ARGUMENTS
    #
    # All arguments must be registered before this point.
    # =====================================================

    args = parser.parse_args()

    # =====================================================
    # COMPOSER
    # =====================================================

    composer = GenStressComposer(
        project_root=ROOT,
    )

    # =====================================================
    # GENERATE SCENARIO
    # =====================================================

    try:

        result = composer.compose(
            args.scenario,
            overwrite=args.overwrite,
            require_clean_git=args.require_clean_git,
        )

    except ProvenanceError as exc:

        print()
        print("=" * 90)
        print("GENSTRESS PROVENANCE VALIDATION")
        print("=" * 90)
        print()
        print("STATUS: REJECTED")
        print()
        print(str(exc))
        print()
        print("=" * 90)

        return 1

    # =====================================================
    # GENERATION REPORT
    # =====================================================

    print()
    print("=" * 90)
    print("GENSTRESS MULTIDIMENSIONAL COMPOSITION")
    print("=" * 90)

    print()
    print(f"Scenario : {result.scenario_id}")
    print(f"Stage    : {result.current_stage}")
    print(f"Trace    : {result.trace_length}")

    print()
    print(f"Demand   : {result.demand_file}")
    print(f"Capacity : {result.capacity_file}")
    print(f"Manifest : {result.manifest_file}")

    print()
    print(f"Demand SHA256   : {result.demand_sha256}")
    print(f"Capacity SHA256 : {result.capacity_sha256}")
    print(f"Network SHA256  : {result.network_sha256}")

    print()
    print(
        f"Strict Git provenance: "
        f"{args.require_clean_git}"
    )

    print()
    print("COMPOSITION COMPLETE.")

    return 0


if __name__ == "__main__":

    raise SystemExit(main())