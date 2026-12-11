from pathlib import Path

import sumolib


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]


NET_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "N1.net.xml"
)


# =========================================================
# TARGET EDGES
# =========================================================

TARGET_EDGES = [
    "J3_J4",
    "J4_J3",
]


# =========================================================
# MAIN
# =========================================================

def main():

    print()
    print("=" * 78)
    print(
        "GENSTRESS CAPACITY TARGET INSPECTION"
    )
    print("=" * 78)


    net = sumolib.net.readNet(
        str(
            NET_FILE
        )
    )


    all_lane_ids = []


    for edge_id in TARGET_EDGES:

        print()
        print("-" * 78)
        print(
            f"EDGE {edge_id}"
        )
        print("-" * 78)


        edge = net.getEdge(
            edge_id
        )


        lanes = edge.getLanes()


        print(
            f"From node : "
            f"{edge.getFromNode().getID()}"
        )


        print(
            f"To node   : "
            f"{edge.getToNode().getID()}"
        )


        print(
            f"Lanes     : "
            f"{len(lanes)}"
        )


        for lane in lanes:

            lane_id = lane.getID()

            all_lane_ids.append(
                lane_id
            )


            print()
            print(
                f"  Lane ID : {lane_id}"
            )

            print(
                f"  Speed   : "
                f"{lane.getSpeed():.3f} m/s"
            )

            print(
                f"  Speed   : "
                f"{lane.getSpeed() * 3.6:.1f} km/h"
            )

            print(
                f"  Length  : "
                f"{lane.getLength():.2f} m"
            )


            outgoing = lane.getOutgoing()


            print(
                f"  Outgoing connections: "
                f"{len(outgoing)}"
            )


            for connection in outgoing:

                to_lane = (
                    connection.getToLane()
                )


                print(
                    f"      -> "
                    f"{to_lane.getID()}"
                )


    # =====================================================
    # SUMMARY
    # =====================================================

    print()
    print("=" * 78)
    print(
        "CAPACITY TARGET SUMMARY"
    )
    print("=" * 78)


    print(
        f"Target edges : "
        f"{len(TARGET_EDGES)}"
    )


    print(
        f"Target lanes : "
        f"{len(all_lane_ids)}"
    )


    print()


    for lane_id in all_lane_ids:

        print(
            f"  {lane_id}"
        )


    # =====================================================
    # EXPECTED V1 STRUCTURE
    # =====================================================

    expected = {
        "J3_J4_0",
        "J3_J4_1",
        "J4_J3_0",
        "J4_J3_1",
    }


    actual = set(
        all_lane_ids
    )


    print()


    if actual == expected:

        print(
            "[OK] Capacity target has "
            "the expected four lanes."
        )

    else:

        print(
            "[WARNING] Capacity target "
            "does not match expected lanes."
        )


        print(
            f"Expected: "
            f"{sorted(expected)}"
        )


        print(
            f"Actual  : "
            f"{sorted(actual)}"
        )


if __name__ == "__main__":
    main()