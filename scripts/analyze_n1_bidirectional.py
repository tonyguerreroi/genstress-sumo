from pathlib import Path
import statistics
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

TRIPINFO_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "output"
    / "tripinfo_bidirectional.xml"
)


def mean(values):
    if not values:
        return 0.0

    return statistics.mean(values)


def analyze_group(name, trips):

    durations = [
        float(trip.attrib["duration"])
        for trip in trips
    ]

    waiting_times = [
        float(trip.attrib["waitingTime"])
        for trip in trips
    ]

    time_losses = [
        float(trip.attrib["timeLoss"])
        for trip in trips
    ]

    depart_delays = [
        float(trip.attrib["departDelay"])
        for trip in trips
    ]

    print()
    print(name)
    print("-" * 50)

    print(
        f"Completed trips : "
        f"{len(trips)}"
    )

    print(
        f"Mean duration   : "
        f"{mean(durations):.2f} s"
    )

    print(
        f"Mean waiting    : "
        f"{mean(waiting_times):.2f} s"
    )

    print(
        f"Mean timeLoss   : "
        f"{mean(time_losses):.2f} s"
    )

    print(
        f"Mean departDelay: "
        f"{mean(depart_delays):.2f} s"
    )


def main():

    if not TRIPINFO_FILE.exists():

        raise FileNotFoundError(
            f"File not found: {TRIPINFO_FILE}"
        )

    root = ET.parse(
        TRIPINFO_FILE
    ).getroot()

    trips = root.findall(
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

    print()
    print("=" * 60)
    print("N1 BIDIRECTIONAL DEMAND ANALYSIS")
    print("=" * 60)

    analyze_group(
        "WEST -> EAST",
        west_east,
    )

    analyze_group(
        "EAST -> WEST",
        east_west,
    )

    print()
    print("=" * 60)

    print(
        f"TOTAL COMPLETED: "
        f"{len(trips)}"
    )


if __name__ == "__main__":
    main()