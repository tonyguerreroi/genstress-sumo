from pathlib import Path

import sumolib


ROOT = Path(__file__).resolve().parents[1]

NET_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "N1.net.xml"
)


def main():
    net = sumolib.net.readNet(str(NET_FILE))

    junction_ids = [
        "J1",
        "J2",
        "J3",
        "J4",
        "J5",
        "J6",
    ]

    for junction_id in junction_ids:

        node = net.getNode(junction_id)

        print()
        print("=" * 80)
        print(f"INTERSECTION {junction_id}")
        print("=" * 80)

        for incoming_edge in node.getIncoming():

            print()
            print(f"Incoming edge: {incoming_edge.getID()}")

            for connection_list in incoming_edge.getOutgoing().values():

                for connection in connection_list:

                    print(
                        f"  lane "
                        f"{connection.getFromLane().getIndex()}"
                        f" -> "
                        f"{connection.getTo().getID()}"
                        f" lane "
                        f"{connection.getToLane().getIndex()}"
                    )


if __name__ == "__main__":
    main()