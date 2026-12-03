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
    net = sumolib.net.readNet(
        str(NET_FILE),
        withPrograms=True,
    )

    junction_id = "J3"

    tls = net.getTLS(junction_id)

    print()
    print(f"CONTROLLED LINKS FOR {junction_id}")
    print("=" * 80)

    rows = []

    for in_lane, out_lane, link_index in tls.getConnections():

        from_edge = in_lane.getEdge().getID()
        from_lane = in_lane.getIndex()

        to_edge = out_lane.getEdge().getID()
        to_lane = out_lane.getIndex()

        rows.append(
            (
                link_index,
                from_edge,
                from_lane,
                to_edge,
                to_lane,
            )
        )

    rows.sort(key=lambda row: row[0])

    for (
        link_index,
        from_edge,
        from_lane,
        to_edge,
        to_lane,
    ) in rows:

        print(
            f"linkIndex {link_index:2d} | "
            f"{from_edge} lane {from_lane}"
            f" -> "
            f"{to_edge} lane {to_lane}"
        )


if __name__ == "__main__":
    main()