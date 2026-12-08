from dataclasses import dataclass

from genstress.controllers.maxpressure import (
    EW,
    NS,
    MaxPressureController,
)


# =========================================================
# C1 COORDINATION REFERENCE
# =========================================================

CYCLE_S = 58.0

EW_GREEN_END_S = 40.0
EW_TRANSITION_END_S = 44.0

NS_GREEN_END_S = 54.0


OFFSETS_S = {
    "J1": 0.0,
    "J2": 29.0,
    "J3": 0.0,
    "J4": 29.0,
    "J5": 0.0,
    "J6": 29.0,
}


# =========================================================
# DECISION
# =========================================================

@dataclass(frozen=True)
class CoordinationAwareDecision:

    desired_action: str

    pressure_ew: float
    pressure_ns: float

    score_ew: float
    score_ns: float

    coordination_preference: str | None

    reason: str


# =========================================================
# COORDINATION REFERENCE
# =========================================================

def coordination_preference(
    junction_id,
    sim_time_s,
):

    offset = OFFSETS_S[
        junction_id
    ]

    time_in_cycle = (
        (
            float(sim_time_s)
            - offset
        )
        % CYCLE_S
    )


    # ---------------------------------------------
    # Desired EW progression window
    # ---------------------------------------------

    if (
        0.0
        <= time_in_cycle
        < EW_GREEN_END_S
    ):

        return EW


    # ---------------------------------------------
    # EW yellow + all-red
    # ---------------------------------------------

    if (
        EW_GREEN_END_S
        <= time_in_cycle
        < EW_TRANSITION_END_S
    ):

        return None


    # ---------------------------------------------
    # Desired NS window
    # ---------------------------------------------

    if (
        EW_TRANSITION_END_S
        <= time_in_cycle
        < NS_GREEN_END_S
    ):

        return NS


    # ---------------------------------------------
    # NS yellow + all-red
    # ---------------------------------------------

    return None


# =========================================================
# COORDINATION-AWARE MAXPRESSURE
# =========================================================

class CoordinationAwareMaxPressureController(
    MaxPressureController
):

    def __init__(
        self,
        turning_ratios,
        *,
        coordination_weight,
        min_green_s=10.0,
        max_green_s=60.0,
        hysteresis=0.0,
    ):

        super().__init__(
            turning_ratios,
            min_green_s=min_green_s,
            max_green_s=max_green_s,
            hysteresis=hysteresis,
        )

        self.coordination_weight = float(
            coordination_weight
        )


    def decide(
        self,
        junction_id,
        current_action,
        green_elapsed_s,
        queues,
        sim_time_s,
    ):

        if current_action not in (
            EW,
            NS,
        ):

            raise ValueError(
                "current_action must be "
                "EW or NS"
            )


        (
            pressure_ew,
            pressure_ns,
        ) = self.phase_pressures(
            junction_id,
            queues,
        )


        preference = (
            coordination_preference(
                junction_id,
                sim_time_s,
            )
        )


        # ---------------------------------------------
        # Coordination scores
        # ---------------------------------------------

        score_ew = pressure_ew
        score_ns = pressure_ns


        if preference == EW:

            score_ew += (
                self.coordination_weight
            )

        elif preference == NS:

            score_ns += (
                self.coordination_weight
            )


        # ---------------------------------------------
        # Maximum-green protection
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

            return CoordinationAwareDecision(
                desired_action=desired,

                pressure_ew=pressure_ew,
                pressure_ns=pressure_ns,

                score_ew=score_ew,
                score_ns=score_ns,

                coordination_preference=
                    preference,

                reason="max_green",
            )


        # ---------------------------------------------
        # Minimum-green protection
        # ---------------------------------------------

        if (
            green_elapsed_s
            < self.min_green_s
        ):

            return CoordinationAwareDecision(
                desired_action=
                    current_action,

                pressure_ew=
                    pressure_ew,

                pressure_ns=
                    pressure_ns,

                score_ew=
                    score_ew,

                score_ns=
                    score_ns,

                coordination_preference=
                    preference,

                reason="min_green",
            )


        # ---------------------------------------------
        # Compare current vs alternative score
        # ---------------------------------------------

        if current_action == EW:

            current_score = (
                score_ew
            )

            alternative_score = (
                score_ns
            )

            alternative_action = NS

        else:

            current_score = (
                score_ns
            )

            alternative_score = (
                score_ew
            )

            alternative_action = EW


        if (
            alternative_score
            >
            current_score
            + self.hysteresis
        ):

            return CoordinationAwareDecision(
                desired_action=
                    alternative_action,

                pressure_ew=
                    pressure_ew,

                pressure_ns=
                    pressure_ns,

                score_ew=
                    score_ew,

                score_ns=
                    score_ns,

                coordination_preference=
                    preference,

                reason="coord_pressure",
            )


        return CoordinationAwareDecision(
            desired_action=
                current_action,

            pressure_ew=
                pressure_ew,

            pressure_ns=
                pressure_ns,

            score_ew=
                score_ew,

            score_ns=
                score_ns,

            coordination_preference=
                preference,

            reason="keep",
        )