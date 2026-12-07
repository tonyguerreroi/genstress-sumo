from pathlib import Path
import json

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

RUNS_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "experiments"
    / "c2_maxpressure"
    / "holdout"
)

PERFORMANCE_FILE = (
    ROOT
    / "results"
    / "c2_maxpressure_holdout_runs.csv"
)

RUN_OUTPUT = (
    ROOT
    / "results"
    / "c2_decision_diagnostics_runs.csv"
)

JUNCTION_OUTPUT = (
    ROOT
    / "results"
    / "c2_decision_diagnostics_junctions.csv"
)

SUMMARY_OUTPUT = (
    ROOT
    / "results"
    / "c2_decision_diagnostics_summary.json"
)


SEEDS = [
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
]


SIMULATION_END_S = 2400.0
NUMBER_OF_TLS = 6

YELLOW_S = 3.0
ALL_RED_S = 1.0

TRANSITION_S = (
    YELLOW_S
    + ALL_RED_S
)

MIN_GREEN_S = 10.0
MAX_GREEN_S = 60.0


# =========================================================
# C1 REFERENCE
# =========================================================

C1_CYCLE_S = 58.0

C1_TRANSITION_TIME_PER_CYCLE_S = (
    2 * TRANSITION_S
)

C1_TRANSITION_FRACTION = (
    C1_TRANSITION_TIME_PER_CYCLE_S
    / C1_CYCLE_S
)

C1_SWITCHES_PER_TLS_HOUR = (
    2
    * 3600.0
    / C1_CYCLE_S
)


def percentile(values, p):

    if len(values) == 0:
        return float("nan")

    return float(
        np.percentile(
            values,
            p,
        )
    )


def pressure_margin(row):
    """
    Positive value means that the alternative phase
    had greater pressure than the current phase.
    """

    if row["current_action"] == "EW":

        return (
            row["pressure_ns"]
            - row["pressure_ew"]
        )

    return (
        row["pressure_ew"]
        - row["pressure_ns"]
    )


def switched_mask(df):

    return (
        df["switched"]
        .astype(str)
        .str.lower()
        .isin(
            [
                "true",
                "1",
            ]
        )
    )


