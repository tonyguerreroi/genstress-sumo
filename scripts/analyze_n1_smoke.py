from pathlib import Path
import statistics
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

TRIPINFO_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "output"
    / "tripinfo_smoke.xml"
)


def mean(values):
    if not values:
        return 0.0
    return statistics.mean(values)


def main():
    if not TRIPINFO_FILE.exists():
        raise FileNotFoundError(
            f"Tripinfo file not found: {TRIPINFO_FILE}"
        )

    root = ET.parse(TRIPINFO_FILE).getroot()

    trips = root.findall("tripinfo")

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

    arrival_lanes = {
        trip.attrib["arrivalLane"]
        for trip in trips
    }

    print()
    print("=" * 60)
    print("N1 CORRIDOR-6 SMOKE TEST")
    print("=" * 60)

    print(f"Completed trips : {len(trips)}")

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

    print(
        f"Arrival lanes   : "
        f"{sorted(arrival_lanes)}"
    )


if __name__ == "__main__":
    main()