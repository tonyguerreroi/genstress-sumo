from collections import defaultdict
from pathlib import Path
import csv
import json
import statistics
import xml.etree.ElementTree as ET

import numpy as np


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]

NETWORK_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
)

E2_FILE = (
    NETWORK_DIR
    / "output"
    / "e2_fixedtime_od0.xml"
)

MANIFEST_FILE = (
    NETWORK_DIR
    / "e2_manifest.json"
)

PROCESSED_FILE = (
    ROOT
    / "data"
    / "processed"
    / "n1_fixedtime_od0_e2.csv"
)

RESULT_FILE = (
    ROOT
    / "results"
    / "n1_fixedtime_od0_e2_summary.json"
)


# =========================================================
# HELPERS
# =========================================================

def summarize(values):

    values = np.asarray(
        values,
        dtype=float,
    )

    return {
        "mean":
            float(
                np.mean(values)
            ),

        "median":
            float(
                np.median(values)
            ),

        "p95":
            float(
                np.percentile(
                    values,
                    95,
                )
            ),

        "max":
            float(
                np.max(values)
            ),
    }


# =========================================================
# MAIN
# =========================================================

def main():

    assert E2_FILE.exists(), (
        f"E2 output missing: {E2_FILE}"
    )

    assert MANIFEST_FILE.exists(), (
        f"Manifest missing: "
        f"{MANIFEST_FILE}"
    )


    # -----------------------------------------------------
    # Manifest
    # -----------------------------------------------------

    with MANIFEST_FILE.open(
        encoding="utf-8"
    ) as file:

        manifest = json.load(file)


    detector_info = {
        detector["id"]: detector
        for detector
        in manifest["detectors"]
    }


    # -----------------------------------------------------
    # E2 XML
    # -----------------------------------------------------

    root = ET.parse(
        E2_FILE
    ).getroot()


    # Key:
    # (begin, end, approach)

    aggregated = defaultdict(
        lambda: {
            "queue_veh": 0.0,
            "vehicle_number": 0.0,
            "occupancies": [],
            "max_jam_m": 0.0,
        }
    )


    for interval in root.findall(
        "interval"
    ):

        detector_id = (
            interval.attrib["id"]
        )

        info = detector_info[
            detector_id
        ]

        begin = float(
            interval.attrib["begin"]
        )

        end = float(
            interval.attrib["end"]
        )

        approach = info[
            "approach"
        ]

        key = (
            begin,
            end,
            approach,
        )

        row = aggregated[key]


        row["queue_veh"] += float(
            interval.attrib[
                "meanMaxJamLengthInVehicles"
            ]
        )


        row["vehicle_number"] += float(
            interval.attrib[
                "meanVehicleNumber"
            ]
        )


        row["occupancies"].append(
            float(
                interval.attrib[
                    "meanOccupancy"
                ]
            )
        )


        row["max_jam_m"] = max(
            row["max_jam_m"],
            float(
                interval.attrib[
                    "maxJamLengthInMeters"
                ]
            ),
        )


    # -----------------------------------------------------
    # Metadata per approach
    # -----------------------------------------------------

    approach_metadata = {}

    for detector in manifest[
        "detectors"
    ]:

        approach_metadata[
            detector["approach"]
        ] = {
            "junction":
                detector["junction"],

            "group":
                detector["group"],
        }


    # -----------------------------------------------------
    # Build rows
    # -----------------------------------------------------

    rows = []


    for (
        begin,
        end,
        approach,
    ), values in sorted(
        aggregated.items()
    ):

        metadata = (
            approach_metadata[
                approach
            ]
        )

        mean_occupancy = (
            statistics.mean(
                values["occupancies"]
            )
        )


        rows.append(
            {
                "begin_s":
                    begin,

                "end_s":
                    end,

                "approach":
                    approach,

                "junction":
                    metadata["junction"],

                "group":
                    metadata["group"],

                "queue_veh":
                    values["queue_veh"],

                "mean_vehicle_number":
                    values[
                        "vehicle_number"
                    ],

                "mean_occupancy_pct":
                    mean_occupancy,

                "max_jam_length_m":
                    values[
                        "max_jam_m"
                    ],
            }
        )


    # -----------------------------------------------------
    # Save processed CSV
    # -----------------------------------------------------

    PROCESSED_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    with PROCESSED_FILE.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=rows[0].keys(),
        )

        writer.writeheader()
        writer.writerows(rows)


    # -----------------------------------------------------
    # Summary by approach
    # -----------------------------------------------------

    by_approach = defaultdict(list)


    for row in rows:

        by_approach[
            row["approach"]
        ].append(
            row
        )


    summaries = {}


    for approach, approach_rows in (
        sorted(
            by_approach.items()
        )
    ):

        queues = [
            row["queue_veh"]
            for row
            in approach_rows
        ]

        jams_m = [
            row["max_jam_length_m"]
            for row
            in approach_rows
        ]


        summaries[
            approach
        ] = {

            "queue_veh":
                summarize(
                    queues
                ),

            "max_jam_length_m":
                summarize(
                    jams_m
                ),

            "junction":
                approach_rows[
                    0
                ]["junction"],

            "group":
                approach_rows[
                    0
                ]["group"],
        }


    result = {
        "experiment":
            "N1_FIXEDTIME_OD0",

        "detector_type":
            "E2",

        "period_s":
            manifest["period_s"],

        "number_of_detectors":
            manifest[
                "number_of_detectors"
            ],

        "number_of_approaches":
            manifest[
                "number_of_approaches"
            ],

        "approaches":
            summaries,
    }


    RESULT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    with RESULT_FILE.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            result,
            file,
            indent=4,
        )


    # -----------------------------------------------------
    # Console
    # -----------------------------------------------------

    print()
    print("=" * 75)
    print("N1 FIXED-TIME / OD0 - E2 QUEUE ANALYSIS")
    print("=" * 75)

    print(
        f"Detectors  : "
        f"{manifest['number_of_detectors']}"
    )

    print(
        f"Approaches : "
        f"{len(summaries)}"
    )

    print(
        f"Rows       : "
        f"{len(rows)}"
    )


    print()
    print(
        f"{'Approach':12s} "
        f"{'Mean Q':>8s} "
        f"{'P95 Q':>8s} "
        f"{'Max Q':>8s} "
        f"{'MaxJam(m)':>10s}"
    )

    print("-" * 55)


    for approach, values in (
        sorted(
            summaries.items()
        )
    ):

        queue = values[
            "queue_veh"
        ]

        jam = values[
            "max_jam_length_m"
        ]

        print(
            f"{approach:12s} "
            f"{queue['mean']:8.2f} "
            f"{queue['p95']:8.2f} "
            f"{queue['max']:8.2f} "
            f"{jam['max']:10.2f}"
        )


    print()
    print(
        f"Processed data: "
        f"{PROCESSED_FILE}"
    )

    print(
        f"Summary       : "
        f"{RESULT_FILE}"
    )


if __name__ == "__main__":
    main()