from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import math
import shutil
import xml.etree.ElementTree as ET


from genstress.composition.contract import (
    A_LEVELS,
)

from genstress.composition.state import (
    CompositionState,
    DemandSnapshot,
    sha256_file,
)


# =========================================================
# ERROR
# =========================================================

class AsymmetryStageError(
    RuntimeError
):
    pass


# =========================================================
# TARGET ASYMMETRY INDEX
# =========================================================

TARGET_INDEX = {
    "AW2": -0.30,
    "AW1": -0.15,
    "A0": 0.00,
    "AE1": 0.15,
    "AE2": 0.30,
}


# =========================================================
# DIRECTION LABELS
# =========================================================

EASTBOUND = "EASTBOUND"
WESTBOUND = "WESTBOUND"
OTHER = "OTHER"


# =========================================================
# RESULT
# =========================================================

@dataclass(frozen=True)
class AsymmetryStageResult:

    level: str

    target_index: float

    input_eastbound: int

    input_westbound: int

    input_other: int

    output_eastbound: int

    output_westbound: int

    output_other: int

    transferred: int

    realized_index: float

    vehicle_count: int

    route_group_count: int

    output_file: str

    output_sha256: str

    backward_equivalent: bool


# =========================================================
# ROUTE DEFINITIONS
# =========================================================

def route_definitions(
    root,
):

    definitions = {}

    for route in root.findall(
        "route"
    ):

        route_id = route.attrib.get(
            "id"
        )

        edges = (
            route.attrib.get(
                "edges",
                ""
            )
            .split()
        )

        if (
            route_id is not None
            and edges
        ):

            definitions[
                route_id
            ] = edges

    return definitions


# =========================================================
# ROUTE DIRECTION
# =========================================================

def classify_route_direction(
    route_id,
    definitions,
):

    if route_id not in definitions:

        raise AsymmetryStageError(
            f"Unknown route id "
            f"{route_id!r}."
        )

    first_edge = (
        definitions[
            route_id
        ][0]
    )

    if first_edge == "W_J1":

        return EASTBOUND

    if first_edge == "E_J6":

        return WESTBOUND

    return OTHER


# =========================================================
# DEMAND DESCRIPTION
# =========================================================

