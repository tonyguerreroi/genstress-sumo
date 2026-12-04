from pathlib import Path
import json
import xml.etree.ElementTree as ET


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]

CALIBRATION_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "calibration"
    / "fixedtime"
)

PROGRAM_DIR = (
    CALIBRATION_DIR
    / "programs"
)

MANIFEST_FILE = (
    CALIBRATION_DIR
    / "split_candidates.json"
)


# =========================================================
# FIXED TLS STRUCTURE
# =========================================================

JUNCTIONS = [
    "J1",
    "J2",
    "J3",
    "J4",
    "J5",
    "J6",
]


EW_GREEN_STATE = "rrrGGGgrrrGGGg"
EW_YELLOW_STATE = "rrryyyyrrryyyy"

ALL_RED_STATE = "rrrrrrrrrrrrrr"

NS_GREEN_STATE = "GGgrrrrGGgrrrr"
NS_YELLOW_STATE = "yyyrrrryyyrrrr"


YELLOW_S = 3
ALL_RED_S = 1

CYCLE_S = 58

TOTAL_GREEN_S = (
    CYCLE_S
    - 2 * YELLOW_S
    - 2 * ALL_RED_S
)

assert TOTAL_GREEN_S == 50


# =========================================================
# CANDIDATES
# =========================================================

EW_GREENS = [
    20,
    25,
    30,
    35,
    40,
]


def main():

    PROGRAM_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    candidates = []


    for ew_green in EW_GREENS:

        ns_green = (
            TOTAL_GREEN_S
            - ew_green
        )

        candidate_id = (
            f"FT_EW{ew_green}"
            f"_NS{ns_green}"
        )

        file_name = (
            candidate_id
            + ".add.xml"
        )

        output_file = (
            PROGRAM_DIR
            / file_name
        )


        root = ET.Element(
            "additional"
        )


        for junction_id in JUNCTIONS:

            tls = ET.SubElement(
                root,
                "tlLogic",
                {
                    "id":
                        junction_id,

                    "type":
                        "static",

                    "programID":
                        candidate_id,

                    "offset":
                        "0",
                },
            )


            # Phase 0: EW green

            ET.SubElement(
                tls,
                "phase",
                {
                    "duration":
                        str(ew_green),

                    "state":
                        EW_GREEN_STATE,

                    "name":
                        "EW_GREEN",
                },
            )


            # Phase 1: EW yellow

            ET.SubElement(
                tls,
                "phase",
                {
                    "duration":
                        str(YELLOW_S),

                    "state":
                        EW_YELLOW_STATE,

                    "name":
                        "EW_YELLOW",
                },
            )


            # Phase 2: all red

            ET.SubElement(
                tls,
                "phase",
                {
                    "duration":
                        str(ALL_RED_S),

                    "state":
                        ALL_RED_STATE,

                    "name":
                        "ALL_RED_1",
                },
            )


            # Phase 3: NS green

            ET.SubElement(
                tls,
                "phase",
                {
                    "duration":
                        str(ns_green),

                    "state":
                        NS_GREEN_STATE,

                    "name":
                        "NS_GREEN",
                },
            )


            # Phase 4: NS yellow

            ET.SubElement(
                tls,
                "phase",
                {
                    "duration":
                        str(YELLOW_S),

                    "state":
                        NS_YELLOW_STATE,

                    "name":
                        "NS_YELLOW",
                },
            )


            # Phase 5: all red

            ET.SubElement(
                tls,
                "phase",
                {
                    "duration":
                        str(ALL_RED_S),

                    "state":
                        ALL_RED_STATE,

                    "name":
                        "ALL_RED_2",
                },
            )


        ET.indent(
            root,
            space="    ",
        )


        ET.ElementTree(
            root
        ).write(
            output_file,
            encoding="UTF-8",
            xml_declaration=True,
        )


        candidates.append(
            {
                "candidate":
                    candidate_id,

                "ew_green_s":
                    ew_green,

                "ns_green_s":
                    ns_green,

                "yellow_s":
                    YELLOW_S,

                "all_red_s":
                    ALL_RED_S,

                "cycle_s":
                    CYCLE_S,

                "offset_strategy":
                    "SYNC_0",

                "file":
                    str(
                        output_file
                        .relative_to(ROOT)
                    ),
            }
        )


    manifest = {
        "experiment":
            "N1_FIXEDTIME_SPLIT_CALIBRATION",

        "cycle_s":
            CYCLE_S,

        "total_green_s":
            TOTAL_GREEN_S,

        "yellow_s":
            YELLOW_S,

        "all_red_s":
            ALL_RED_S,

        "offset_strategy":
            "SYNC_0",

        "candidates":
            candidates,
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
    print("=" * 65)
    print("FIXED-TIME SPLIT CANDIDATES")
    print("=" * 65)

    for candidate in candidates:

        print(
            f"{candidate['candidate']:18s} "
            f"EW={candidate['ew_green_s']:2d}s  "
            f"NS={candidate['ns_green_s']:2d}s  "
            f"C={candidate['cycle_s']}s"
        )

    print()
    print(
        f"Generated programs: "
        f"{len(candidates)}"
    )

    print(
        f"Manifest: "
        f"{MANIFEST_FILE}"
    )


if __name__ == "__main__":
    main()