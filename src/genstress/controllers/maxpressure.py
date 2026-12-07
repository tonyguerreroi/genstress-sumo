from dataclasses import dataclass
from pathlib import Path
import json


# =========================================================
# ACTIONS
# =========================================================

EW = "EW"
NS = "NS"


# =========================================================
# DECISION OBJECT
# =========================================================

@dataclass(frozen=True)
class MaxPressureDecision:

    desired_action: str

    pressure_ew: float
    pressure_ns: float

    reason: str


# =========================================================
# NETWORK STRUCTURE
# =========================================================

def get_approach_groups(junction_id):
    """
    Return the four incoming approaches of a junction.

    EW contains the two arterial approaches.
    NS contains the north/south approaches.
    """

    i = int(
        junction_id[1:]
    )

    if i == 1:

        west_in = "W_J1"

    else:

        west_in = (
            f"J{i - 1}_J{i}"
        )


    if i == 6:

        east_in = "E_J6"

    else:

        east_in = (
            f"J{i + 1}_J{i}"
        )


    north_in = (
        f"N{i}_J{i}"
    )

    south_in = (
        f"S{i}_J{i}"
    )


    return {
        EW: (
            west_in,
            east_in,
        ),

        NS: (
            north_in,
            south_in,
        ),
    }


# =========================================================
# MAX PRESSURE CONTROLLER
# =========================================================

class MaxPressureController:

    def __init__(
        self,
        turning_ratios,
        min_green_s=10.0,
        max_green_s=60.0,
        hysteresis=0.0,
    ):

        self.approaches = (
            turning_ratios[
                "approaches"
            ]
        )

        self.min_green_s = (
            float(min_green_s)
        )

        self.max_green_s = (
            float(max_green_s)
        )

        self.hysteresis = (
            float(hysteresis)
        )


    # -----------------------------------------------------
    # Factory
    # -----------------------------------------------------

    @classmethod
    def from_json(
        cls,
        file,
        **kwargs,
    ):

        file = Path(file)

        with file.open(
            encoding="utf-8"
        ) as handle:

            data = json.load(
                handle
            )

        return cls(
            data,
            **kwargs,
        )


    # -----------------------------------------------------
    # Approach pressure
    # -----------------------------------------------------

    def approach_pressure(
        self,
        incoming_edge,
        queues,
    ):
        """
        p_i =
            Q_i
            -
            sum_j(
                r_ij * Q_j
            )

        Boundary outgoing edges have Q_j = 0.
        """

        q_in = float(
            queues.get(
                incoming_edge,
                0.0,
            )
        )


        approach = (
            self.approaches[
                incoming_edge
            ]
        )


        downstream_queue = 0.0


        for (
            outgoing_edge,
            ratio,
        ) in approach[
            "ratios"
        ].items():

            q_out = float(
                queues.get(
                    outgoing_edge,
                    0.0,
                )
            )

            downstream_queue += (
                float(ratio)
                * q_out
            )


        return (
            q_in
            - downstream_queue
        )


    # -----------------------------------------------------
    # Phase pressures
    # -----------------------------------------------------

    def phase_pressures(
        self,
        junction_id,
        queues,
    ):

        groups = (
            get_approach_groups(
                junction_id
            )
        )


        pressure_ew = sum(
            self.approach_pressure(
                edge,
                queues,
            )
            for edge in groups[EW]
        )


        pressure_ns = sum(
            self.approach_pressure(
                edge,
                queues,
            )
            for edge in groups[NS]
        )


        return (
            pressure_ew,
            pressure_ns,
        )


    # -----------------------------------------------------
    # Decision
    # -----------------------------------------------------

    def decide(
        self,
        junction_id,
        current_action,
        green_elapsed_s,
        queues,
    ):

        if current_action not in (
            EW,
            NS,
        ):

            raise ValueError(
                "current_action must "
                "be EW or NS"
            )


        (
            pressure_ew,
            pressure_ns,
        ) = self.phase_pressures(
            junction_id,
            queues,
        )


        # ---------------------------------------------
        # Maximum green:
        # starvation protection
        # ---------------------------------------------

        if (
            green_elapsed_s
            >= self.max_green_s
        ):

            desired = (
                NS
                if current_action == EW
                else EW
            )

            return MaxPressureDecision(
                desired_action=desired,
                pressure_ew=pressure_ew,
                pressure_ns=pressure_ns,
                reason="max_green",
            )


        # ---------------------------------------------
        # Minimum green:
        # switching forbidden
        # ---------------------------------------------

        if (
            green_elapsed_s
            < self.min_green_s
        ):

            return MaxPressureDecision(
                desired_action=
                    current_action,

                pressure_ew=
                    pressure_ew,

                pressure_ns=
                    pressure_ns,

                reason="min_green",
            )


        # ---------------------------------------------
        # Normal MaxPressure decision
        # ---------------------------------------------

        if current_action == EW:

            current_pressure = (
                pressure_ew
            )

            alternative_pressure = (
                pressure_ns
            )

            alternative_action = NS

        else:

            current_pressure = (
                pressure_ns
            )

            alternative_pressure = (
                pressure_ew
            )

            alternative_action = EW


        if (
            alternative_pressure
            >
            current_pressure
            + self.hysteresis
        ):

            return MaxPressureDecision(
                desired_action=
                    alternative_action,

                pressure_ew=
                    pressure_ew,

                pressure_ns=
                    pressure_ns,

                reason="pressure",
            )


        # Tie or current phase is better

        return MaxPressureDecision(
            desired_action=
                current_action,

            pressure_ew=
                pressure_ew,

            pressure_ns=
                pressure_ns,

            reason="keep",
        )