def describe_asymmetry(
    file,
):

    root = (
        ET.parse(
            file
        )
        .getroot()
    )

    definitions = route_definitions(
        root
    )

    counts = {
        EASTBOUND: 0,
        WESTBOUND: 0,
        OTHER: 0,
    }

    route_counts = {
        EASTBOUND:
            Counter(),

        WESTBOUND:
            Counter(),

        OTHER:
            Counter(),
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

            raise AsymmetryStageError(
                "Stateful Asymmetry Stress "
                "requires explicit route IDs."
            )

        direction = (
            classify_route_direction(
                route_id,
                definitions,
            )
        )

        counts[
            direction
        ] += 1

        route_counts[
            direction
        ][
            route_id
        ] += 1

    arterial = (
        counts[
            EASTBOUND
        ]
        +
        counts[
            WESTBOUND
        ]
    )

    if arterial <= 0:

        raise AsymmetryStageError(
            "No arterial E/W demand "
            "found."
        )

    index = (
        (
            counts[
                EASTBOUND
            ]
            -
            counts[
                WESTBOUND
            ]
        )
        /
        arterial
    )

    return {
        "vehicle_count":
            sum(
                counts.values()
            ),

        "eastbound":
            counts[
                EASTBOUND
            ],

        "westbound":
            counts[
                WESTBOUND
            ],

        "other":
            counts[
                OTHER
            ],

        "arterial":
            arterial,

        "index":
            float(
                index
            ),

        "route_counts":
            route_counts,
    }


# =========================================================
# INTEGER TARGET
# =========================================================

def round_half_up(
    value,
):

    if value < 0:

        raise ValueError(
            "round_half_up expects "
            "a non-negative value."
        )

    return int(
        math.floor(
            value
            + 0.5
        )
    )


def target_direction_counts(
    *,
    arterial_count,
    target_index,
):

    if arterial_count <= 0:

        raise ValueError(
            "arterial_count must be > 0."
        )

    if not (
        -1.0
        <= target_index
        <= 1.0
    ):

        raise ValueError(
            "target_index must be "
            "within [-1, 1]."
        )

    ideal_eastbound = (
        (
            1.0
            + target_index
        )
        * arterial_count
        / 2.0
    )

    eastbound = (
        round_half_up(
            ideal_eastbound
        )
    )

    eastbound = max(
        0,
        min(
            arterial_count,
            eastbound,
        ),
    )

    westbound = (
        arterial_count
        -
        eastbound
    )

    return (
        eastbound,
        westbound,
    )


# =========================================================
# EVEN VEHICLE SELECTION
# =========================================================

def select_evenly(
    vehicles,
    number,
):

    if number <= 0:

        return []

    if number > len(
        vehicles
    ):

        raise AsymmetryStageError(
            "Requested more vehicles "
            "than available."
        )

    ordered = sorted(
        vehicles,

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
        ),
    )

    selected = []

    for index in range(
        number
    ):

        position = int(
            math.floor(
                (
                    index
                    + 0.5
                )
                * len(
                    ordered
                )
                / number
            )
        )

        position = min(
            position,
            len(
                ordered
            )
            - 1,
        )

        selected.append(
            ordered[
                position
            ]
        )

    if (
        len(
            {
                id(vehicle)
                for vehicle
                in selected
            }
        )
        != number
    ):

        raise AsymmetryStageError(
            "Vehicle selection "
            "produced duplicates."
        )

    return selected


# =========================================================
# DONOR ALLOCATION
# =========================================================

def proportional_removal_allocation(
    counts,
    total,
):
    """
    Allocate removals proportionally while retaining
    at least one vehicle on every currently active
    donor route.
    """

    if total < 0:

        raise ValueError(
            "total must be >= 0"
        )

    if total == 0:

        return {
            route: 0
            for route
            in counts
        }

    population = sum(
        counts.values()
    )

    capacities = {
        route:
            max(
                0,
                count - 1,
            )

        for route, count
        in counts.items()
    }

    if (
        sum(
            capacities.values()
        )
        < total
    ):

        raise AsymmetryStageError(
            "Requested asymmetry would "
            "eliminate donor route support."
        )

    ideal = {
        route:
            (
                total
                * count
                / population
            )

        for route, count
        in counts.items()
    }

    allocation = {
        route:
            min(
                int(
                    math.floor(
                        ideal[
                            route
                        ]
                    )
                ),
                capacities[
                    route
                ],
            )

        for route
        in counts
    }

    remaining = (
        total
        -
        sum(
            allocation.values()
        )
    )

    while remaining > 0:

        candidates = [
            route

            for route
            in counts

            if (
                allocation[
                    route
                ]
                <
                capacities[
                    route
                ]
            )
        ]

        if not candidates:

            raise AsymmetryStageError(
                "Unable to complete "
                "donor allocation."
            )

        candidates.sort(
            key=lambda route: (
                -(
                    ideal[
                        route
                    ]
                    -
                    allocation[
                        route
                    ]
                ),
                -counts[
                    route
                ],
                str(
                    route
                ),
            )
        )

        route = candidates[0]

        allocation[
            route
        ] += 1

        remaining -= 1

    return allocation


# =========================================================
# RECEIVER ALLOCATION
# =========================================================

