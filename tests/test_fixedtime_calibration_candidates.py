from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

PROGRAM_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "calibration"
    / "fixedtime"
    / "programs"
)


EXPECTED = {
    "FT_EW20_NS30": (20, 30),
    "FT_EW25_NS25": (25, 25),
    "FT_EW30_NS20": (30, 20),
    "FT_EW35_NS15": (35, 15),
    "FT_EW40_NS10": (40, 10),
}


def test_five_candidates_exist():

    files = list(
        PROGRAM_DIR.glob(
            "*.add.xml"
        )
    )

    assert len(files) == 5


def test_candidate_programs():

    for (
        candidate_id,
        (ew_green, ns_green),
    ) in EXPECTED.items():

        file = (
            PROGRAM_DIR
            / f"{candidate_id}.add.xml"
        )

        assert file.exists()

        root = ET.parse(
            file
        ).getroot()

        tls_programs = root.findall(
            "tlLogic"
        )

        assert len(
            tls_programs
        ) == 6


        for tls in tls_programs:

            assert (
                tls.attrib["programID"]
                == candidate_id
            )

            assert float(
                tls.attrib["offset"]
            ) == 0


            phases = tls.findall(
                "phase"
            )

            assert len(phases) == 6


            durations = [
                float(
                    phase.attrib[
                        "duration"
                    ]
                )
                for phase in phases
            ]


            assert durations == [
                ew_green,
                3,
                1,
                ns_green,
                3,
                1,
            ]


            assert sum(
                durations
            ) == 58