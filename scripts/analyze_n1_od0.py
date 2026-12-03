from collections import Counter, defaultdict
from pathlib import Path
import statistics
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

TRIPINFO_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "output"
    / "tripinfo_od0.xml"
)

SUMMARY_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "output"
    / "summary_od0.xml"
)


def main():

    trip_root = ET.parse(
        TRIPINFO_FILE
    ).getroot()

    trips = trip_root.findall(
        "tripinfo"
    )

    groups = defaultdict(list)

    for trip in trips:

        origin = (
            trip.attrib["id"]
            .split("_")[1]
        )

        if origin == "W":
            group = "WEST"

        elif origin == "E":
            group = "EAST"

        elif origin.startswith("N"):
            group = "NORTH"

        else:
            group = "SOUTH"

        groups[group].append(
            trip
        )


    print()
    print("=" * 65)
    print("N1 OD0 ANALYSIS")
    print("=" * 65)

    for group in [
        "WEST",
        "EAST",
        "NORTH",
        "SOUTH",
    ]:

        group_trips = groups[group]

        durations = [
            float(
                trip.attrib["duration"]
            )
            for trip in group_trips
        ]

        waiting = [
            float(
                trip.attrib["waitingTime"]
            )
            for trip in group_trips
        ]

        time_loss = [
            float(
                trip.attrib["timeLoss"]
            )
            for trip in group_trips
        ]

        print()
        print(group)
        print("-" * 50)

        print(
            f"Completed : "
            f"{len(group_trips)}"
        )

        print(
            f"Mean duration : "
            f"{statistics.mean(durations):.2f} s"
        )

        print(
            f"Mean waiting  : "
            f"{statistics.mean(waiting):.2f} s"
        )

        print(
            f"Mean timeLoss : "
            f"{statistics.mean(time_loss):.2f} s"
        )


    summary_root = ET.parse(
        SUMMARY_FILE
    ).getroot()

    final_step = (
        summary_root
        .findall("step")[-1]
    )

    print()
    print("=" * 65)
    print("FINAL SIMULATION STATE")
    print("=" * 65)

    for key in [
        "loaded",
        "inserted",
        "running",
        "waiting",
        "ended",
        "teleports",
    ]:

        if key in final_step.attrib:

            print(
                f"{key:12s}: "
                f"{final_step.attrib[key]}"
            )

    print()
    print(
        f"TOTAL COMPLETED: "
        f"{len(trips)}"
    )


if __name__ == "__main__":
    main()