from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import math
import re
import shutil
import xml.etree.ElementTree as ET


from genstress.composition.contract import (
    T_LEVELS,
)

from genstress.composition.state import (
    CompositionState,
    DemandSnapshot,
    sha256_file,
)

from genstress.composition.operators.asymmetry import (
    build_route_schedule,
    describe_asymmetry,
    proportional_addition_allocation,
    proportional_removal_allocation,
    select_evenly,
)


# =========================================================
# ERROR
# =========================================================

class TurningStageError(
    RuntimeError
):
    pass


# =========================================================
# TURNING SEMANTICS
# =========================================================

TARGET_MOVEMENT = {
    "TL2": "LEFT",
    "TL1": "LEFT",
    "T0": None,
    "TR1": "RIGHT",
    "TR2": "RIGHT",
}


TRANSFER_FRACTION = {
    "TL2": 0.30,
    "TL1": 0.15,
    "T0": 0.00,
    "TR1": 0.15,
    "TR2": 0.30,
}


MOVEMENTS = (
    "LEFT",
    "THROUGH",
    "RIGHT",
)


# =========================================================
# ROUTE PARSER
# =========================================================

TURN_RE = re.compile(
    r"^r_(.+?)_(left|through|right)_(.+)$",
    flags=re.IGNORECASE,
)


def parse_turning_route(
    route_id,
):

    match = TURN_RE.match(
        route_id
    )

    if match is None:

        raise TurningStageError(
            f"Cannot parse turning route "
            f"{route_id!r}."
        )

    return {
        "approach":
            match.group(1),

        "movement":
            match.group(2).upper(),

        "destination":
            match.group(3),
    }


# =========================================================
# ROUNDING
# =========================================================

def round_half_up(
    value,
):

    if value < 0:

        raise ValueError(
            "round_half_up expects "
            "non-negative values."
        )

    return int(
        math.floor(
            value
            + 0.5
        )
    )


# =========================================================
# DEMAND DESCRIPTION
# =========================================================

def describe_turning(
    file,
):

    root = (
        ET.parse(
            file
        )
        .getroot()
    )

    approach_movement = defaultdict(
        lambda: {
            "LEFT": 0,
            "THROUGH": 0,
            "RIGHT": 0,
        }
    )

    route_counts = defaultdict(
        lambda: {
            "LEFT": Counter(),
            "THROUGH": Counter(),
            "RIGHT": Counter(),
        }
    )

    global_movement = {
        "LEFT": 0,
        "THROUGH": 0,
        "RIGHT": 0,
    }

    for vehicle in root.findall(
        "vehicle"
    ):

        route_id = (
            vehicle.attrib.get(
                "route"
            )
        )

        if route_id is None:

            raise TurningStageError(
                "Stateful Turning Stress "
                "requires explicit route IDs."
            )

        parsed = (
            parse_turning_route(
                route_id
            )
        )

        approach = parsed[
            "approach"
        ]

        movement = parsed[
            "movement"
        ]

        approach_movement[
            approach
        ][
            movement
        ] += 1

        route_counts[
            approach
        ][
            movement
        ][
            route_id
        ] += 1

        global_movement[
            movement
        ] += 1

    approach_totals = {
        approach:
            sum(
                movements.values()
            )

        for approach, movements
        in approach_movement.items()
    }

    return {
        "approach_movement": {
            approach:
                dict(
                    movements
                )

            for approach, movements
            in approach_movement.items()
        },

        "route_counts": {
            approach: {
                movement:
                    Counter(
                        counts
                    )

                for movement, counts
                in movements.items()
            }

            for approach, movements
            in route_counts.items()
        },

        "approach_totals":
            approach_totals,

        "global":
            global_movement,

        "approach_count":
            len(
                approach_totals
            ),
    }


# =========================================================
# EXPECTED TURNING RESULT
# =========================================================

def expected_turning_counts(
    *,
    before,
    level,
):

    if level not in T_LEVELS:

        raise TurningStageError(
            f"Invalid Turning Stress "
            f"level {level!r}."
        )

    fraction = (
        TRANSFER_FRACTION[
            level
        ]
    )

    target = (
        TARGET_MOVEMENT[
            level
        ]
    )

    expected = {}

    total_transferred = 0

    for approach in sorted(
        before[
            "approach_movement"
        ]
    ):

        movements = (
            before[
                "approach_movement"
            ][
                approach
            ]
        )

        output = dict(
            movements
        )

        if target is not None:

            transfer = (
                round_half_up(
                    fraction
                    * movements[
                        "THROUGH"
                    ]
                )
            )

            if (
                transfer
                >=
                movements[
                    "THROUGH"
                ]
            ):

                raise TurningStageError(
                    f"{level} would exhaust "
                    f"THROUGH movement on "
                    f"approach {approach!r}."
                )

            output[
                "THROUGH"
            ] -= transfer

            output[
                target
            ] += transfer

            total_transferred += (
                transfer
            )

        expected[
            approach
        ] = output

    return (
        expected,
        total_transferred,
    )


