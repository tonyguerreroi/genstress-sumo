from pathlib import Path
import json
import xml.etree.ElementTree as ET

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]

CONFIG_FILE = (
    ROOT
    / "configs"
    / "experiments"
    / "phase6i_independent_validation.json"
)

RUNS_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "experiments"
    / "phase6i_independent"
)

OUTPUT_FILE = (
    ROOT
    / "results"
    / "phase6i_operational_audit.csv"
)


EXPECTED_VEHICLES = 720

MIN_GREEN_S = 10.0
MAX_GREEN_S = 60.0


def parse_tripinfo(file):

    root = ET.parse(file).getroot()

    trips = root.findall(
        "tripinfo"
    )

    completed = sum(
        float(
            trip.attrib.get(
                "arrival",
                "-1",
            )
        ) >= 0
        for trip in trips
    )

    unfinished = (
        len(trips)
        - completed
    )

    return {
        "tripinfo_count":
            len(trips),

        "completed":
            completed,

        "unfinished":
            unfinished,
    }


def parse_summary(file):

    root = ET.parse(file).getroot()

    last = root.findall(
        "step"
    )[-1]

    return {
        "running":
            int(
                float(
                    last.attrib.get(
                        "running",
                        0,
                    )
                )
            ),

        "waiting_final":
            int(
                float(
                    last.attrib.get(
                        "waiting",
                        0,
                    )
                )
            ),

        "ended":
            int(
                float(
                    last.attrib.get(
                        "ended",
                        0,
                    )
                )
            ),
    }


def parse_statistics(file):

    root = ET.parse(file).getroot()

    teleports = root.find(
        "teleports"
    )

    safety = root.find(
        "safety"
    )

    return {
        "teleports":
            int(
                float(
                    teleports.attrib.get(
                        "total",
                        0,
                    )
                )
            )
            if teleports is not None
            else 0,

        "collisions":
            int(
                float(
                    safety.attrib.get(
                        "collisions",
                        0,
                    )
                )
            )
            if safety is not None
            else 0,
    }


def parse_decisions(file):

    df = pd.read_csv(
        file
    )

    switch_mask = (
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

    switches = df[
        switch_mask
    ]

    minimum_switch_green = (
        float(
            switches[
                "green_elapsed_s"
            ].min()
        )
        if len(switches)
        else float("nan")
    )

    maximum_green = float(
        df[
            "green_elapsed_s"
        ].max()
    )

    return {
        "decisions":
            len(df),

        "switches":
            len(switches),

        "minimum_switch_green":
            minimum_switch_green,

        "maximum_decision_green":
            maximum_green,
    }


def main():

    with CONFIG_FILE.open(
        encoding="utf-8"
    ) as file:

        config = json.load(
            file
        )

    seeds = config[
        "seeds"
    ]

    controllers = [
        "C1",
        "C2",
        "C3",
    ]

    rows = []


    for controller in controllers:

        for seed in seeds:

            run_dir = (
                RUNS_DIR
                / controller
                / f"seed_{seed}"
            )

            required = [
                "tripinfo.xml",
                "summary.xml",
                "statistics.xml",
                "e2.xml",
                "metadata.json",
            ]

            files_exist = all(
                (
                    run_dir
                    / filename
                ).exists()

                for filename
                in required
            )


            if not files_exist:

                rows.append(
                    {
                        "controller":
                            controller,

                        "seed":
                            seed,

                        "files_complete":
                            False,

                        "valid":
                            False,
                    }
                )

                continue


            trip = parse_tripinfo(
                run_dir
                / "tripinfo.xml"
            )

            summary = parse_summary(
                run_dir
                / "summary.xml"
            )

            stats = parse_statistics(
                run_dir
                / "statistics.xml"
            )


            decisions = {}


            if controller in (
                "C2",
                "C3",
            ):

                decision_file = (
                    run_dir
                    / "decisions.csv"
                )

                assert decision_file.exists()

                decisions = (
                    parse_decisions(
                        decision_file
                    )
                )


            valid = (
                trip[
                    "tripinfo_count"
                ]
                == EXPECTED_VEHICLES

                and trip[
                    "completed"
                ]
                == EXPECTED_VEHICLES

                and trip[
                    "unfinished"
                ]
                == 0

                and summary[
                    "running"
                ]
                == 0

                and summary[
                    "waiting_final"
                ]
                == 0

                and stats[
                    "teleports"
                ]
                == 0

                and stats[
                    "collisions"
                ]
                == 0
            )


            if controller in (
                "C2",
                "C3",
            ):

                valid = (
                    valid

                    and decisions[
                        "minimum_switch_green"
                    ]
                    >= MIN_GREEN_S - 1e-9

                    and decisions[
                        "maximum_decision_green"
                    ]
                    <= MAX_GREEN_S + 1e-9
                )


            rows.append(
                {
                    "controller":
                        controller,

                    "seed":
                        seed,

                    "files_complete":
                        True,

                    **trip,
                    **summary,
                    **stats,
                    **decisions,

                    "valid":
                        valid,
                }
            )


    df = pd.DataFrame(
        rows
    )


    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    df.to_csv(
        OUTPUT_FILE,
        index=False,
    )


    print()
    print("=" * 80)
    print(
        "PHASE 6I - OPERATIONAL AUDIT"
    )
    print("=" * 80)


    summary = (
        df.groupby(
            "controller"
        )
        .agg(
            runs=(
                "seed",
                "count",
            ),

            complete_files=(
                "files_complete",
                "sum",
            ),

            valid_runs=(
                "valid",
                "sum",
            ),

            teleports=(
                "teleports",
                "sum",
            ),

            collisions=(
                "collisions",
                "sum",
            ),
        )
    )


    print()
    print(
        summary.to_string()
    )


    print()
    print(
        "TOTAL VALID RUNS:"
    )

    print(
        f"{int(df['valid'].sum())}"
        f"/{len(df)}"
    )


    invalid = df[
        ~df[
            "valid"
        ]
    ]


    if len(invalid):

        print()
        print(
            "INVALID RUNS"
        )

        print(
            invalid[
                [
                    "controller",
                    "seed",
                ]
            ].to_string(
                index=False
            )
        )

    else:

        print()
        print(
            "ALL PHASE 6I RUNS VALID."
        )


    print()
    print(
        f"Audit CSV: "
        f"{OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()