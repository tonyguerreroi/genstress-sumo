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
)

from genstress.controllers.coord_maxpressure import (
    CoordinationAwareMaxPressureController,
    coordination_preference,
)


def make_turning_ratios():

    return {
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


def make_controller(weight):

    return (
        CoordinationAwareMaxPressureController(
            make_turning_ratios(),
            coordination_weight=weight,
            min_green_s=10.0,
            max_green_s=60.0,
        )
    )


def test_j1_coordination_windows():

    assert (
        coordination_preference(
            "J1",
            10.0,
        )
        == EW
    )

    assert (
        coordination_preference(
            "J1",
            42.0,
        )
        is None
    )

    assert (
        coordination_preference(
            "J1",
            48.0,
        )
        == NS
    )

    assert (
        coordination_preference(
            "J1",
            56.0,
        )
        is None
    )


def test_j2_uses_29_second_offset():

    # At t = 29, J2 is at the
    # beginning of its EW reference window.

    assert (
        coordination_preference(
            "J2",
            29.0,
        )
        == EW
    )


def test_lambda_zero_has_no_coordination_effect():

    controller = (
        make_controller(
            0.0
        )
    )

    queues = {
        "J2_J3": 4,
        "J4_J3": 0,

        "N3_J3": 6,
        "S3_J3": 0,
    }


    decision = controller.decide(
        junction_id="J3",
        current_action=EW,
        green_elapsed_s=10.0,
        queues=queues,
        sim_time_s=10.0,
    )


    assert (
        decision.desired_action
        == NS
    )


def test_coordination_can_hold_ew():

    controller = (
        make_controller(
            3.0
        )
    )

    queues = {
        "J2_J3": 4,
        "J4_J3": 0,

        "N3_J3": 6,
        "S3_J3": 0,
    }


    decision = controller.decide(
        junction_id="J3",
        current_action=EW,
        green_elapsed_s=10.0,
        queues=queues,
        sim_time_s=10.0,
    )


    assert (
        decision.pressure_ew
        == 4
    )

    assert (
        decision.pressure_ns
        == 6
    )

    assert (
        decision.score_ew
        == 7
    )

    assert (
        decision.score_ns
        == 6
    )

    assert (
        decision.desired_action
        == EW
    )


def test_pressure_can_override_coordination():

    controller = (
        make_controller(
            3.0
        )
    )

    queues = {
        "J2_J3": 4,
        "J4_J3": 0,

        "N3_J3": 10,
        "S3_J3": 0,
    }


    decision = controller.decide(
        junction_id="J3",
        current_action=EW,
        green_elapsed_s=10.0,
        queues=queues,
        sim_time_s=10.0,
    )


    assert (
        decision.score_ew
        == 7
    )

    assert (
        decision.score_ns
        == 10
    )

    assert (
        decision.desired_action
        == NS
    )


def test_max_green_still_forces_switch():

    controller = (
        make_controller(
            100.0
        )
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
        green_elapsed_s=60.0,
        queues=queues,
        sim_time_s=10.0,
    )


    assert (
        decision.desired_action
        == NS
    )

    assert (
        decision.reason
        == "max_green"
    )