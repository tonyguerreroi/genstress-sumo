from pathlib import Path
import json

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


INPUT_FILE = (
    ROOT
    / "results"
    / "phase6i_runs.csv"
)


PAIRED_OUTPUT = (
    ROOT
    / "results"
    / "phase6i_paired_runs.csv"
)


SUMMARY_OUTPUT = (
    ROOT
    / "results"
    / "phase6i_paired_comparison.json"
)


METRICS = [
    "mean_time_loss",
    "p95_time_loss",
    "mean_waiting",
    "p95_waiting",
    "mean_queue",
    "p95_queue",
    "max_queue",
]


# =========================================================
# BOOTSTRAP
# =========================================================

def bootstrap_ci(
    differences,
    *,
    repetitions=50000,
    seed=2026,
):

    differences = np.asarray(
        differences,
        dtype=float,
    )

    rng = np.random.default_rng(
        seed
    )


    indices = rng.integers(
        0,
        len(differences),
        size=(
            repetitions,
            len(differences),
        ),
    )


    samples = differences[
        indices
    ]


    bootstrap_means = (
        samples.mean(
            axis=1
        )
    )


    low, high = np.percentile(
        bootstrap_means,
        [
            2.5,
            97.5,
        ],
    )


    return (
        float(low),
        float(high),
    )


# =========================================================
# PAIRED COMPARISON
# =========================================================

def compare_pair(
    df,
    *,
    controller_a,
    controller_b,
):

    result = {}


    for metric in METRICS:

        column_a = (
            f"{metric}_{controller_a}"
        )

        column_b = (
            f"{metric}_{controller_b}"
        )


        a = df[
            column_a
        ].to_numpy(
            dtype=float
        )

        b = df[
            column_b
        ].to_numpy(
            dtype=float
        )


        # ---------------------------------------------
        # Definition:
        #
        # delta = B - A
        #
        # All metrics are minimized.
        #
        # delta < 0:
        # B is better.
        #
        # delta > 0:
        # A is better.
        # ---------------------------------------------

        delta = (
            b
            - a
        )


        percent_change = (
            100.0
            * delta
            / a
        )


        ci_low, ci_high = (
            bootstrap_ci(
                delta
            )
        )


        mean_delta = float(
            np.mean(
                delta
            )
        )


        std_delta = float(
            np.std(
                delta,
                ddof=1,
            )
        )


        if std_delta > 0:

            cohens_dz = (
                mean_delta
                / std_delta
            )

        else:

            cohens_dz = None


        b_wins = int(
            (
                delta < -1e-12
            ).sum()
        )


        a_wins = int(
            (
                delta > 1e-12
            ).sum()
        )


        ties = (
            len(delta)
            - a_wins
            - b_wins
        )


        result[
            metric
        ] = {

            "controller_a":
                controller_a,

            "controller_b":
                controller_b,

            "n_pairs":
                len(delta),

            "a_mean":
                float(
                    np.mean(
                        a
                    )
                ),

            "b_mean":
                float(
                    np.mean(
                        b
                    )
                ),

            "mean_delta_b_minus_a":
                mean_delta,

            "mean_percent_change":
                float(
                    np.mean(
                        percent_change
                    )
                ),

            "median_delta":
                float(
                    np.median(
                        delta
                    )
                ),

            "bootstrap_95_ci_delta":
                [
                    ci_low,
                    ci_high,
                ],

            "a_wins":
                a_wins,

            "b_wins":
                b_wins,

            "ties":
                ties,

            "cohens_dz":
                cohens_dz,
        }


    return result


# =========================================================
# PRINT
# =========================================================

def print_comparison(
    title,
    comparison,
    *,
    controller_a,
    controller_b,
):

    print()
    print("=" * 90)
    print(title)
    print("=" * 90)


    for metric in METRICS:

        values = comparison[
            metric
        ]


        print()
        print(metric)

        print("-" * 62)


        print(
            f"{controller_a:5s} mean      : "
            f"{values['a_mean']:.4f}"
        )


        print(
            f"{controller_b:5s} mean      : "
            f"{values['b_mean']:.4f}"
        )


        print(
            f"Delta {controller_b}-{controller_a}: "
            f"{values['mean_delta_b_minus_a']:.4f}"
        )


        print(
            f"Percent change : "
            f"{values['mean_percent_change']:.2f}%"
        )


        ci = (
            values[
                "bootstrap_95_ci_delta"
            ]
        )


        print(
            f"95% bootstrap CI: "
            f"[{ci[0]:.4f}, "
            f"{ci[1]:.4f}]"
        )


        print(
            f"{controller_b:5s} wins      : "
            f"{values['b_wins']}/"
            f"{values['n_pairs']}"
        )


        print(
            f"{controller_a:5s} wins      : "
            f"{values['a_wins']}/"
            f"{values['n_pairs']}"
        )


        print(
            f"Ties           : "
            f"{values['ties']}/"
            f"{values['n_pairs']}"
        )


        print(
            f"Cohen dz       : "
            f"{values['cohens_dz']}"
        )


