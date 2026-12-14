from dataclasses import dataclass


# =========================================================
# CANONICAL LEVEL SETS
# =========================================================

D_LEVELS = (
    "D0",
    "D1",
    "D2",
    "D3",
    "D4",
)


A_LEVELS = (
    "AW2",
    "AW1",
    "A0",
    "AE1",
    "AE2",
)


T_LEVELS = (
    "TL2",
    "TL1",
    "T0",
    "TR1",
    "TR2",
)


C_LEVELS = (
    "C0",
    "C1",
    "C2",
    "C3",
    "C4",
)


P_LEVELS = (
    "P0",
    "P1",
    "P2",
    "P3",
    "P4",
)


LEVEL_SETS = {
    "D": D_LEVELS,
    "A": A_LEVELS,
    "T": T_LEVELS,
    "C": C_LEVELS,
    "P": P_LEVELS,
}


# =========================================================
# CANONICAL ORDER
# =========================================================

STRESS_VECTOR_ORDER = (
    "D",
    "A",
    "T",
    "C",
    "P",
)


DEMAND_OPERATOR_ORDER = (
    "D",
    "A",
    "T",
    "P",
)


INFRASTRUCTURE_OPERATORS = (
    "C",
)


# =========================================================
# NEUTRAL VECTOR
# =========================================================

NEUTRAL_LEVELS = {
    "D": "D0",
    "A": "A0",
    "T": "T0",
    "C": "C0",
    "P": "P0",
}


# =========================================================
# NORMALIZED COORDINATES
# =========================================================

NORMALIZED_COORDINATES = {

    "D": {
        "D0": 0.00,
        "D1": 0.25,
        "D2": 0.50,
        "D3": 0.75,
        "D4": 1.00,
    },

    "A": {
        "AW2": -1.00,
        "AW1": -0.50,
        "A0": 0.00,
        "AE1": 0.50,
        "AE2": 1.00,
    },

    "T": {
        "TL2": -1.00,
        "TL1": -0.50,
        "T0": 0.00,
        "TR1": 0.50,
        "TR2": 1.00,
    },

    "C": {
        "C0": 0.00,
        "C1": 0.25,
        "C2": 0.50,
        "C3": 0.75,
        "C4": 1.00,
    },

    "P": {
        "P0": 0.00,
        "P1": 0.25,
        "P2": 0.50,
        "P3": 0.75,
        "P4": 1.00,
    },
}


# =========================================================
# ERROR
# =========================================================

class CompositionContractError(
    ValueError
):
    pass


# =========================================================
# SCENARIO VECTOR
# =========================================================

@dataclass(
    frozen=True
)
class ScenarioVector:

    D: str
    A: str
    T: str
    C: str
    P: str

    def __post_init__(
        self
    ):

        values = {
            "D": self.D,
            "A": self.A,
            "T": self.T,
            "C": self.C,
            "P": self.P,
        }

        for dimension in (
            STRESS_VECTOR_ORDER
        ):

            level = values[
                dimension
            ]

            if (
                level
                not in
                LEVEL_SETS[
                    dimension
                ]
            ):

                raise CompositionContractError(
                    f"Invalid {dimension} "
                    f"level: {level!r}. "
                    f"Allowed values: "
                    f"{LEVEL_SETS[dimension]}"
                )

    # -----------------------------------------------------
    # Canonical ID
    # -----------------------------------------------------

    @property
    def scenario_id(
        self
    ):

        return (
            f"{self.D}_"
            f"{self.A}_"
            f"{self.T}_"
            f"{self.C}_"
            f"{self.P}"
        )

    # -----------------------------------------------------
    # Dict representation
    # -----------------------------------------------------

    def as_dict(
        self
    ):

        return {
            "D": self.D,
            "A": self.A,
            "T": self.T,
            "C": self.C,
            "P": self.P,
        }

    # -----------------------------------------------------
    # Normalized vector
    # -----------------------------------------------------

    def normalized(
        self
    ):

        levels = (
            self.as_dict()
        )

        return {
            f"z_{dimension}":
                NORMALIZED_COORDINATES[
                    dimension
                ][
                    levels[
                        dimension
                    ]
                ]

            for dimension
            in STRESS_VECTOR_ORDER
        }

    # -----------------------------------------------------
    # Neutral check
    # -----------------------------------------------------

    @property
    def is_neutral(
        self
    ):

        return (
            self.as_dict()
            ==
            NEUTRAL_LEVELS
        )

    # -----------------------------------------------------
    # Active dimensions
    # -----------------------------------------------------

    @property
    def active_dimensions(
        self
    ):

        levels = (
            self.as_dict()
        )

        return tuple(
            dimension

            for dimension
            in STRESS_VECTOR_ORDER

            if (
                levels[
                    dimension
                ]
                !=
                NEUTRAL_LEVELS[
                    dimension
                ]
            )
        )

    # -----------------------------------------------------
    # Dimensionality
    # -----------------------------------------------------

    @property
    def stress_dimension_count(
        self
    ):

        return len(
            self.active_dimensions
        )


# =========================================================
# PARSER
# =========================================================

def parse_scenario_id(
    scenario_id,
):

    parts = scenario_id.split(
        "_"
    )

    if len(
        parts
    ) != 5:

        raise CompositionContractError(
            f"Invalid scenario ID "
            f"{scenario_id!r}. "
            f"Expected exactly five "
            f"underscore-separated levels."
        )

    return ScenarioVector(
        D=parts[0],
        A=parts[1],
        T=parts[2],
        C=parts[3],
        P=parts[4],
    )


# =========================================================
# NEUTRAL VECTOR FACTORY
# =========================================================

def neutral_scenario():

    return ScenarioVector(
        D="D0",
        A="A0",
        T="T0",
        C="C0",
        P="P0",
    )