def main():

    run_rows = []
    junction_rows = []


    # =====================================================
    # ANALYZE EACH SEED
    # =====================================================

    for seed in SEEDS:

        decision_file = (
            RUNS_DIR
            / f"seed_{seed}"
            / "decisions.csv"
        )

        assert decision_file.exists(), (
            f"Missing: {decision_file}"
        )


        df = pd.read_csv(
            decision_file
        )


        df["is_switch"] = (
            switched_mask(df)
        )


        switches = df[
            df["is_switch"]
        ].copy()


        pressure_switches = switches[
            switches["reason"]
            == "pressure"
        ].copy()


        max_green_switches = switches[
            switches["reason"]
            == "max_green"
        ].copy()


        # -------------------------------------------------
        # Pressure margin at pressure-driven switches
        # -------------------------------------------------

        if len(pressure_switches):

            pressure_switches[
                "pressure_margin"
            ] = pressure_switches.apply(
                pressure_margin,
                axis=1,
            )

            assert (
                pressure_switches[
                    "pressure_margin"
                ]
                >= -1e-9
            ).all()

            median_pressure_margin = float(
                pressure_switches[
                    "pressure_margin"
                ].median()
            )

            p95_pressure_margin = percentile(
                pressure_switches[
                    "pressure_margin"
                ].to_numpy(),
                95,
            )

            fraction_margin_le_05 = float(
                (
                    pressure_switches[
                        "pressure_margin"
                    ]
                    <= 0.5
                ).mean()
            )

            fraction_margin_le_10 = float(
                (
                    pressure_switches[
                        "pressure_margin"
                    ]
                    <= 1.0
                ).mean()
            )

        else:

            median_pressure_margin = float("nan")
            p95_pressure_margin = float("nan")
            fraction_margin_le_05 = float("nan")
            fraction_margin_le_10 = float("nan")


        # -------------------------------------------------
        # Green duration
        # -------------------------------------------------

        switched_green_times = (
            switches[
                "green_elapsed_s"
            ]
            .to_numpy()
        )


        assert (
            switched_green_times.min()
            >= MIN_GREEN_S - 1e-9
        )

        assert (
            df["green_elapsed_s"].max()
            <= MAX_GREEN_S + 1e-9
        )


        ew_green_times = (
            switches[
                switches[
                    "current_action"
                ] == "EW"
            ][
                "green_elapsed_s"
            ].to_numpy()
        )


        ns_green_times = (
            switches[
                switches[
                    "current_action"
                ] == "NS"
            ][
                "green_elapsed_s"
            ].to_numpy()
        )


        # -------------------------------------------------
        # Transition overhead
        # -------------------------------------------------

        number_switches = len(
            switches
        )


        total_transition_tls_seconds = (
            number_switches
            * TRANSITION_S
        )


        available_tls_seconds = (
            NUMBER_OF_TLS
            * SIMULATION_END_S
        )


        transition_fraction = (
            total_transition_tls_seconds
            / available_tls_seconds
        )


        tls_hours = (
            available_tls_seconds
            / 3600.0
        )


        switches_per_tls_hour = (
            number_switches
            / tls_hours
        )


        run_rows.append(
            {
                "seed":
                    seed,

                "decisions":
                    len(df),

                "switches":
                    number_switches,

                "switches_pressure":
                    len(
                        pressure_switches
                    ),

                "switches_max_green":
                    len(
                        max_green_switches
                    ),

                "switches_per_tls_hour":
                    switches_per_tls_hour,

                "mean_green_s":
                    float(
                        np.mean(
                            switched_green_times
                        )
                    ),

                "median_green_s":
                    float(
                        np.median(
                            switched_green_times
                        )
                    ),

                "p95_green_s":
                    percentile(
                        switched_green_times,
                        95,
                    ),

                "mean_ew_green_s":
                    float(
                        np.mean(
                            ew_green_times
                        )
                    ),

                "mean_ns_green_s":
                    float(
                        np.mean(
                            ns_green_times
                        )
                    ),

                "transition_fraction":
                    transition_fraction,

                "transition_pct":
                    100.0
                    * transition_fraction,

                "median_pressure_margin":
                    median_pressure_margin,

                "p95_pressure_margin":
                    p95_pressure_margin,

                "pressure_switch_fraction_margin_le_0_5":
                    fraction_margin_le_05,

                "pressure_switch_fraction_margin_le_1_0":
                    fraction_margin_le_10,
            }
        )


        # =================================================
        # PER JUNCTION
        # =================================================

        for junction, group in (
            df.groupby("junction")
        ):

            junction_switches = group[
                group["is_switch"]
            ]


            ew = junction_switches[
                junction_switches[
                    "current_action"
                ] == "EW"
            ]


            ns = junction_switches[
                junction_switches[
                    "current_action"
                ] == "NS"
            ]


            junction_rows.append(
                {
                    "seed":
                        seed,

                    "junction":
                        junction,

                    "switches":
                        len(
                            junction_switches
                        ),

                    "switches_pressure":
                        int(
                            (
                                junction_switches[
                                    "reason"
                                ]
                                == "pressure"
                            ).sum()
                        ),

                    "switches_max_green":
                        int(
                            (
                                junction_switches[
                                    "reason"
                                ]
                                == "max_green"
                            ).sum()
                        ),

                    "mean_ew_green_s":
                        float(
                            ew[
                                "green_elapsed_s"
                            ].mean()
                        )
                        if len(ew)
                        else float("nan"),

                    "mean_ns_green_s":
                        float(
                            ns[
                                "green_elapsed_s"
                            ].mean()
                        )
                        if len(ns)
                        else float("nan"),
                }
            )


    # =====================================================
    # SAVE DATA
    # =====================================================

    runs = pd.DataFrame(
        run_rows
    )

    junctions = pd.DataFrame(
        junction_rows
    )


    performance = pd.read_csv(
        PERFORMANCE_FILE
    )


    performance = performance[
        [
            "seed",
            "mean_time_loss",
            "p95_time_loss",
        ]
    ]


    runs = runs.merge(
        performance,
        on="seed",
        validate="one_to_one",
    )


    RUN_OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    runs.to_csv(
        RUN_OUTPUT,
        index=False,
    )


    junctions.to_csv(
        JUNCTION_OUTPUT,
        index=False,
    )


    # =====================================================
    # DIAGNOSTIC CORRELATIONS
    # =====================================================

    correlations = {
        "switches_vs_mean_time_loss_spearman":
            float(
                runs["switches"]
                .corr(
                    runs[
                        "mean_time_loss"
                    ],
                    method="spearman",
                )
            ),

        "transition_pct_vs_mean_time_loss_spearman":
            float(
                runs[
                    "transition_pct"
                ]
                .corr(
                    runs[
                        "mean_time_loss"
                    ],
                    method="spearman",
                )
            ),
    }


    # =====================================================
    # FINAL SUMMARY
    # =====================================================

    c2_switches_per_tls_hour = float(
        runs[
            "switches_per_tls_hour"
        ].mean()
    )


    c2_transition_fraction = float(
        runs[
            "transition_fraction"
        ].mean()
    )


    summary = {
        "controller":
            "C2_MAXPRESSURE_v1",

        "seeds":
            SEEDS,

        "runs":
            len(runs),

        "switching": {
            "mean_total_switches":
                float(
                    runs[
                        "switches"
                    ].mean()
                ),

            "min_total_switches":
                int(
                    runs[
                        "switches"
                    ].min()
                ),

            "max_total_switches":
                int(
                    runs[
                        "switches"
                    ].max()
                ),

            "mean_switches_per_tls_hour":
                c2_switches_per_tls_hour,

            "c1_switches_per_tls_hour":
                C1_SWITCHES_PER_TLS_HOUR,

            "relative_switching_increase_pct":
                100.0
                * (
                    c2_switches_per_tls_hour
                    / C1_SWITCHES_PER_TLS_HOUR
                    - 1.0
                ),
        },

        "transition_overhead": {
            "c2_mean_fraction":
                c2_transition_fraction,

            "c2_mean_pct":
                100.0
                * c2_transition_fraction,

            "c1_fraction":
                C1_TRANSITION_FRACTION,

            "c1_pct":
                100.0
                * C1_TRANSITION_FRACTION,

            "difference_percentage_points":
                100.0
                * (
                    c2_transition_fraction
                    - C1_TRANSITION_FRACTION
                ),
        },

        "green_duration": {
            "mean_s":
                float(
                    runs[
                        "mean_green_s"
                    ].mean()
                ),

            "mean_ew_s":
                float(
                    runs[
                        "mean_ew_green_s"
                    ].mean()
                ),

            "mean_ns_s":
                float(
                    runs[
                        "mean_ns_green_s"
                    ].mean()
                ),
        },

        "pressure_switching": {
            "median_pressure_margin":
                float(
                    runs[
                        "median_pressure_margin"
                    ].median()
                ),

            "mean_fraction_margin_le_0_5":
                float(
                    runs[
                        "pressure_switch_fraction_margin_le_0_5"
                    ].mean()
                ),

            "mean_fraction_margin_le_1_0":
                float(
                    runs[
                        "pressure_switch_fraction_margin_le_1_0"
                    ].mean()
                ),
        },

        "correlations":
            correlations,
    }


    with SUMMARY_OUTPUT.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            summary,
            file,
            indent=4,
        )


    # =====================================================
    # CONSOLE
    # =====================================================

    print()
    print("=" * 80)
    print(
        "C2 MAXPRESSURE v1 - DECISION DIAGNOSTICS"
    )
    print("=" * 80)


    print()
    print("SWITCHING")
    print("-" * 55)

    print(
        f"Mean switches/run       : "
        f"{runs['switches'].mean():.1f}"
    )

    print(
        f"Range                   : "
        f"{runs['switches'].min()} - "
        f"{runs['switches'].max()}"
    )

    print(
        f"C2 switches/TLS-hour    : "
        f"{c2_switches_per_tls_hour:.2f}"
    )

    print(
        f"C1 switches/TLS-hour    : "
        f"{C1_SWITCHES_PER_TLS_HOUR:.2f}"
    )


    print()
    print("TRANSITION OVERHEAD")
    print("-" * 55)

    print(
        f"C2 transition time      : "
        f"{100*c2_transition_fraction:.2f}%"
    )

    print(
        f"C1 transition time      : "
        f"{100*C1_TRANSITION_FRACTION:.2f}%"
    )


    print()
    print("GREEN DURATIONS")
    print("-" * 55)

    print(
        f"Mean green              : "
        f"{runs['mean_green_s'].mean():.2f} s"
    )

    print(
        f"Mean EW green           : "
        f"{runs['mean_ew_green_s'].mean():.2f} s"
    )

    print(
        f"Mean NS green           : "
        f"{runs['mean_ns_green_s'].mean():.2f} s"
    )


    print()
    print("PRESSURE SWITCHES")
    print("-" * 55)

    print(
        "Median pressure margin  : "
        f"{runs['median_pressure_margin'].median():.3f}"
    )

    print(
        "Margin <= 0.5 fraction  : "
        f"{100*runs['pressure_switch_fraction_margin_le_0_5'].mean():.1f}%"
    )

    print(
        "Margin <= 1.0 fraction  : "
        f"{100*runs['pressure_switch_fraction_margin_le_1_0'].mean():.1f}%"
    )


    print()
    print(
        f"Run diagnostics : {RUN_OUTPUT}"
    )

    print(
        f"Junction data   : {JUNCTION_OUTPUT}"
    )

    print(
        f"Summary         : {SUMMARY_OUTPUT}"
    )


if __name__ == "__main__":
    main()