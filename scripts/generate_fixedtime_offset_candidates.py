from pathlib import Path
import json
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

RESULTS_DIR = ROOT / "results"

SPLIT_SELECTION = (
    RESULTS_DIR
    / "fixedtime_split_selection.json"
)

CALIBRATION_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "calibration"
    / "fixedtime"
    / "offsets"
)

PROGRAM_DIR = (
    CALIBRATION_DIR
    / "programs"
)

MANIFEST_FILE = (
    CALIBRATION_DIR
    / "offset_candidates.json"
)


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


OFFSET_CANDIDATES = {
    "SYNC0": [
        0, 0, 0, 0, 0, 0
    ],

    "SYNC29": [
        29, 29, 29, 29, 29, 29
    ],

    "ALT_A": [
        0, 29, 0, 29, 0, 29
    ],

    "ALT_B": [
        29, 0, 29, 0, 29, 0
    ],
}


def main():

    with SPLIT_SELECTION.open(
        encoding="utf-8"
    ) as file:

        selection = json.load(file)


    winner = selection["winner"]

    ew_green = int(
        winner["ew_green_s"]
    )

    ns_green = int(
        winner["ns_green_s"]
    )


    assert (
        ew_green
        + ns_green
        + 2 * YELLOW_S
        + 2 * ALL_RED_S
        == CYCLE_S
    )


    PROGRAM_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )


    candidates = []


    for strategy, offsets in (
        OFFSET_CANDIDATES.items()
    ):

        candidate_id = (
            f"FT_EW{ew_green}"
            f"_NS{ns_green}"
            f"_{strategy}"
        )


        output_file = (
            PROGRAM_DIR
            / f"{candidate_id}.add.xml"
        )


        root = ET.Element(
            "additional"
        )


        for junction_id, offset in zip(
            JUNCTIONS,
            offsets,
        ):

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
                        str(offset),
                },
            )


            phases = [
                (
                    ew_green,
                    EW_GREEN_STATE,
                    "EW_GREEN",
                ),
                (
                    YELLOW_S,
                    EW_YELLOW_STATE,
                    "EW_YELLOW",
                ),
                (
                    ALL_RED_S,
                    ALL_RED_STATE,
                    "ALL_RED_1",
                ),
                (
                    ns_green,
                    NS_GREEN_STATE,
                    "NS_GREEN",
                ),
                (
                    YELLOW_S,
                    NS_YELLOW_STATE,
                    "NS_YELLOW",
                ),
                (
                    ALL_RED_S,
                    ALL_RED_STATE,
                    "ALL_RED_2",
                ),
            ]


            for (
                duration,
                state,
                name,
            ) in phases:

                ET.SubElement(
                    tls,
                    "phase",
                    {
                        "duration":
                            str(duration),

                        "state":
                            state,

                        "name":
                            name,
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

                "strategy":
                    strategy,

                "ew_green_s":
                    ew_green,

                "ns_green_s":
                    ns_green,

                "cycle_s":
                    CYCLE_S,

                "offsets_s":
                    dict(
                        zip(
                            JUNCTIONS,
                            offsets,
                        )
                    ),

                "file":
                    str(
                        output_file
                        .relative_to(ROOT)
                    ),
            }
        )


    travel_time = (
        400.0 / 13.89
    )


    manifest = {
        "experiment":
            "N1_FIXEDTIME_OFFSET_CALIBRATION",

        "selected_split": {
            "ew_green_s":
                ew_green,

            "ns_green_s":
                ns_green,
        },

        "cycle_s":
            CYCLE_S,

        "junction_spacing_m":
            400.0,

        "free_flow_speed_ms":
            13.89,

        "free_flow_travel_time_s":
            travel_time,

        "half_cycle_s":
            CYCLE_S / 2,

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
    print("=" * 72)
    print("FIXED-TIME OFFSET CANDIDATES")
    print("=" * 72)

    print(
        f"Green split : "
        f"EW={ew_green}s "
        f"NS={ns_green}s"
    )

    print(
        f"Cycle       : "
        f"{CYCLE_S}s"
    )

    print(
        f"Travel time : "
        f"{travel_time:.2f}s"
    )

    print(
        f"Half cycle  : "
        f"{CYCLE_S / 2:.2f}s"
    )


    print()

    for candidate in candidates:

        offsets = (
            candidate["offsets_s"]
        )

        print(
            f"{candidate['strategy']:8s} : "
            f"{list(offsets.values())}"
        )


    print()

    print(
        f"Programs generated: "
        f"{len(candidates)}"
    )


if __name__ == "__main__":
    main()