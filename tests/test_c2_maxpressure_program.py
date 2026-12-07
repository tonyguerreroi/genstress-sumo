from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

PROGRAM_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "controllers"
    / "C2_MAXPRESSURE_v1.add.xml"
)


EXPECTED_STATES = [
    "rrrGGGgrrrGGGg",
    "rrryyyyrrryyyy",
    "rrrrrrrrrrrrrr",
    "GGgrrrrGGgrrrr",
    "yyyrrrryyyrrrr",
    "rrrrrrrrrrrrrr",
]


EXPECTED_DURATIONS = [
    1000,
    3,
    1,
    1000,
    3,
    1,
]


def test_c2_program_exists():

    assert PROGRAM_FILE.exists()


def test_c2_has_six_tls():

    root = ET.parse(
        PROGRAM_FILE
    ).getroot()

    tls = root.findall(
        "tlLogic"
    )

    assert len(tls) == 6


def test_c2_tls_structure():

    root = ET.parse(
        PROGRAM_FILE
    ).getroot()

    for tls in root.findall(
        "tlLogic"
    ):

        assert (
            tls.attrib["programID"]
            == "C2_MAXPRESSURE_v1"
        )

        phases = tls.findall(
            "phase"
        )

        assert len(phases) == 6

        states = [
            phase.attrib["state"]
            for phase in phases
        ]

        durations = [
            float(
                phase.attrib["duration"]
            )
            for phase in phases
        ]

        assert states == (
            EXPECTED_STATES
        )

        assert durations == (
            EXPECTED_DURATIONS
        )


def test_all_states_have_14_links():

    root = ET.parse(
        PROGRAM_FILE
    ).getroot()

    for tls in root.findall(
        "tlLogic"
    ):

        for phase in tls.findall(
            "phase"
        ):

            assert len(
                phase.attrib["state"]
            ) == 14