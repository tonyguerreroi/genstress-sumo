from pathlib import Path
import json

import numpy as np
import pandas as pd


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]


C1_FILE = (
    ROOT
    / "results"
    / "fixedtime_offset_runs.csv"
)


C2_FILE = (
    ROOT
    / "results"
    / "c2_persistence_runs.csv"
)


CMP4_FILE = (
    ROOT
    / "results"
    / "coord_maxpressure_runs.csv"
)


OUTPUT_PAIRS = (
    ROOT
    / "results"
    / "development_controller_comparison_pairs.csv"
)


OUTPUT_SUMMARY = (
    ROOT
    / "results"
    / "development_controller_comparison_summary.json"
)


# =========================================================
# EXPERIMENT DESIGN
# =========================================================

SEEDS = [
    17,
    29,
    43,
    71,
    97,
]


METRICS = [
    "mean_time_loss",
    "p95_time_loss",
    "mean_waiting",
    "p95_waiting",
]


# =========================================================
# BOOTSTRAP
# =========================================================

def bootstrap_ci(
    differences,
    *,
    repetitions=20000,
    seed=2026,
):

    differences = np.asarray(
        differences,
        dtype=float,
    )


    rng = np.random.default_rng(
        seed
    )


    bootstrap_means = np.empty(
        repetitions
    )


    for i in range(
        repetitions
    ):

        sample = rng.choice(
            differences,
            size=len(differences),
            replace=True,
        )

        bootstrap_means[i] = (
            np.mean(sample)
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
    """
    delta = B - A

    For all metrics used here:
    delta < 0 means B is better.
    delta > 0 means B is worse.
    """

    result = {}


    for metric in METRICS:

        a = df[
            f"{metric}_{controller_a}"
        ].to_numpy(
            dtype=float
        )

        b = df[
            f"{metric}_{controller_b}"
        ].to_numpy(
            dtype=float
        )


        delta = b - a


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
                delta < 0
            ).sum()
        )

        a_wins = int(
            (
                delta > 0
            ).sum()
        )

        ties = int(
            (
                np.isclose(
                    delta,
                    0.0,
                )
            ).sum()
        )


        result[
            metric
        ] = {

            "controller_a":
                controller_a,

            "controller_b":
                controller_b,

            "a_mean":
                float(
                    np.mean(a)
                ),

            "b_mean":
                float(
                    np.mean(b)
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
    n_pairs,
):

    print()
    print("=" * 88)
    print(title)
    print("=" * 88)


    for metric in METRICS:

        values = comparison[
            metric
        ]


        print()
        print(metric)
        print("-" * 60)


        print(
            f"{controller_a:8s} mean : "
            f"{values['a_mean']:.3f}"
        )


        print(
            f"{controller_b:8s} mean : "
            f"{values['b_mean']:.3f}"
        )


        print(
            f"Delta {controller_b}-{controller_a}: "
            f"{values['mean_delta_b_minus_a']:.3f}"
        )


        print(
            f"Percent change  : "
            f"{values['mean_percent_change']:.2f}%"
        )


        ci = (
            values[
                "bootstrap_95_ci_delta"
            ]
        )


        print(
            "95% bootstrap CI: "
            f"[{ci[0]:.3f}, "
            f"{ci[1]:.3f}]"
        )


        print(
            f"{controller_b:8s} wins : "
            f"{values['b_wins']}/"
            f"{n_pairs}"
        )


        print(
            f"{controller_a:8s} wins : "
            f"{values['a_wins']}/"
            f"{n_pairs}"
        )


        print(
            f"Ties            : "
            f"{values['ties']}/"
            f"{n_pairs}"
        )


        print(
            f"Cohen dz        : "
            f"{values['cohens_dz']}"
        )


# =========================================================
# MAIN
# =========================================================

def main():

    # -----------------------------------------------------
    # C1
    # -----------------------------------------------------

    c1 = pd.read_csv(
        C1_FILE
    )


    c1 = c1[
        c1[
            "strategy"
        ]
        == "ALT_A"
    ].copy()


    # -----------------------------------------------------
    # C2
    # -----------------------------------------------------

    c2 = pd.read_csv(
        C2_FILE
    )


    c2 = c2[
        c2[
            "candidate"
        ]
        == "MP10"
    ].copy()


    # -----------------------------------------------------
    # CMP4
    # -----------------------------------------------------

    cmp4 = pd.read_csv(
        CMP4_FILE
    )


    cmp4 = cmp4[
        cmp4[
            "candidate"
        ]
        == "CMP4"
    ].copy()


    # -----------------------------------------------------
    # Strict checks
    # -----------------------------------------------------

    expected_seeds = set(
        SEEDS
    )


    for name, frame in [
        (
            "C1",
            c1,
        ),
        (
            "C2",
            c2,
        ),
        (
            "CMP4",
            cmp4,
        ),
    ]:

        assert len(frame) == 5, (
            f"{name}: expected 5 runs, "
            f"found {len(frame)}"
        )

        assert frame[
            "seed"
        ].is_unique, (
            f"{name}: duplicate seeds"
        )

        assert set(
            frame[
                "seed"
            ]
        ) == expected_seeds, (
            f"{name}: seed mismatch"
        )


    # -----------------------------------------------------
    # Keep only relevant columns
    # -----------------------------------------------------

    columns = [
        "seed",
        *METRICS,
    ]


    c1 = (
        c1[
            columns
        ]
        .rename(
            columns={
                metric:
                    f"{metric}_C1"

                for metric
                in METRICS
            }
        )
    )


    c2 = (
        c2[
            columns
        ]
        .rename(
            columns={
                metric:
                    f"{metric}_C2"

                for metric
                in METRICS
            }
        )
    )


    cmp4 = (
        cmp4[
            columns
        ]
        .rename(
            columns={
                metric:
                    f"{metric}_CMP4"

                for metric
                in METRICS
            }
        )
    )


    # -----------------------------------------------------
    # Strict one-to-one merge
    # -----------------------------------------------------

    merged = c1.merge(
        c2,
        on="seed",
        validate="one_to_one",
    )


    merged = merged.merge(
        cmp4,
        on="seed",
        validate="one_to_one",
    )


    n_pairs = len(
        merged
    )


    assert n_pairs == 5


    assert set(
        merged[
            "seed"
        ]
    ) == expected_seeds


    # -----------------------------------------------------
    # Save paired dataset
    # -----------------------------------------------------

    OUTPUT_PAIRS.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    merged.to_csv(
        OUTPUT_PAIRS,
        index=False,
    )


    # =====================================================
    # THREE COMPARISONS
    # =====================================================

    c1_vs_c2 = compare_pair(
        merged,
        controller_a="C1",
        controller_b="C2",
    )


    c2_vs_cmp4 = compare_pair(
        merged,
        controller_a="C2",
        controller_b="CMP4",
    )


    c1_vs_cmp4 = compare_pair(
        merged,
        controller_a="C1",
        controller_b="CMP4",
    )


    # -----------------------------------------------------
    # Save JSON
    # -----------------------------------------------------

    result = {
        "experiment":
            "DEVELOPMENT_CONTROLLER_COMPARISON",

        "warning":
            (
                "Development-seed comparison only. "
                "Not an independent final evaluation."
            ),

        "seeds":
            SEEDS,

        "n_pairs":
            n_pairs,

        "delta_definition":
            (
                "controller_b - controller_a; "
                "negative values indicate that "
                "controller_b is better."
            ),

        "comparisons": {
            "C1_vs_C2":
                c1_vs_c2,

            "C2_vs_CMP4":
                c2_vs_cmp4,

            "C1_vs_CMP4":
                c1_vs_cmp4,
        },
    }


    with OUTPUT_SUMMARY.open(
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
    print("=" * 88)
    print(
        "DEVELOPMENT CONTROLLER COMPARISON"
    )
    print("=" * 88)

    print(
        "WARNING: DEVELOPMENT SEEDS ONLY"
    )

    print(
        f"Paired seeds: {n_pairs}"
    )


    print_comparison(
        "C1 FIXED-TIME vs C2 MAXPRESSURE",
        c1_vs_c2,
        controller_a="C1",
        controller_b="C2",
        n_pairs=n_pairs,
    )


    print_comparison(
        "C2 MAXPRESSURE vs CMP4 CA-MP",
        c2_vs_cmp4,
        controller_a="C2",
        controller_b="CMP4",
        n_pairs=n_pairs,
    )


    print_comparison(
        "C1 FIXED-TIME vs CMP4 CA-MP",
        c1_vs_cmp4,
        controller_a="C1",
        controller_b="CMP4",
        n_pairs=n_pairs,
    )


    print()
    print(
        f"Paired data: "
        f"{OUTPUT_PAIRS}"
    )

    print(
        f"Summary    : "
        f"{OUTPUT_SUMMARY}"
    )


if __name__ == "__main__":
    main()