# =========================================================
# ASSERT TURNING TARGET
# =========================================================

def verify_turning_target(
    *,
    before,
    after,
    level,
):

    expected, transferred = (
        expected_turning_counts(
            before=
                before,

            level=
                level,
        )
    )

    if (
        set(
            after[
                "approach_movement"
            ]
        )
        !=
        set(
            expected
        )
    ):

        raise TurningStageError(
            "Approach set changed "
            "during Turning Stress."
        )

    for approach in expected:

        if (
            after[
                "approach_movement"
            ][
                approach
            ]
            !=
            expected[
                approach
            ]
        ):

            raise TurningStageError(
                f"Turning target mismatch "
                f"on approach "
                f"{approach!r}. "
                f"Expected "
                f"{expected[approach]}, "
                f"observed "
                f"{after['approach_movement'][approach]}."
            )

    return transferred


# =========================================================
# SELECT DONOR VEHICLES FOR ONE APPROACH
# =========================================================

def select_through_donors(
    *,
    root,
    approach,
    transfer_count,
):

    groups = defaultdict(
        list
    )

    for vehicle in root.findall(
        "vehicle"
    ):

        route_id = (
            vehicle.attrib.get(
                "route"
            )
        )

        parsed = (
            parse_turning_route(
                route_id
            )
        )

        if (
            parsed[
                "approach"
            ]
            == approach
            and
            parsed[
                "movement"
            ]
            == "THROUGH"
        ):

            groups[
                route_id
            ].append(
                vehicle
            )

    counts = {
        route:
            len(
                vehicles
            )

        for route, vehicles
        in groups.items()
    }

    allocation = (
        proportional_removal_allocation(
            counts,
            transfer_count,
        )
    )

    selected = []

    for route in sorted(
        groups
    ):

        selected.extend(
            select_evenly(
                groups[
                    route
                ],
                allocation[
                    route
                ],
            )
        )

    selected.sort(
        key=lambda vehicle: (
            float(
                vehicle.attrib[
                    "depart"
                ]
            ),
            vehicle.attrib.get(
                "id",
                "",
            ),
        )
    )

    if (
        len(
            selected
        )
        != transfer_count
    ):

        raise TurningStageError(
            f"Donor selection mismatch "
            f"for approach {approach!r}."
        )

    return selected


# =========================================================
# RECEIVER ROUTES FOR ONE APPROACH
# =========================================================

def receiver_route_schedule(
    *,
    root,
    approach,
    movement,
    transfer_count,
):

    counts = Counter()

    for vehicle in root.findall(
        "vehicle"
    ):

        route_id = (
            vehicle.attrib.get(
                "route"
            )
        )

        parsed = (
            parse_turning_route(
                route_id
            )
        )

        if (
            parsed[
                "approach"
            ]
            == approach
            and
            parsed[
                "movement"
            ]
            == movement
        ):

            counts[
                route_id
            ] += 1

    if not counts:

        raise TurningStageError(
            f"No active {movement} routes "
            f"for approach {approach!r}."
        )

    allocation = (
        proportional_addition_allocation(
            counts,
            transfer_count,
        )
    )

    schedule = (
        build_route_schedule(
            allocation
        )
    )

    if (
        len(
            schedule
        )
        != transfer_count
    ):

        raise TurningStageError(
            f"Receiver route schedule "
            f"mismatch for approach "
            f"{approach!r}."
        )

    return schedule


# =========================================================
# CANONICAL PHASE 7B ARTIFACTS
# =========================================================

def canonical_a0_artifact(
    *,
    genstress_root,
):

    file = (
        Path(
            genstress_root
        )
        / "asymmetry"
        / "A0"
        / "demand_a0.rou.xml"
    )

    if not file.exists():

        raise FileNotFoundError(
            file
        )

    return file


def canonical_turning_artifact(
    *,
    genstress_root,
    level,
):

    if level not in T_LEVELS:

        raise TurningStageError(
            f"Invalid Turning Stress "
            f"level {level!r}."
        )

    file = (
        Path(
            genstress_root
        )
        / "turning"
        / level
        / (
            f"demand_"
            f"{level.lower()}"
            f".rou.xml"
        )
    )

    if not file.exists():

        raise FileNotFoundError(
            file
        )

    return file


# =========================================================
# RESULT
# =========================================================

