from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "src"),
)


from genstress.controllers.maxpressure import (
    EW,
    NS,
    MaxPressureController,
    get_approach_groups,
)


def make_controller():

    turning = {
        "approaches": {

            "J2_J3": {
                "ratios": {
                    "J3_J4": 1.0,
                }
            },

            "J4_J3": {
                "ratios": {
                    "J3_J2": 1.0,
                }
            },

            "N3_J3": {
                "ratios": {
                    "J3_S3": 1.0,
                }
            },

            "S3_J3": {
                "ratios": {
                    "J3_N3": 1.0,
                }
            },
        }
    }

    return MaxPressureController(
        turning,
        min_green_s=10,
        max_green_s=60,
    )


def test_j3_approach_groups():

    groups = (
        get_approach_groups(
            "J3"
        )
    )

    assert groups[EW] == (
        "J2_J3",
        "J4_J3",
    )

    assert groups[NS] == (
        "N3_J3",
        "S3_J3",
    )


def test_downstream_queue_reduces_pressure():

    controller = (
        make_controller()
    )

    queues = {
        "J2_J3": 10,
        "J3_J4": 4,
    }

    pressure = (
        controller
        .approach_pressure(
            "J2_J3",
            queues,
        )
    )

    assert pressure == 6


def test_min_green_prevents_switch():

    controller = (
        make_controller()
    )

    queues = {
        "J2_J3": 10,
        "J4_J3": 10,
        "N3_J3": 0,
        "S3_J3": 0,
    }

    decision = controller.decide(
        junction_id="J3",
        current_action=NS,
        green_elapsed_s=5,
        queues=queues,
    )

    assert (
        decision.desired_action
        == NS
    )

    assert (
        decision.reason
        == "min_green"
    )


def test_pressure_switch_after_min_green():

    controller = (
        make_controller()
    )

    queues = {
        "J2_J3": 10,
        "J4_J3": 10,
        "N3_J3": 1,
        "S3_J3": 1,
    }

    decision = controller.decide(
        junction_id="J3",
        current_action=NS,
        green_elapsed_s=10,
        queues=queues,
    )

    assert (
        decision.desired_action
        == EW
    )

    assert (
        decision.reason
        == "pressure"
    )


def test_tie_keeps_current_phase():

    controller = (
        make_controller()
    )

    queues = {
        "J2_J3": 5,
        "J4_J3": 5,
        "N3_J3": 5,
        "S3_J3": 5,
    }

    decision = controller.decide(
        junction_id="J3",
        current_action=EW,
        green_elapsed_s=20,
        queues=queues,
    )

    assert (
        decision.desired_action
        == EW
    )

    assert (
        decision.reason
        == "keep"
    )


def test_max_green_forces_switch():

    controller = (
        make_controller()
    )

    queues = {
        "J2_J3": 20,
        "J4_J3": 20,
        "N3_J3": 0,
        "S3_J3": 0,
    }

    decision = controller.decide(
        junction_id="J3",
        current_action=EW,
        green_elapsed_s=60,
        queues=queues,
    )

    assert (
        decision.desired_action
        == NS
    )

    assert (
        decision.reason
        == "max_green"
    )