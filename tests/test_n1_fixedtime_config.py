from pathlib import Path
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]

CONFIG_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "N1_fixedtime_od0.sumocfg"
)


def load_config():

    assert CONFIG_FILE.exists()

    return ET.parse(
        CONFIG_FILE
    ).getroot()


def test_fixedtime_config_inputs():

    root = load_config()

    net_file = root.find(
        "./input/net-file"
    )

    route_file = root.find(
        "./input/route-files"
    )

    assert (
        net_file.attrib["value"]
        == "N1.net.xml"
    )

    assert (
        route_file.attrib["value"]
        == "demand_od0.rou.xml"
    )


def test_fixedtime_config_time():

    root = load_config()

    begin = root.find(
        "./time/begin"
    )

    end = root.find(
        "./time/end"
    )

    step = root.find(
        "./time/step-length"
    )

    assert float(
        begin.attrib["value"]
    ) == 0

    assert float(
        end.attrib["value"]
    ) == 2400

    assert float(
        step.attrib["value"]
    ) == 0.5


def test_fixedtime_seed():

    root = load_config()

    seed = root.find(
        "./random_number/seed"
    )

    assert int(
        seed.attrib["value"]
    ) == 17


def test_fixedtime_outputs():

    root = load_config()

    assert root.find(
        "./output/tripinfo-output"
    ) is not None

    assert root.find(
        "./output/summary-output"
    ) is not None

    assert root.find(
        "./output/statistic-output"
    ) is not None

    assert root.find(
        "./output/queue-output"
    ) is not None