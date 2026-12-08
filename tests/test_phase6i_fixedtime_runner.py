from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]


sys.path.insert(
    0,
    str(
        ROOT
        / "src"
    ),
)


from genstress.simulation.fixedtime_runner import (
    EXPECTED_OFFSETS,
    EXPECTED_PHASE_DURATIONS,
    validate_c1_controller,
)


CONTROLLER_FILE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "controllers"
    / "C1_FIXEDTIME_v1.add.xml"
)


def test_c1_frozen_controller_exists():

    assert CONTROLLER_FILE.exists()


def test_c1_frozen_offsets():

    assert EXPECTED_OFFSETS == {
        "J1": 0,
        "J2": 29,
        "J3": 0,
        "J4": 29,
        "J5": 0,
        "J6": 29,
    }


def test_c1_frozen_phase_durations():

    assert EXPECTED_PHASE_DURATIONS == [
        40.0,
        3.0,
        1.0,
        10.0,
        3.0,
        1.0,
    ]


def test_c1_controller_validation():

    validate_c1_controller(
        CONTROLLER_FILE
    )