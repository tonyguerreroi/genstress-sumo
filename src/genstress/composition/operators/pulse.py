from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import math
import shutil
import xml.etree.ElementTree as ET


from genstress.composition.contract import (
    P_LEVELS,
)

from genstress.composition.state import (
    CompositionState,
    DemandSnapshot,
    sha256_file,
)

from genstress.composition.operators.asymmetry import (
    proportional_removal_allocation,
    select_evenly,
)


# =========================================================
# ERROR
# =========================================================

class PulseStageError(
    RuntimeError
):
    pass


# =========================================================
# SEMANTICS
# =========================================================

SHIFT_FRACTION = {
    "P0": 0.00,
    "P1": 0.15,
    "P2": 0.30,
    "P3": 0.45,
    "P4": 0.60,
}


PULSE_BEGIN_S = 600.0
PULSE_END_S = 900.0

SOURCE_BEGIN_S = 900.0
SOURCE_END_S = 1200.0

DEPART_QUANTUM_S = 0.5


# =========================================================
# RESULT
# =========================================================

@dataclass(frozen=True)
class PulseStageResult:

    level: str

    shift_fraction: float

    source_before: int

    source_after: int

    pulse_before: int

    pulse_after: int

    moved: int

    pulse_factor: float

    vehicle_count: int

    route_group_count: int

    output_file: str

    output_sha256: str

    backward_equivalent: bool


# =========================================================
# HELPERS
# =========================================================

def vehicle_depart(
    vehicle,
):

    try:

        return float(
            vehicle.attrib[
                "depart"
            ]
        )

    except KeyError as exc:

        raise PulseStageError(
            "Vehicle without depart."
        ) from exc


def vehicle_route(
    vehicle,
):

    route_id = (
        vehicle.attrib.get(
            "route"
        )
    )

    if route_id is None:

        raise PulseStageError(
            "Stateful Pulse Stress "
            "requires explicit route IDs."
        )

    return route_id


def vehicles_in_window(
    root,
    *,
    begin_s,
    end_s,
):

    return [
        vehicle

        for vehicle
        in root.findall(
            "vehicle"
        )

        if (
            begin_s
            <= vehicle_depart(
                vehicle
            )
            < end_s
        )
    ]


def route_support_in_window(
    root,
    *,
    begin_s,
    end_s,
):

    return {
        vehicle_route(
            vehicle
        )

        for vehicle
        in vehicles_in_window(
            root,
            begin_s=
                begin_s,
            end_s=
                end_s,
        )
    }


# =========================================================
# DESCRIPTION
# =========================================================

def describe_pulse(
    file,
):

    root = (
        ET.parse(
            file
        )
        .getroot()
    )

    vehicles = list(
        root.findall(
            "vehicle"
        )
    )

    pulse = (
        vehicles_in_window(
            root,
            begin_s=
                PULSE_BEGIN_S,
            end_s=
                PULSE_END_S,
        )
    )

    source = (
        vehicles_in_window(
            root,
            begin_s=
                SOURCE_BEGIN_S,
            end_s=
                SOURCE_END_S,
        )
    )

    route_counts = {}

    for vehicle in vehicles:

        route_id = (
            vehicle_route(
                vehicle
            )
        )

        route_counts[
            route_id
        ] = (
            route_counts.get(
                route_id,
                0,
            )
            + 1
        )

    return {
        "vehicles":
            len(
                vehicles
            ),

        "pulse_count":
            len(
                pulse
            ),

        "source_count":
            len(
                source
            ),

        "pulse_share":
            (
                len(
                    pulse
                )
                /
                len(
                    vehicles
                )
                if vehicles
                else 0.0
            ),

        "route_counts":
            route_counts,

        "source_route_support":
            route_support_in_window(
                root,
                begin_s=
                    SOURCE_BEGIN_S,
                end_s=
                    SOURCE_END_S,
            ),
    }


# =========================================================
# SELECT SOURCE VEHICLES
# =========================================================

