from pathlib import Path
import json
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

DETECTOR_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "detectors_e2.add.xml"
)

MANIFEST_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "e2_manifest.json"
)


def load_detectors():

    assert DETECTOR_FILE.exists()

    return ET.parse(
        DETECTOR_FILE
    ).getroot()


def load_manifest():

    assert MANIFEST_FILE.exists()

    with MANIFEST_FILE.open(
        encoding="utf-8"
    ) as file:

        return json.load(file)


def test_e2_detector_count():

    root = load_detectors()

    detectors = root.findall(
        "laneAreaDetector"
    )

    assert len(detectors) == 36


def test_e2_detector_ids_unique():

    root = load_detectors()

    ids = [
        detector.attrib["id"]
        for detector
        in root.findall(
            "laneAreaDetector"
        )
    ]

    assert len(ids) == len(
        set(ids)
    )


def test_e2_configuration():

    root = load_detectors()

    for detector in root.findall(
        "laneAreaDetector"
    ):

        assert float(
            detector.attrib["length"]
        ) == 150.0

        assert int(
            detector.attrib["period"]
        ) == 5

        assert float(
            detector.attrib[
                "timeThreshold"
            ]
        ) == 1.0

        assert float(
            detector.attrib[
                "speedThreshold"
            ]
        ) == 1.39

        assert float(
            detector.attrib[
                "jamThreshold"
            ]
        ) == 10.0


def test_e2_manifest():

    manifest = load_manifest()

    assert (
        manifest[
            "number_of_approaches"
        ]
        == 24
    )

    assert (
        manifest[
            "number_of_detectors"
        ]
        == 36
    )