# =========================================================
# MAIN
# =========================================================

def main():

    data = pd.read_csv(
        INPUT_FILE
    )


    # -----------------------------------------------------
    # Structural checks
    # -----------------------------------------------------

    assert len(
        data
    ) == 60


    assert set(
        data[
            "controller"
        ]
    ) == {
        "C1",
        "C2",
        "C3",
    }


    for controller in [
        "C1",
        "C2",
        "C3",
    ]:

        subset = data[
            data[
                "controller"
            ]
            == controller
        ]

        assert len(
            subset
        ) == 20

        assert subset[
            "seed"
        ].is_unique


    # -----------------------------------------------------
    # Convert to wide paired format
    # -----------------------------------------------------

    frames = []


    for controller in [
        "C1",
        "C2",
        "C3",
    ]:

        subset = data[
            data[
                "controller"
            ]
            == controller
        ][
            [
                "seed",
                *METRICS,
            ]
        ].copy()


        subset = subset.rename(
            columns={
                metric:
                    f"{metric}_{controller}"

                for metric
                in METRICS
            }
        )


        frames.append(
            subset
        )


    paired = frames[0]


    for frame in frames[1:]:

        paired = paired.merge(
            frame,
            on="seed",
            validate="one_to_one",
        )


    assert len(
        paired
    ) == 20


    assert paired[
        "seed"
    ].nunique() == 20


    # -----------------------------------------------------
    # Save paired dataset
    # -----------------------------------------------------

    PAIRED_OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    paired.to_csv(
        PAIRED_OUTPUT,
        index=False,
    )


    # =====================================================
    # COMPARISONS
    # =====================================================

    c1_vs_c2 = compare_pair(
        paired,

        controller_a="C1",
        controller_b="C2",
    )


    c2_vs_c3 = compare_pair(
        paired,

        controller_a="C2",
        controller_b="C3",
    )


    c1_vs_c3 = compare_pair(
        paired,

        controller_a="C1",
        controller_b="C3",
    )


    result = {

        "experiment":
            "PHASE6I_INDEPENDENT_VALIDATION",

        "evaluation_type":
            "independent_paired_seed_evaluation",

        "n_seeds":
            20,

        "primary_endpoint":
            "mean_time_loss",

        "delta_definition":
            (
                "controller_b - controller_a; "
                "negative values indicate "
                "controller_b performs better."
            ),

        "comparisons": {

            "C1_vs_C2":
                c1_vs_c2,

            "C2_vs_C3":
                c2_vs_c3,

            "C1_vs_C3":
                c1_vs_c3,
        },
    }


    with SUMMARY_OUTPUT.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            result,
            file,
            indent=4,
        )


    # =====================================================
    # CONSOLE
    # =====================================================

    print()
    print("=" * 90)
    print(
        "PHASE 6I - INDEPENDENT "
        "PAIRED COMPARISON"
    )
    print("=" * 90)

    print(
        "Independent seeds: 20"
    )

    print(
        "Primary endpoint: "
        "mean_time_loss"
    )


    print_comparison(
        "C1 FIXED-TIME vs C2 MAXPRESSURE",
        c1_vs_c2,

        controller_a="C1",
        controller_b="C2",
    )


    print_comparison(
        "C2 MAXPRESSURE vs C3 COORD-MAXPRESSURE",
        c2_vs_c3,

        controller_a="C2",
        controller_b="C3",
    )


    print_comparison(
        "C1 FIXED-TIME vs C3 COORD-MAXPRESSURE",
        c1_vs_c3,

        controller_a="C1",
        controller_b="C3",
    )


    print()
    print(
        f"Paired runs : "
        f"{PAIRED_OUTPUT}"
    )

    print(
        f"Summary     : "
        f"{SUMMARY_OUTPUT}"
    )


if __name__ == "__main__":
    main()