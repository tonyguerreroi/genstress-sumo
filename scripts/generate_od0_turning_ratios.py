from collections import Counter, defaultdict
from pathlib import Path
import json
import xml.etree.ElementTree as ET

import sumolib


ROOT = Path(__file__).resolve().parents[1]

NETWORK_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
)

NET_FILE = (
    NETWORK_DIR
    / "N1.net.xml"
)

ROUTE_FILE = (
    NETWORK_DIR
    / "demand_od0.rou.xml"
)

OUTPUT_FILE = (
    NETWORK_DIR
    / "od0_turning_ratios.json"
)


SIGNALIZED_JUNCTIONS = {
    f"J{i}"
    for i in range(1, 7)
}


def main():

    net = sumolib.net.readNet(
        str(NET_FILE)
    )

    root = ET.parse(
        ROUTE_FILE
    ).getroot()


    # -----------------------------------------------------
    # Read route definitions
    # -----------------------------------------------------

    routes = {}

    for route in root.findall("route"):

        routes[
            route.attrib["id"]
        ] = (
            route.attrib["edges"]
            .split()
        )


    # -----------------------------------------------------
    # Count how many vehicles use each route
    # -----------------------------------------------------

    route_vehicle_counts = Counter()

    for vehicle in root.findall(
        "vehicle"
    ):

        route_id = (
            vehicle.attrib["route"]
        )

        route_vehicle_counts[
            route_id
        ] += 1


    # -----------------------------------------------------
    # Movement counts
    #
    # incoming_edge -> outgoing_edge -> count
    # -----------------------------------------------------

    movement_counts = defaultdict(
        Counter
    )


    for (
        route_id,
        vehicle_count,
    ) in route_vehicle_counts.items():

        edges = routes[
            route_id
        ]


        for index in range(
            len(edges) - 1
        ):

            incoming_id = (
                edges[index]
            )

            outgoing_id = (
                edges[index + 1]
            )


            incoming_edge = (
                net.getEdge(
                    incoming_id
                )
            )

            junction_id = (
                incoming_edge
                .getToNode()
                .getID()
            )


            if junction_id not in (
                SIGNALIZED_JUNCTIONS
            ):
                continue


            movement_counts[
                incoming_id
            ][
                outgoing_id
            ] += vehicle_count


    # -----------------------------------------------------
    # Convert counts to ratios
    # -----------------------------------------------------

    output = {
        "scenario":
            "OD0_v1",

        "network":
            "N1_corridor6",

        "description":
            (
                "Exact turning ratios derived "
                "from deterministic OD0 routes."
            ),

        "approaches": {},
    }


    for incoming_id in sorted(
        movement_counts
    ):

        counts = movement_counts[
            incoming_id
        ]

        total = sum(
            counts.values()
        )


        ratios = {
            outgoing_id:
                count / total

            for (
                outgoing_id,
                count,
            ) in counts.items()
        }


        junction_id = (
            net
            .getEdge(incoming_id)
            .getToNode()
            .getID()
        )


        output[
            "approaches"
        ][
            incoming_id
        ] = {

            "junction":
                junction_id,

            "total_movements":
                total,

            "counts":
                dict(
                    sorted(
                        counts.items()
                    )
                ),

            "ratios":
                dict(
                    sorted(
                        ratios.items()
                    )
                ),
        }


    # -----------------------------------------------------
    # Validation
    # -----------------------------------------------------

    for (
        incoming_id,
        data,
    ) in output[
        "approaches"
    ].items():

        ratio_sum = sum(
            data["ratios"].values()
        )

        assert abs(
            ratio_sum - 1.0
        ) < 1e-9, (
            incoming_id,
            ratio_sum,
        )


    # -----------------------------------------------------
    # Save
    # -----------------------------------------------------

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            output,
            file,
            indent=4,
        )


    # -----------------------------------------------------
    # Console
    # -----------------------------------------------------

    print()
    print("=" * 75)
    print("OD0 TURNING RATIOS")
    print("=" * 75)


    for (
        incoming_id,
        data,
    ) in output[
        "approaches"
    ].items():

        print()
        print(
            f"{incoming_id:10s} "
            f"@ {data['junction']}"
        )

        for (
            outgoing_id,
            ratio,
        ) in data[
            "ratios"
        ].items():

            count = (
                data["counts"][
                    outgoing_id
                ]
            )

            print(
                f"    -> "
                f"{outgoing_id:10s} "
                f"{count:4d} "
                f"{100 * ratio:6.2f}%"
            )


    print()
    print(
        f"Saved: {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()