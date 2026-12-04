from pathlib import Path
import json
import xml.etree.ElementTree as ET

import sumolib


# =========================================================
# PATHS
# =========================================================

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

DETECTOR_FILE = (
    NETWORK_DIR
    / "detectors_e2.add.xml"
)

MANIFEST_FILE = (
    NETWORK_DIR
    / "e2_manifest.json"
)


# =========================================================
# DETECTOR SPECIFICATION
# =========================================================

DETECTOR_LENGTH_M = 150.0
END_OFFSET_M = 5.0

PERIOD_S = 5

TIME_THRESHOLD_S = 1.0
SPEED_THRESHOLD_MS = 1.39
JAM_THRESHOLD_M = 10.0


# =========================================================
# INCOMING APPROACH EDGES
# =========================================================

ARTERIAL_WE = [
    "W_J1",
    "J1_J2",
    "J2_J3",
    "J3_J4",
    "J4_J5",
    "J5_J6",
]

ARTERIAL_EW = [
    "E_J6",
    "J6_J5",
    "J5_J4",
    "J4_J3",
    "J3_J2",
    "J2_J1",
]

NORTH_APPROACHES = [
    f"N{i}_J{i}"
    for i in range(1, 7)
]

SOUTH_APPROACHES = [
    f"S{i}_J{i}"
    for i in range(1, 7)
]


APPROACH_GROUPS = {
    "ARTERIAL_WE": ARTERIAL_WE,
    "ARTERIAL_EW": ARTERIAL_EW,
    "NORTH": NORTH_APPROACHES,
    "SOUTH": SOUTH_APPROACHES,
}


# =========================================================
# MAIN
# =========================================================

def main():

    assert NET_FILE.exists(), (
        f"Network not found: {NET_FILE}"
    )

    net = sumolib.net.readNet(
        str(NET_FILE)
    )

    additional = ET.Element(
        "additional"
    )

    manifest_detectors = []

    detector_count = 0


    for group, edge_ids in (
        APPROACH_GROUPS.items()
    ):

        for edge_id in edge_ids:

            edge = net.getEdge(
                edge_id
            )

            junction_id = (
                edge
                .getToNode()
                .getID()
            )

            for lane in edge.getLanes():

                lane_index = (
                    lane.getIndex()
                )

                lane_id = (
                    lane.getID()
                )

                detector_id = (
                    f"E2_{edge_id}_L"
                    f"{lane_index}"
                )

                ET.SubElement(
                    additional,
                    "laneAreaDetector",
                    {
                        "id":
                            detector_id,

                        "lane":
                            lane_id,

                        "endPos":
                            f"-{END_OFFSET_M}",

                        "length":
                            str(
                                DETECTOR_LENGTH_M
                            ),

                        "friendlyPos":
                            "true",

                        "period":
                            str(PERIOD_S),

                        "file":
                            "output/"
                            "e2_fixedtime_od0.xml",

                        "timeThreshold":
                            str(
                                TIME_THRESHOLD_S
                            ),

                        "speedThreshold":
                            str(
                                SPEED_THRESHOLD_MS
                            ),

                        "jamThreshold":
                            str(
                                JAM_THRESHOLD_M
                            ),
                    },
                )

                manifest_detectors.append(
                    {
                        "id":
                            detector_id,

                        "group":
                            group,

                        "approach":
                            edge_id,

                        "junction":
                            junction_id,

                        "lane":
                            lane_id,

                        "lane_index":
                            lane_index,

                        "lane_length_m":
                            lane.getLength(),
                    }
                )

                detector_count += 1


    ET.indent(
        additional,
        space="    ",
    )

    tree = ET.ElementTree(
        additional
    )

    tree.write(
        DETECTOR_FILE,
        encoding="UTF-8",
        xml_declaration=True,
    )


    manifest = {
        "network":
            "N1_corridor6",

        "detector_type":
            "E2_laneAreaDetector",

        "detector_length_m":
            DETECTOR_LENGTH_M,

        "end_offset_m":
            END_OFFSET_M,

        "period_s":
            PERIOD_S,

        "time_threshold_s":
            TIME_THRESHOLD_S,

        "speed_threshold_ms":
            SPEED_THRESHOLD_MS,

        "jam_threshold_m":
            JAM_THRESHOLD_M,

        "number_of_approaches":
            24,

        "number_of_detectors":
            detector_count,

        "detectors":
            manifest_detectors,
    }


    with MANIFEST_FILE.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            manifest,
            file,
            indent=4,
        )


    print()
    print("=" * 60)
    print("N1 E2 DETECTOR GENERATION")
    print("=" * 60)

    print(
        f"Approaches : 24"
    )

    print(
        f"Detectors  : "
        f"{detector_count}"
    )

    print(
        f"Length     : "
        f"{DETECTOR_LENGTH_M} m"
    )

    print(
        f"Period     : "
        f"{PERIOD_S} s"
    )

    print()
    print(
        f"Detector file: "
        f"{DETECTOR_FILE}"
    )

    print(
        f"Manifest     : "
        f"{MANIFEST_FILE}"
    )


if __name__ == "__main__":
    main()