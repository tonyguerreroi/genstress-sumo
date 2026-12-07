from pathlib import Path
import argparse

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--seed",
        type=int,
        required=True,
    )

    args = parser.parse_args()


    file = (
        ROOT
        / "networks"
        / "N1_corridor6"
        / "experiments"
        / "c2_maxpressure"
        / "holdout"
        / f"seed_{args.seed}"
        / "decisions.csv"
    )


    df = pd.read_csv(
        file
    )


    switched = df[
        df["switched"] == True
    ].copy()


    print()
    print("=" * 70)
    print(
        f"C2 DECISION AUDIT - seed {args.seed}"
    )
    print("=" * 70)


    print(
        f"Total decisions : {len(df)}"
    )

    print(
        f"Switches        : {len(switched)}"
    )


    if len(switched):

        minimum_switch_green = (
            switched[
                "green_elapsed_s"
            ].min()
        )

    else:

        minimum_switch_green = None


    maximum_observed_green = (
        df[
            "green_elapsed_s"
        ].max()
    )


    print(
        f"Minimum green at switch : "
        f"{minimum_switch_green}"
    )

    print(
        f"Maximum green observed  : "
        f"{maximum_observed_green}"
    )


    # Minimum-green invariant

    if len(switched):

        assert (
            minimum_switch_green
            >= 10.0 - 1e-9
        )


    # Max-green invariant.
    # Decisions happen every 5 seconds,
    # so the largest decision point should be 60.

    assert (
        maximum_observed_green
        <= 60.0 + 1e-9
    )


    # No decision outside the two legal actions

    assert set(
        df["current_action"]
        .unique()
    ).issubset(
        {"EW", "NS"}
    )

    assert set(
        df["desired_action"]
        .unique()
    ).issubset(
        {"EW", "NS"}
    )


    print()
    print(
        "Controller timing invariants: PASS"
    )


if __name__ == "__main__":
    main()