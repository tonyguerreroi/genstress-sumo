from pathlib import Path
import json

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]


C1_FILE = (
    ROOT
    / "results"
    / "fixedtime_holdout_runs.csv"
)


C2_FILE = (
    ROOT
    / "results"
    / "c2_maxpressure_holdout_runs.csv"
)


OUTPUT_CSV = (
    ROOT
    / "results"
    / "c1_vs_c2_paired.csv"
)


OUTPUT_JSON = (
    ROOT
    / "results"
    / "c1_vs_c2_paired_summary.json"
)


METRICS = [
    "mean_time_loss",
    "p95_time_loss",
    "mean_waiting",
    "p95_waiting",
]


def bootstrap_ci(
    differences,
    *,
    repetitions=10000,
    seed=2026,
):

    differences = np.asarray(
        differences,
        dtype=float,
    )

    rng = np.random.default_rng(
        seed
    )

    means = np.empty(
        repetitions
    )


    for i in range(repetitions):

        sample = rng.choice(
            differences,
            size=len(differences),
            replace=True,
        )

        means[i] = np.mean(
            sample
        )


    low, high = np.percentile(
        means,
        [2.5, 97.5],
    )

    return (
        float(low),
        float(high),
    )


def main():

    c1 = pd.read_csv(
        C1_FILE
    )

    c2 = pd.read_csv(
        C2_FILE
    )


    # =========================================================
    # KEEP ONLY THE FROZEN C1 CONTROLLER
    # =========================================================

    c1 = c1[
        c1["strategy"] == "ALT_A"
    ].copy()


    # =========================================================
    # SANITY CHECKS BEFORE PAIRING
    # =========================================================

    assert len(c1) == 10, (
        f"Expected 10 C1 ALT_A runs, "
        f"found {len(c1)}"
    )

    assert len(c2) == 10, (
        f"Expected 10 C2 runs, "
        f"found {len(c2)}"
    )

    assert c1["seed"].is_unique, (
        "C1 seeds are not unique"
    )

    assert c2["seed"].is_unique, (
        "C2 seeds are not unique"
    )


    # =========================================================
    # STRICT ONE-TO-ONE PAIRED MERGE
    # =========================================================

    merged = c1.merge(
        c2,
        on="seed",
        suffixes=(
            "_c1",
            "_c2",
        ),
        validate="one_to_one",
    )


    assert len(merged) == 10, (
        f"Expected exactly 10 paired runs, "
        f"found {len(merged)}"
    )

    n_pairs = len(merged)

    expected_seeds = {
        11,
        13,
        19,
        23,
        31,
        37,
        41,
        53,
        59,
        61,
    }


    assert set(
        merged["seed"]
    ) == expected_seeds


    summary = {}


    for metric in METRICS:

        c1_column = (
            f"{metric}_c1"
        )

        c2_column = (
            f"{metric}_c2"
        )


        delta_column = (
            f"delta_{metric}"
        )

        pct_column = (
            f"pct_{metric}"
        )


        # Convention:
        #
        # delta > 0:
        # C2 is worse because all metrics
        # here are minimized.

        merged[
            delta_column
        ] = (
            merged[c2_column]
            - merged[c1_column]
        )


        merged[
            pct_column
        ] = (
            100.0
            * merged[delta_column]
            / merged[c1_column]
        )


        differences = (
            merged[
                delta_column
            ]
            .to_numpy()
        )


        ci_low, ci_high = (
            bootstrap_ci(
                differences
            )
        )


        c2_wins = int(
            (
                differences < 0
            ).sum()
        )

        ties = int(
            (
                differences == 0
            ).sum()
        )

        c1_wins = int(
            (
                differences > 0
            ).sum()
        )


        std = float(
            np.std(
                differences,
                ddof=1,
            )
        )


        mean_delta = float(
            np.mean(
                differences
            )
        )


        if std > 0:

            cohens_dz = (
                mean_delta
                / std
            )

        else:

            cohens_dz = None


        summary[
            metric
        ] = {

            "c1_mean":
                float(
                    merged[
                        c1_column
                    ].mean()
                ),

            "c2_mean":
                float(
                    merged[
                        c2_column
                    ].mean()
                ),

            "mean_delta_c2_minus_c1":
                mean_delta,

            "mean_percent_change":
                float(
                    merged[
                        pct_column
                    ].mean()
                ),

            "median_delta":
                float(
                    np.median(
                        differences
                    )
                ),

            "bootstrap_95_ci_delta":
                [
                    ci_low,
                    ci_high,
                ],

            "c2_wins":
                c2_wins,

            "c1_wins":
                c1_wins,

            "ties":
                ties,

            "cohens_dz":
                cohens_dz,
        }


    OUTPUT_CSV.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    merged.to_csv(
        OUTPUT_CSV,
        index=False,
    )


    result = {
        "comparison":
            "C1_FIXEDTIME_v1_vs_C2_MAXPRESSURE_v1",

        "design":
            "paired_by_seed",

        "seeds":
            sorted(
                expected_seeds
            ),

        "delta_definition":
            "C2 - C1; positive means C2 is worse",

        "metrics":
            summary,
    }


    with OUTPUT_JSON.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            result,
            file,
            indent=4,
        )


    print()
    print("=" * 90)
    print(
        "C1 FIXED-TIME vs C2 MAXPRESSURE"
    )
    print(
        "PAIRED HOLDOUT COMPARISON"
    )
    print("=" * 90)


    for metric in METRICS:

        values = summary[
            metric
        ]

        print()
        print(metric)
        print("-" * 60)

        print(
            f"C1 mean       : "
            f"{values['c1_mean']:.3f}"
        )

        print(
            f"C2 mean       : "
            f"{values['c2_mean']:.3f}"
        )

        print(
            f"Delta C2-C1   : "
            f"{values['mean_delta_c2_minus_c1']:.3f}"
        )

        print(
            f"Percent change: "
            f"{values['mean_percent_change']:.2f}%"
        )

        print(
            "95% bootstrap CI: "
            f"["
            f"{values['bootstrap_95_ci_delta'][0]:.3f}, "
            f"{values['bootstrap_95_ci_delta'][1]:.3f}"
            f"]"
        )

        print(
            f"C2 wins       : "
            f"{values['c2_wins']}/{n_pairs}"
        )

        print(
            f"C1 wins       : "
            f"{values['c1_wins']}/{n_pairs}"
        )

        print(
            f"Ties          : "
            f"{values['ties']}/{n_pairs}"
        )
        print(
            f"Cohen dz      : "
            f"{values['cohens_dz']}"
        )


    print()
    print(
        f"Paired data: {OUTPUT_CSV}"
    )

    print(
        f"Summary    : {OUTPUT_JSON}"
    )


if __name__ == "__main__":
    main()