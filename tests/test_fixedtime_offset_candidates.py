from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

PROGRAM_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "calibration"
    / "fixedtime"
    / "offsets"
    / "programs"
)


EXPECTED = {
    "FT_EW40_NS10_SYNC0":
        [0, 0, 0, 0, 0, 0],

    "FT_EW40_NS10_SYNC29":
        [29, 29, 29, 29, 29, 29],

    "FT_EW40_NS10_ALT_A":
        [0, 29, 0, 29, 0, 29],

    "FT_EW40_NS10_ALT_B":
        [29, 0, 29, 0, 29, 0],
}


def test_four_offset_candidates_exist():

    files = list(
        PROGRAM_DIR.glob(
            "*.add.xml"
        )
    )

    assert len(files) == 4


def test_offset_candidate_programs():

    for candidate_id, offsets in (
        EXPECTED.items()
    ):

        file = (
            PROGRAM_DIR
            / f"{candidate_id}.add.xml"
        )

        assert file.exists()

        root = ET.parse(
            file
        ).getroot()

        programs = root.findall(
            "tlLogic"
        )

        assert len(programs) == 6


        actual_offsets = []


        for program in programs:

            actual_offsets.append(
                int(
                    program.attrib[
                        "offset"
                    ]
                )
            )


            phases = program.findall(
                "phase"
            )


            durations = [
                float(
                    phase.attrib[
                        "duration"
                    ]
                )
                for phase in phases
            ]


            assert durations == [
                40,
                3,
                1,
                10,
                3,
                1,
            ]

            assert sum(
                durations
            ) == 58


        assert (
            actual_offsets
            == offsets
        )