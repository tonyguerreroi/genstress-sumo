from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

VEHROUTE_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "output"
    / "vehroute_turns_j3.xml"
)


MOVEMENTS = {
    ("J2_J3", "J3_S3"): "W_RIGHT",
    ("J2_J3", "J3_J4"): "W_THROUGH",
    ("J2_J3", "J3_N3"): "W_LEFT",

    ("J4_J3", "J3_N3"): "E_RIGHT",
    ("J4_J3", "J3_J2"): "E_THROUGH",
    ("J4_J3", "J3_S3"): "E_LEFT",

    ("N3_J3", "J3_J2"): "N_RIGHT",
    ("N3_J3", "J3_S3"): "N_THROUGH",
    ("N3_J3", "J3_J4"): "N_LEFT",

    ("S3_J3", "J3_J4"): "S_RIGHT",
    ("S3_J3", "J3_N3"): "S_THROUGH",
    ("S3_J3", "J3_J2"): "S_LEFT",
}


def main():

    root = ET.parse(
        VEHROUTE_FILE
    ).getroot()

    counts = {
        movement: 0
        for movement in MOVEMENTS.values()
    }

    total = 0

    for vehicle in root.findall("vehicle"):

        route = vehicle.find("route")

        if route is None:
            continue

        edges = route.attrib["edges"].split()

        if len(edges) < 2:
            continue

        movement = MOVEMENTS.get(
            (edges[0], edges[1])
        )

        if movement is None:
            print(
                "UNKNOWN ROUTE:",
                vehicle.attrib["id"],
                edges,
            )
            continue

        counts[movement] += 1
        total += 1

    print()
    print("=" * 60)
    print("N1 J3 TURN MOVEMENT ANALYSIS")
    print("=" * 60)

    for approach in [
        "W",
        "E",
        "N",
        "S",
    ]:

        print()
        print(f"APPROACH {approach}")
        print("-" * 40)

        approach_total = sum(
            count
            for movement, count in counts.items()
            if movement.startswith(approach + "_")
        )

        for movement_type in [
            "RIGHT",
            "THROUGH",
            "LEFT",
        ]:

            key = (
                f"{approach}_{movement_type}"
            )

            count = counts[key]

            percentage = (
                100.0 * count / approach_total
                if approach_total
                else 0.0
            )

            print(
                f"{movement_type:8s}: "
                f"{count:3d} "
                f"({percentage:5.1f}%)"
            )

        print(
            f"TOTAL   : {approach_total}"
        )

    print()
    print("=" * 60)

    print(
        f"TOTAL VEHICLES: {total}"
    )


if __name__ == "__main__":
    main()