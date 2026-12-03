from pathlib import Path
import statistics
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

TRIPINFO_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "output"
    / "tripinfo_cross.xml"
)

SUMMARY_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "output"
    / "summary_cross.xml"
)


def mean(values):
    if not values:
        return 0.0

    return statistics.mean(values)


def describe(name, trips):

    durations = [
        float(trip.attrib["duration"])
        for trip in trips
    ]

    waiting = [
        float(trip.attrib["waitingTime"])
        for trip in trips
    ]

    time_loss = [
        float(trip.attrib["timeLoss"])
        for trip in trips
    ]

    print()
    print(name)
    print("-" * 55)

    print(
        f"Completed trips : {len(trips)}"
    )

    print(
        f"Mean duration   : {mean(durations):.2f} s"
    )

    print(
        f"Mean waiting    : {mean(waiting):.2f} s"
    )

    print(
        f"Mean timeLoss   : {mean(time_loss):.2f} s"
    )


def main():

    trip_root = ET.parse(
        TRIPINFO_FILE
    ).getroot()

    trips = trip_root.findall(
        "tripinfo"
    )

    west_east = [
        trip
        for trip in trips
        if trip.attrib["id"].startswith(
            "flow_W_E"
        )
    ]

    east_west = [
        trip
        for trip in trips
        if trip.attrib["id"].startswith(
            "flow_E_W"
        )
    ]

    north_south = [
        trip
        for trip in trips
        if trip.attrib["id"].startswith(
            (
                "flow_N1_S1",
                "flow_N2_S2",
                "flow_N3_S3",
                "flow_N4_S4",
                "flow_N5_S5",
                "flow_N6_S6",
            )
        )
    ]

    south_north = [
        trip
        for trip in trips
        if trip.attrib["id"].startswith(
            (
                "flow_S1_N1",
                "flow_S2_N2",
                "flow_S3_N3",
                "flow_S4_N4",
                "flow_S5_N5",
                "flow_S6_N6",
            )
        )
    ]

    print()
    print("=" * 65)
    print("N1 CORRIDOR-6 - CROSS TRAFFIC ANALYSIS")
    print("=" * 65)

    describe(
        "WEST -> EAST",
        west_east,
    )

    describe(
        "EAST -> WEST",
        east_west,
    )

    describe(
        "NORTH -> SOUTH",
        north_south,
    )

    describe(
        "SOUTH -> NORTH",
        south_north,
    )

    print()
    print("=" * 65)

    print(
        f"TOTAL COMPLETED: {len(trips)}"
    )

    summary_root = ET.parse(
        SUMMARY_FILE
    ).getroot()

    final_step = summary_root.findall(
        "step"
    )[-1]

    print()
    print("FINAL SIMULATION STATE")
    print("-" * 55)

    for key in [
        "time",
        "loaded",
        "inserted",
        "running",
        "waiting",
        "ended",
        "arrived",
        "teleports",
    ]:

        if key in final_step.attrib:

            print(
                f"{key:12s}: "
                f"{final_step.attrib[key]}"
            )


if __name__ == "__main__":
    main()