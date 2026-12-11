from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

import pandas as pd


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]


BASELINE_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_od0.rou.xml"
)


OUTPUT_FILE = (
    ROOT
    / "results"
    / "genstress_pulse_baseline_profile.csv"
)


# =========================================================
# WINDOWS
# =========================================================

BIN_SIZE_S = 300.0

SIMULATION_END_S = 2400.0


PULSE_BEGIN_S = 600.0
PULSE_END_S = 900.0


SOURCE_BEGIN_S = 900.0
SOURCE_END_S = 1200.0


# =========================================================
# ROUTE
# =========================================================

def route_signature(
    vehicle,
):

    route_id = vehicle.attrib.get(
        "route"
    )


    if route_id is not None:

        return (
            "route_id:"
            + route_id
        )


    embedded = vehicle.find(
        "route"
    )


    if embedded is not None:

        return (
            "edges:"
            + embedded.attrib.get(
                "edges",
                "",
            )
        )


    return (
        "from:"
        + vehicle.attrib.get(
            "from",
            "",
        )
        + "|to:"
        + vehicle.attrib.get(
            "to",
            "",
        )
    )


# =========================================================
# MAIN
# =========================================================

def main():

    root = (
        ET.parse(
            BASELINE_FILE
        )
        .getroot()
    )


    vehicles = list(
        root.findall(
            "vehicle"
        )
    )


    if not vehicles:

        raise RuntimeError(
            "No <vehicle> demand found."
        )


    departures = []


    for vehicle in vehicles:

        departures.append(
            (
                float(
                    vehicle.attrib[
                        "depart"
                    ]
                ),
                route_signature(
                    vehicle
                ),
            )
        )


    total = len(
        departures
    )


    print()
    print("=" * 86)
    print(
        "GENSTRESS PULSE - BASELINE TEMPORAL PROFILE"
    )
    print("=" * 86)


    print()
    print(
        f"Total vehicles : {total}"
    )


    # =====================================================
    # 300-S TEMPORAL BINS
    # =====================================================

    rows = []


    start = 0.0


    while (
        start
        <
        SIMULATION_END_S
    ):

        end = (
            start
            + BIN_SIZE_S
        )


        selected = [
            (
                depart,
                route,
            )

            for (
                depart,
                route,
            )
            in departures

            if (
                start
                <= depart
                < end
            )
        ]


        route_counter = Counter(
            route
            for (
                _,
                route,
            )
            in selected
        )


        count = len(
            selected
        )


        percentage = (
            100.0
            * count
            / total
        )


        rows.append(
            {
                "begin_s":
                    start,

                "end_s":
                    end,

                "vehicles":
                    count,

                "percentage":
                    percentage,

                "active_routes":
                    len(
                        route_counter
                    ),
            }
        )


        print(
            f"{start:6.0f}"
            f"-"
            f"{end:6.0f} s"
            f" : "
            f"{count:3d} vehicles"
            f"  "
            f"({percentage:6.2f}%)"
            f"  "
            f"routes={len(route_counter)}"
        )


        start = end


    # =====================================================
    # PULSE WINDOW
    # =====================================================

    pulse = [
        (
            depart,
            route,
        )

        for (
            depart,
            route,
        )
        in departures

        if (
            PULSE_BEGIN_S
            <= depart
            < PULSE_END_S
        )
    ]


    # =====================================================
    # SOURCE WINDOW
    # =====================================================

    source = [
        (
            depart,
            route,
        )

        for (
            depart,
            route,
        )
        in departures

        if (
            SOURCE_BEGIN_S
            <= depart
            < SOURCE_END_S
        )
    ]


    pulse_routes = Counter(
        route
        for (
            _,
            route,
        )
        in pulse
    )


    source_routes = Counter(
        route
        for (
            _,
            route,
        )
        in source
    )


    all_routes = {
        route
        for (
            _,
            route,
        )
        in departures
    }


    # =====================================================
    # REPORT
    # =====================================================

    print()
    print("=" * 86)
    print(
        "PROPOSED PULSE WINDOWS"
    )
    print("=" * 86)


    print()
    print(
        f"Pulse window  : "
        f"{PULSE_BEGIN_S:.0f}-"
        f"{PULSE_END_S:.0f} s"
    )


    print(
        f"Pulse vehicles: "
        f"{len(pulse)}"
    )


    print(
        f"Pulse routes  : "
        f"{len(pulse_routes)}"
    )


    print()
    print(
        f"Source window : "
        f"{SOURCE_BEGIN_S:.0f}-"
        f"{SOURCE_END_S:.0f} s"
    )


    print(
        f"Source vehicles: "
        f"{len(source)}"
    )


    print(
        f"Source routes  : "
        f"{len(source_routes)}"
    )


    missing_source_routes = (
        all_routes
        -
        set(
            source_routes
        )
    )


    print()
    print(
        f"All active routes      : "
        f"{len(all_routes)}"
    )


    print(
        f"Routes absent in source: "
        f"{len(missing_source_routes)}"
    )


    # =====================================================
    # EXPECTED P0-P4 COUNTS
    # =====================================================

    levels = {
        "P0": 0.00,
        "P1": 0.15,
        "P2": 0.30,
        "P3": 0.45,
        "P4": 0.60,
    }


    print()
    print("=" * 86)
    print(
        "EXPECTED PULSE LEVELS"
    )
    print("=" * 86)


    print()


    for (
        level,
        fraction,
    ) in levels.items():

        moved = int(
            round(
                fraction
                * len(
                    source
                )
            )
        )


        resulting_pulse = (
            len(
                pulse
            )
            + moved
        )


        pulse_share = (
            100.0
            * resulting_pulse
            / total
        )


        print(
            f"{level}"
            f"  fraction={fraction:.2f}"
            f"  moved={moved:3d}"
            f"  pulse={resulting_pulse:3d}"
            f"  pulse_share={pulse_share:6.2f}%"
        )


    # =====================================================
    # SAVE
    # =====================================================

    dataframe = pd.DataFrame(
        rows
    )


    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    dataframe.to_csv(
        OUTPUT_FILE,
        index=False,
    )


    print()
    print(
        f"Profile CSV: "
        f"{OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()