@dataclass(frozen=True)
class TurningStageResult:

    level: str

    target_movement: str | None

    transfer_fraction: float

    transferred: int

    vehicle_count: int

    approach_count: int

    input_left: int

    input_through: int

    input_right: int

    output_left: int

    output_through: int

    output_right: int

    output_file: str

    output_sha256: str

    backward_equivalent: bool


# =========================================================
# APPLY TURNING STAGE
# =========================================================

def apply_turning_stage(
    *,
    state,
    level,
    output_file,
    genstress_root,
):

    if not isinstance(
        state,
        CompositionState,
    ):

        raise TypeError(
            "state must be a "
            "CompositionState."
        )

    if level not in T_LEVELS:

        raise TurningStageError(
            f"Invalid Turning Stress "
            f"level {level!r}."
        )

    # =====================================================
    # T MUST FOLLOW A
    # =====================================================

    if (
        state.current_stage
        != "A"
    ):

        raise TurningStageError(
            "Turning Stress must "
            "immediately follow A. "
            f"Current stage is "
            f"{state.current_stage!r}."
        )

    input_file = Path(
        state.current_demand_file
    )

    output_file = Path(
        output_file
    )

    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    before_snapshot = (
        DemandSnapshot.from_file(
            input_file
        )
    )

    before_turning = (
        describe_turning(
            input_file
        )
    )

    before_asymmetry = (
        describe_asymmetry(
            input_file
        )
    )

    # =====================================================
    # BACKWARD EQUIVALENCE
    #
    # D0 -> A0 -> Tk must reproduce the exact Phase 7B
    # Turning artifact.
    # =====================================================

    a0_file = (
        canonical_a0_artifact(
            genstress_root=
                genstress_root,
        )
    )

    if (
        sha256_file(
            input_file
        )
        ==
        sha256_file(
            a0_file
        )
    ):

        canonical = (
            canonical_turning_artifact(
                genstress_root=
                    genstress_root,

                level=
                    level,
            )
        )

        shutil.copy2(
            canonical,
            output_file,
        )

        if (
            sha256_file(
                output_file
            )
            !=
            sha256_file(
                canonical
            )
        ):

            raise TurningStageError(
                "Backward-equivalence "
                "copy failed."
            )

        after_turning = (
            describe_turning(
                output_file
            )
        )

        after_asymmetry = (
            describe_asymmetry(
                output_file
            )
        )

        transferred = (
            verify_turning_target(
                before=
                    before_turning,

                after=
                    after_turning,

                level=
                    level,
            )
        )

        if (
            after_turning[
                "approach_totals"
            ]
            !=
            before_turning[
                "approach_totals"
            ]
        ):

            raise TurningStageError(
                "Canonical Turning artifact "
                "does not preserve "
                "approach totals."
            )

        if (
            after_asymmetry[
                "eastbound"
            ]
            !=
            before_asymmetry[
                "eastbound"
            ]
            or
            after_asymmetry[
                "westbound"
            ]
            !=
            before_asymmetry[
                "westbound"
            ]
            or
            after_asymmetry[
                "other"
            ]
            !=
            before_asymmetry[
                "other"
            ]
        ):

            raise TurningStageError(
                "Canonical Turning artifact "
                "does not preserve "
                "directional totals."
            )

        output_snapshot = (
            state.advance_demand(
                operator="T",
                output_file=
                    output_file,
            )
        )

        return TurningStageResult(
            level=
                level,

            target_movement=
                TARGET_MOVEMENT[
                    level
                ],

            transfer_fraction=
                TRANSFER_FRACTION[
                    level
                ],

            transferred=
                transferred,

            vehicle_count=
                output_snapshot.vehicle_count,

            approach_count=
                after_turning[
                    "approach_count"
                ],

            input_left=
                before_turning[
                    "global"
                ][
                    "LEFT"
                ],

            input_through=
                before_turning[
                    "global"
                ][
                    "THROUGH"
                ],

            input_right=
                before_turning[
                    "global"
                ][
                    "RIGHT"
                ],

            output_left=
                after_turning[
                    "global"
                ][
                    "LEFT"
                ],

            output_through=
                after_turning[
                    "global"
                ][
                    "THROUGH"
                ],

            output_right=
                after_turning[
                    "global"
                ][
                    "RIGHT"
                ],

            output_file=
                str(
                    output_file
                ),

            output_sha256=
                output_snapshot.sha256,

            backward_equivalent=
                True,
        )

    # =====================================================
    # STATEFUL PATH
    # =====================================================

    target_movement = (
        TARGET_MOVEMENT[
            level
        ]
    )

    fraction = (
        TRANSFER_FRACTION[
            level
        ]
    )

    # =====================================================
    # T0 = EXACT NO-OP
    # =====================================================

    if target_movement is None:

        shutil.copy2(
            input_file,
            output_file,
        )

    else:

        tree = ET.parse(
            input_file
        )

        root = tree.getroot()

        # -------------------------------------------------
        # Process each approach independently.
        # -------------------------------------------------

        for approach in sorted(
            before_turning[
                "approach_movement"
            ]
        ):

            through_count = (
                before_turning[
                    "approach_movement"
                ][
                    approach
                ][
                    "THROUGH"
                ]
            )

            transfer_count = (
                round_half_up(
                    fraction
                    * through_count
                )
            )

            if transfer_count == 0:

                continue

            if (
                transfer_count
                >=
                through_count
            ):

                raise TurningStageError(
                    f"{level} would exhaust "
                    f"THROUGH demand on "
                    f"{approach!r}."
                )

            donors = (
                select_through_donors(
                    root=
                        root,

                    approach=
                        approach,

                    transfer_count=
                        transfer_count,
                )
            )

            receivers = (
                receiver_route_schedule(
                    root=
                        root,

                    approach=
                        approach,

                    movement=
                        target_movement,

                    transfer_count=
                        transfer_count,
                )
            )

            # ---------------------------------------------
            # Only route changes.
            #
            # Vehicle IDs and depart times remain intact.
            # ---------------------------------------------

            for (
                vehicle,
                route_id,
            ) in zip(
                donors,
                receivers,
            ):

                vehicle.set(
                    "route",
                    route_id,
                )

        ET.indent(
            root,
            space="    ",
        )

        tree.write(
            output_file,
            encoding="UTF-8",
            xml_declaration=True,
        )

    # =====================================================
    # INDEPENDENT POST-AUDIT
    # =====================================================

    after_snapshot = (
        DemandSnapshot.from_file(
            output_file
        )
    )

    after_turning = (
        describe_turning(
            output_file
        )
    )

    after_asymmetry = (
        describe_asymmetry(
            output_file
        )
    )

    transferred = (
        verify_turning_target(
            before=
                before_turning,

            after=
                after_turning,

            level=
                level,
        )
    )

    # Total demand.

    if (
        after_snapshot.vehicle_count
        != before_snapshot.vehicle_count
    ):

        raise TurningStageError(
            "Turning Stress changed "
            "total demand."
        )

    # IDs.

    if (
        after_snapshot.vehicle_ids
        != before_snapshot.vehicle_ids
    ):

        raise TurningStageError(
            "Turning Stress changed "
            "vehicle IDs."
        )

    # Exact departure times.

    if (
        after_snapshot.departures_by_id
        != before_snapshot.departures_by_id
    ):

        raise TurningStageError(
            "Turning Stress changed "
            "vehicle departures."
        )

    # Active routes.

    if (
        after_snapshot.active_routes
        != before_snapshot.active_routes
    ):

        raise TurningStageError(
            "Turning Stress changed "
            "active route support."
        )

    # Approach totals.

    if (
        after_turning[
            "approach_totals"
        ]
        !=
        before_turning[
            "approach_totals"
        ]
    ):

        raise TurningStageError(
            "Turning Stress changed "
            "approach totals."
        )

    # Directional asymmetry must survive T.

    for key in (
        "eastbound",
        "westbound",
        "other",
    ):

        if (
            after_asymmetry[
                key
            ]
            !=
            before_asymmetry[
                key
            ]
        ):

            raise TurningStageError(
                "Turning Stress destroyed "
                f"Asymmetry invariant: {key}."
            )

    # =====================================================
    # ADVANCE STATE
    # =====================================================

    state.advance_demand(
        operator="T",
        output_file=
            output_file,
    )

    return TurningStageResult(
        level=
            level,

        target_movement=
            target_movement,

        transfer_fraction=
            fraction,

        transferred=
            transferred,

        vehicle_count=
            after_snapshot.vehicle_count,

        approach_count=
            after_turning[
                "approach_count"
            ],

        input_left=
            before_turning[
                "global"
            ][
                "LEFT"
            ],

        input_through=
            before_turning[
                "global"
            ][
                "THROUGH"
            ],

        input_right=
            before_turning[
                "global"
            ][
                "RIGHT"
            ],

        output_left=
            after_turning[
                "global"
            ][
                "LEFT"
            ],

        output_through=
            after_turning[
                "global"
            ][
                "THROUGH"
            ],

        output_right=
            after_turning[
                "global"
            ][
                "RIGHT"
            ],

        output_file=
            str(
                output_file
            ),

        output_sha256=
            after_snapshot.sha256,

        backward_equivalent=
            False,
    )