def proportional_addition_allocation(
    counts,
    total,
):

    if total < 0:

        raise ValueError(
            "total must be >= 0"
        )

    if total == 0:

        return {
            route: 0
            for route
            in counts
        }

    population = sum(
        counts.values()
    )

    if population <= 0:

        raise AsymmetryStageError(
            "Receiver direction has "
            "no active routes."
        )

    ideal = {
        route:
            (
                total
                * count
                / population
            )

        for route, count
        in counts.items()
    }

    allocation = {
        route:
            int(
                math.floor(
                    ideal[
                        route
                    ]
                )
            )

        for route
        in counts
    }

    remaining = (
        total
        -
        sum(
            allocation.values()
        )
    )

    if remaining > 0:

        candidates = sorted(
            counts,

            key=lambda route: (
                -(
                    ideal[
                        route
                    ]
                    -
                    allocation[
                        route
                    ]
                ),
                -counts[
                    route
                ],
                str(
                    route
                ),
            ),
        )

        for route in candidates:

            if remaining <= 0:

                break

            allocation[
                route
            ] += 1

            remaining -= 1

    if (
        sum(
            allocation.values()
        )
        != total
    ):

        raise AsymmetryStageError(
            "Receiver allocation "
            "total mismatch."
        )

    return allocation


# =========================================================
# INTERLEAVED RECEIVER ROUTE SCHEDULE
# =========================================================

def build_route_schedule(
    allocation,
):

    total = sum(
        allocation.values()
    )

    if total == 0:

        return []

    routes = sorted(
        allocation
    )

    assigned = {
        route: 0
        for route
        in routes
    }

    schedule = []

    for position in range(
        total
    ):

        candidates = [
            route

            for route
            in routes

            if (
                assigned[
                    route
                ]
                <
                allocation[
                    route
                ]
            )
        ]

        if not candidates:

            raise AsymmetryStageError(
                "Route schedule "
                "terminated prematurely."
            )

        def deficit(route):

            desired = (
                allocation[
                    route
                ]
                * (
                    position
                    + 1
                )
                / total
            )

            return (
                desired
                -
                assigned[
                    route
                ]
            )

        candidates.sort(
            key=lambda route: (
                -deficit(
                    route
                ),
                -allocation[
                    route
                ],
                str(
                    route
                ),
            )
        )

        selected = (
            candidates[0]
        )

        schedule.append(
            selected
        )

        assigned[
            selected
        ] += 1

    return schedule


# =========================================================
# SELECT DONOR VEHICLES
# =========================================================