def select_source_vehicles(
    *,
    root,
    moved_count,
):

    source = (
        vehicles_in_window(
            root,
            begin_s=
                SOURCE_BEGIN_S,
            end_s=
                SOURCE_END_S,
        )
    )

    groups = defaultdict(
        list
    )

    for vehicle in source:

        groups[
            vehicle_route(
                vehicle
            )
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
            moved_count,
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
            vehicle_depart(
                vehicle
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
        != moved_count
    ):

        raise PulseStageError(
            "Selected source count "
            "does not match requested "
            "pulse transfer."
        )

    return selected


# =========================================================
# TARGET DEPARTURES
# =========================================================

def pulse_departure_schedule(
    *,
    number,
):

    if number <= 0:

        return []

    width = (
        PULSE_END_S
        -
        PULSE_BEGIN_S
    )

    departures = []

    for index in range(
        number
    ):

        raw = (
            PULSE_BEGIN_S
            +
            (
                index
                + 0.5
            )
            * width
            / number
        )

        quantized = (
            round(
                raw
                /
                DEPART_QUANTUM_S
            )
            *
            DEPART_QUANTUM_S
        )

        quantized = max(
            PULSE_BEGIN_S,
            quantized,
        )

        if (
            quantized
            >=
            PULSE_END_S
        ):

            quantized = (
                PULSE_END_S
                -
                DEPART_QUANTUM_S
            )

        departures.append(
            float(
                quantized
            )
        )

    return departures


# =========================================================
# SORT VEHICLES BY DEPART
# =========================================================

def sort_vehicles(
    root,
):

    vehicles = list(
        root.findall(
            "vehicle"
        )
    )

    for vehicle in vehicles:

        root.remove(
            vehicle
        )

    vehicles.sort(
        key=lambda vehicle: (
            vehicle_depart(
                vehicle
            ),
            vehicle.attrib.get(
                "id",
                "",
            ),
        )
    )

    for vehicle in vehicles:

        root.append(
            vehicle
        )


# =========================================================
# CANONICAL PHASE 7B ARTIFACTS
# =========================================================

def canonical_t0_artifact(
    *,
    genstress_root,
):

    file = (
        Path(
            genstress_root
        )
        / "turning"
        / "T0"
        / "demand_t0.rou.xml"
    )

    if not file.exists():

        raise FileNotFoundError(
            file
        )

    return file


def canonical_pulse_artifact(
    *,
    genstress_root,
    level,
):

    if level not in P_LEVELS:

        raise PulseStageError(
            f"Invalid Pulse Stress "
            f"level {level!r}."
        )

    file = (
        Path(
            genstress_root
        )
        / "pulse"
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
# APPLY PULSE STAGE
# =========================================================

def apply_pulse_stage(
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

    if level not in P_LEVELS:

        raise PulseStageError(
            f"Invalid Pulse Stress "
            f"level {level!r}."
        )

    # =====================================================
    # P MUST FOLLOW T
    # =====================================================

    if (
        state.current_stage
        != "T"
    ):

        raise PulseStageError(
            "Pulse Stress must "
            "immediately follow T. "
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

    before = (
        describe_pulse(
            input_file
        )
    )

    fraction = (
        SHIFT_FRACTION[
            level
        ]
    )

    moved_count = int(
        math.floor(
            (
                fraction
                *
                before[
                    "source_count"
                ]
            )
            + 0.5
        )
    )

    # =====================================================
    # BACKWARD EQUIVALENCE
    #
    # D0 -> A0 -> T0 -> Pk must reproduce the exact
    # Phase 7B P artifact.
    # =====================================================

    t0_file = (
        canonical_t0_artifact(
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
            t0_file
        )
    ):

        canonical = (
            canonical_pulse_artifact(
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

            raise PulseStageError(
                "Backward-equivalence "
                "copy failed."
            )

        after = (
            describe_pulse(
                output_file
            )
        )

        expected_pulse = (
            before[
                "pulse_count"
            ]
            +
            moved_count
        )

        expected_source = (
            before[
                "source_count"
            ]
            -
            moved_count
        )

        if (
            after[
                "pulse_count"
            ]
            != expected_pulse
        ):

            raise PulseStageError(
                "Canonical P artifact has "
                "unexpected pulse count."
            )

        if (
            after[
                "source_count"
            ]
            != expected_source
        ):

            raise PulseStageError(
                "Canonical P artifact has "
                "unexpected source count."
            )

        output_snapshot = (
            state.advance_demand(
                operator="P",
                output_file=
                    output_file,
            )
        )

        pulse_factor = (
            after[
                "pulse_count"
            ]
            /
            before[
                "pulse_count"
            ]
            if before[
                "pulse_count"
            ]
            else float(
                "nan"
            )
        )

        return PulseStageResult(
            level=
                level,

            shift_fraction=
                fraction,

            source_before=
                before[
                    "source_count"
                ],

            source_after=
                after[
                    "source_count"
                ],

            pulse_before=
                before[
                    "pulse_count"
                ],

            pulse_after=
                after[
                    "pulse_count"
                ],

            moved=
                moved_count,

            pulse_factor=
                pulse_factor,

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
    # STATEFUL P0 = EXACT NO-OP
    # =====================================================

    if moved_count == 0:

        shutil.copy2(
            input_file,
            output_file,
        )

    # =====================================================
    # STATEFUL P1-P4
    # =====================================================

    else:

        tree = ET.parse(
            input_file
        )

        root = tree.getroot()

        source_support_before = (
            route_support_in_window(
                root,
                begin_s=
                    SOURCE_BEGIN_S,
                end_s=
                    SOURCE_END_S,
            )
        )

        selected = (
            select_source_vehicles(
                root=
                    root,

                moved_count=
                    moved_count,
            )
        )

        target_departures = (
            pulse_departure_schedule(
                number=
                    moved_count,
            )
        )

        for (
            vehicle,
            depart,
        ) in zip(
            selected,
            target_departures,
        ):

            vehicle.set(
                "depart",
                (
                    f"{depart:.3f}"
                    .rstrip("0")
                    .rstrip(".")
                ),
            )

        sort_vehicles(
            root
        )

        source_support_after = (
            route_support_in_window(
                root,
                begin_s=
                    SOURCE_BEGIN_S,
                end_s=
                    SOURCE_END_S,
            )
        )

        if (
            source_support_after
            !=
            source_support_before
        ):

            raise PulseStageError(
                "Pulse Stress changed "
                "source-window route "
                "support."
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
    # POST-AUDIT
    # =====================================================

    after_snapshot = (
        DemandSnapshot.from_file(
            output_file
        )
    )

    after = (
        describe_pulse(
            output_file
        )
    )

    # -----------------------------------------------------
    # Total demand
    # -----------------------------------------------------

    if (
        after_snapshot.vehicle_count
        != before_snapshot.vehicle_count
    ):

        raise PulseStageError(
            "Pulse Stress changed "
            "total demand."
        )

    # -----------------------------------------------------
    # Vehicle identities
    # -----------------------------------------------------

    if (
        after_snapshot.vehicle_ids
        != before_snapshot.vehicle_ids
    ):

        raise PulseStageError(
            "Pulse Stress changed "
            "vehicle IDs."
        )

    # -----------------------------------------------------
    # Exact global route counts
    # -----------------------------------------------------

    if (
        after_snapshot.route_counts
        != before_snapshot.route_counts
    ):

        raise PulseStageError(
            "Pulse Stress changed "
            "route counts."
        )

    # -----------------------------------------------------
    # Active route set
    # -----------------------------------------------------

    if (
        after_snapshot.active_routes
        != before_snapshot.active_routes
    ):

        raise PulseStageError(
            "Pulse Stress changed "
            "active route support."
        )

    # -----------------------------------------------------
    # Window counts
    # -----------------------------------------------------

    expected_pulse = (
        before[
            "pulse_count"
        ]
        +
        moved_count
    )

    expected_source = (
        before[
            "source_count"
        ]
        -
        moved_count
    )

    if (
        after[
            "pulse_count"
        ]
        != expected_pulse
    ):

        raise PulseStageError(
            "Pulse-window count mismatch."
        )

    if (
        after[
            "source_count"
        ]
        != expected_source
    ):

        raise PulseStageError(
            "Source-window count mismatch."
        )

    # =====================================================
    # VERIFY CHANGED DEPARTURES
    # =====================================================

    before_departures = (
        before_snapshot.departure_dict()
    )

    after_departures = (
        after_snapshot.departure_dict()
    )

    changed_ids = {
        vehicle_id

        for vehicle_id
        in before_snapshot.vehicle_ids

        if (
            before_departures[
                vehicle_id
            ]
            !=
            after_departures[
                vehicle_id
            ]
        )
    }

    if (
        len(
            changed_ids
        )
        != moved_count
    ):

        raise PulseStageError(
            "Unexpected number of "
            "changed departure times."
        )

    for vehicle_id in changed_ids:

        old_depart = (
            before_departures[
                vehicle_id
            ]
        )

        new_depart = (
            after_departures[
                vehicle_id
            ]
        )

        if not (
            SOURCE_BEGIN_S
            <= old_depart
            < SOURCE_END_S
        ):

            raise PulseStageError(
                "Pulse modified a vehicle "
                "outside the source window."
            )

        if not (
            PULSE_BEGIN_S
            <= new_depart
            < PULSE_END_S
        ):

            raise PulseStageError(
                "Moved vehicle does not "
                "end inside pulse window."
            )

    # =====================================================
    # ADVANCE STATE
    # =====================================================

    state.advance_demand(
        operator="P",
        output_file=
            output_file,
    )

    pulse_factor = (
        after[
            "pulse_count"
        ]
        /
        before[
            "pulse_count"
        ]
        if before[
            "pulse_count"
        ]
        else float(
            "nan"
        )
    )

    return PulseStageResult(
        level=
            level,

        shift_fraction=
            fraction,

        source_before=
            before[
                "source_count"
            ],

        source_after=
            after[
                "source_count"
            ],

        pulse_before=
            before[
                "pulse_count"
            ],

        pulse_after=
            after[
                "pulse_count"
            ],

        moved=
            moved_count,

        pulse_factor=
            pulse_factor,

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