def select_donor_vehicles(
    *,
    root,
    definitions,
    donor_direction,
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

        if route_id is None:

            raise AsymmetryStageError(
                "Missing vehicle route ID."
            )

        direction = (
            classify_route_direction(
                route_id,
                definitions,
            )
        )

        if (
            direction
            == donor_direction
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

        raise AsymmetryStageError(
            "Selected donor count "
            "does not match transfer."
        )

    return selected


# =========================================================
# CANONICAL PHASE 7B ARTIFACTS
# =========================================================

def canonical_d0_artifact(
    *,
    genstress_root,
):

    file = (
        Path(
            genstress_root
        )
        / "demand"
        / "D0"
        / "demand_d0.rou.xml"
    )

    if not file.exists():

        raise FileNotFoundError(
            file
        )

    return file


def canonical_asymmetry_artifact(
    *,
    genstress_root,
    level,
):

    if level not in A_LEVELS:

        raise AsymmetryStageError(
            f"Invalid Asymmetry Stress "
            f"level {level!r}. "
            f"Allowed: {A_LEVELS}"
        )

    file = (
        Path(
            genstress_root
        )
        / "asymmetry"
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
# APPLY STATEFUL ASYMMETRY STAGE
# =========================================================

def apply_asymmetry_stage(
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

    if level not in A_LEVELS:

        raise AsymmetryStageError(
            f"Invalid Asymmetry Stress "
            f"level {level!r}."
        )

    # =====================================================
    # A MUST FOLLOW D
    # =====================================================

    if (
        state.current_stage
        != "D"
    ):

        raise AsymmetryStageError(
            "Asymmetry Stress must "
            "immediately follow D. "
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

    target_index = (
        TARGET_INDEX[
            level
        ]
    )

    # =====================================================
    # PHASE 7B BACKWARD EQUIVALENCE
    #
    # D0 -> Aj must reproduce the exact validated 7B Aj
    # artifact, including bytes and SHA256.
    # =====================================================

    d0_file = (
        canonical_d0_artifact(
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
            d0_file
        )
    ):

        canonical = (
            canonical_asymmetry_artifact(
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

            raise AsymmetryStageError(
                "Backward-equivalence "
                "copy failed."
            )

        before_description = (
            describe_asymmetry(
                input_file
            )
        )

        after_description = (
            describe_asymmetry(
                output_file
            )
        )

        target_eastbound, target_westbound = (
            target_direction_counts(
                arterial_count=
                    before_description[
                        "arterial"
                    ],

                target_index=
                    target_index,
            )
        )

        if (
            after_description[
                "eastbound"
            ]
            != target_eastbound
            or
            after_description[
                "westbound"
            ]
            != target_westbound
        ):

            raise AsymmetryStageError(
                "Canonical Phase 7B "
                "artifact does not match "
                "the composition contract."
            )

        output_snapshot = (
            state.advance_demand(
                operator="A",
                output_file=
                    output_file,
            )
        )

        return AsymmetryStageResult(
            level=
                level,

            target_index=
                target_index,

            input_eastbound=
                before_description[
                    "eastbound"
                ],

            input_westbound=
                before_description[
                    "westbound"
                ],

            input_other=
                before_description[
                    "other"
                ],

            output_eastbound=
                after_description[
                    "eastbound"
                ],

            output_westbound=
                after_description[
                    "westbound"
                ],

            output_other=
                after_description[
                    "other"
                ],

            transferred=
                abs(
                    after_description[
                        "eastbound"
                    ]
                    -
                    before_description[
                        "eastbound"
                    ]
                ),

            realized_index=
                after_description[
                    "index"
                ],

            vehicle_count=
                output_snapshot.vehicle_count,

            route_group_count=
                len(
                    output_snapshot.active_routes
                ),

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
    # STATEFUL PATH FOR D1-D4
    # =====================================================

    before_snapshot = (
        DemandSnapshot.from_file(
            input_file
        )
    )

    before_description = (
        describe_asymmetry(
            input_file
        )
    )

    arterial_count = (
        before_description[
            "arterial"
        ]
    )

    target_eastbound, target_westbound = (
        target_direction_counts(
            arterial_count=
                arterial_count,

            target_index=
                target_index,
        )
    )

    current_eastbound = (
        before_description[
            "eastbound"
        ]
    )

    current_westbound = (
        before_description[
            "westbound"
        ]
    )

    delta_eastbound = (
        target_eastbound
        -
        current_eastbound
    )

    transfer_count = abs(
        delta_eastbound
    )

    # =====================================================
    # NEUTRAL / ALREADY AT TARGET
    # =====================================================

    if transfer_count == 0:

        shutil.copy2(
            input_file,
            output_file,
        )

    # =====================================================
    # TRANSFER
    # =====================================================

    else:

        tree = ET.parse(
            input_file
        )

        root = tree.getroot()

        definitions = (
            route_definitions(
                root
            )
        )

        if delta_eastbound > 0:

            donor_direction = (
                WESTBOUND
            )

            receiver_direction = (
                EASTBOUND
            )

        else:

            donor_direction = (
                EASTBOUND
            )

            receiver_direction = (
                WESTBOUND
            )

        # -------------------------------------------------
        # Select donor vehicles while keeping every
        # donor route active.
        # -------------------------------------------------

        selected = (
            select_donor_vehicles(
                root=
                    root,

                definitions=
                    definitions,

                donor_direction=
                    donor_direction,

                transfer_count=
                    transfer_count,
            )
        )

        # -------------------------------------------------
        # Current receiver route distribution.
        # -------------------------------------------------

        receiver_counts = Counter()

        for vehicle in root.findall(
            "vehicle"
        ):

            route_id = (
                vehicle.attrib.get(
                    "route"
                )
            )

            direction = (
                classify_route_direction(
                    route_id,
                    definitions,
                )
            )

            if (
                direction
                == receiver_direction
            ):

                receiver_counts[
                    route_id
                ] += 1

        addition_allocation = (
            proportional_addition_allocation(
                receiver_counts,
                transfer_count,
            )
        )

        route_schedule = (
            build_route_schedule(
                addition_allocation
            )
        )

        if (
            len(
                route_schedule
            )
            != transfer_count
        ):

            raise AsymmetryStageError(
                "Receiver route schedule "
                "length mismatch."
            )

        # -------------------------------------------------
        # Reassign route IDs only.
        #
        # Vehicle id and departure remain untouched.
        # -------------------------------------------------

        for (
            vehicle,
            receiver_route,
        ) in zip(
            selected,
            route_schedule,
        ):

            vehicle.set(
                "route",
                receiver_route,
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
    # INDEPENDENT POST-CONDITION AUDIT
    # =====================================================

    after_snapshot = (
        DemandSnapshot.from_file(
            output_file
        )
    )

    after_description = (
        describe_asymmetry(
            output_file
        )
    )

    # Total vehicles must not change.

    if (
        after_snapshot.vehicle_count
        != before_snapshot.vehicle_count
    ):

        raise AsymmetryStageError(
            "Asymmetry Stress changed "
            "total demand."
        )

    # Vehicle identity must not change.

    if (
        after_snapshot.vehicle_ids
        != before_snapshot.vehicle_ids
    ):

        raise AsymmetryStageError(
            "Asymmetry Stress changed "
            "vehicle IDs."
        )

    # Exact per-vehicle departure times must survive.

    if (
        after_snapshot.departures_by_id
        != before_snapshot.departures_by_id
    ):

        raise AsymmetryStageError(
            "Asymmetry Stress changed "
            "departures."
        )

    # Active route support must survive.

    if (
        after_snapshot.active_routes
        != before_snapshot.active_routes
    ):

        raise AsymmetryStageError(
            "Asymmetry Stress changed "
            "active route support."
        )

    # OTHER traffic is untouched.

    if (
        after_description[
            "other"
        ]
        !=
        before_description[
            "other"
        ]
    ):

        raise AsymmetryStageError(
            "Asymmetry Stress changed "
            "OTHER traffic."
        )

    # E/W totals must hit their discrete target exactly.

    if (
        after_description[
            "eastbound"
        ]
        != target_eastbound
    ):

        raise AsymmetryStageError(
            "Eastbound target mismatch."
        )

    if (
        after_description[
            "westbound"
        ]
        != target_westbound
    ):

        raise AsymmetryStageError(
            "Westbound target mismatch."
        )

    # =====================================================
    # ADVANCE STATE
    # =====================================================

    state.advance_demand(
        operator="A",
        output_file=
            output_file,
    )

    # =====================================================
    # RESULT
    # =====================================================

    return AsymmetryStageResult(
        level=
            level,

        target_index=
            target_index,

        input_eastbound=
            current_eastbound,

        input_westbound=
            current_westbound,

        input_other=
            before_description[
                "other"
            ],

        output_eastbound=
            after_description[
                "eastbound"
            ],

        output_westbound=
            after_description[
                "westbound"
            ],

        output_other=
            after_description[
                "other"
            ],

        transferred=
            transfer_count,

        realized_index=
            after_description[
                "index"
            ],

        vehicle_count=
            after_snapshot.vehicle_count,

        route_group_count=
            len(
                after_snapshot.active_routes
            ),

        output_file=
            str(
                output_file
            ),

        output_sha256=
            after_snapshot.sha256,

        backward_equivalent=
            False,
    )