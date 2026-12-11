from collections import Counter, defaultdict
from pathlib import Path

import hashlib
import json
import math
import shutil
import xml.etree.ElementTree as ET


# =========================================================
# EXCEPTION
# =========================================================

class PulseStressError(
    RuntimeError
):
    pass


# =========================================================
# HASH
# =========================================================

def sha256_file(
    file,
):

    file = Path(
        file
    )


    digest = hashlib.sha256()


    with file.open(
        "rb"
    ) as stream:

        for block in iter(
            lambda: stream.read(
                1024 * 1024
            ),
            b"",
        ):

            digest.update(
                block
            )


    return digest.hexdigest()


# =========================================================
# VEHICLE HELPERS
# =========================================================

def vehicle_depart(
    vehicle,
):

    value = vehicle.attrib.get(
        "depart"
    )


    if value is None:

        raise PulseStressError(
            f"Vehicle "
            f"{vehicle.attrib.get('id')} "
            f"has no depart attribute."
        )


    try:

        return float(
            value
        )

    except ValueError as exc:

        raise PulseStressError(
            f"Vehicle "
            f"{vehicle.attrib.get('id')} "
            f"has non-numeric depart="
            f"{value!r}."
        ) from exc


def vehicle_route_signature(
    vehicle,
):

    route_id = vehicle.attrib.get(
        "route"
    )


    if route_id is not None:

        return (
            "route_id:"
            + route_id
        )


    embedded = vehicle.find(
        "route"
    )


    if embedded is not None:

        return (
            "edges:"
            + embedded.attrib.get(
                "edges",
                "",
            )
        )


    return (
        "from:"
        + vehicle.attrib.get(
            "from",
            "",
        )
        + "|to:"
        + vehicle.attrib.get(
            "to",
            "",
        )
    )


# =========================================================
# DEMAND DESCRIPTION
# =========================================================

def vehicle_ids(
    root,
):

    ids = []


    for vehicle in root.findall(
        "vehicle"
    ):

        vehicle_id = vehicle.attrib.get(
            "id"
        )


        if vehicle_id is None:

            raise PulseStressError(
                "Every vehicle must have an id."
            )


        ids.append(
            vehicle_id
        )


    return ids


def route_counts(
    root,
):

    return Counter(
        vehicle_route_signature(
            vehicle
        )

        for vehicle
        in root.findall(
            "vehicle"
        )
    )


def active_route_set(
    root,
):

    return set(
        route_counts(
            root
        )
    )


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


def route_set_in_window(
    root,
    *,
    begin_s,
    end_s,
):

    return {
        vehicle_route_signature(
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
# EVEN TEMPORAL SELECTION
# =========================================================

def select_evenly(
    vehicles,
    number,
):

    if number <= 0:

        return []


    if not vehicles:

        raise PulseStressError(
            "Cannot select from empty "
            "vehicle group."
        )


    if number > len(
        vehicles
    ):

        raise PulseStressError(
            "Requested more unique vehicles "
            "than available."
        )


    ordered = sorted(
        vehicles,

        key=lambda vehicle: (
            vehicle_depart(
                vehicle
            ),
            vehicle.attrib.get(
                "id",
                "",
            ),
        ),
    )


    result = []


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


        result.append(
            ordered[
                position
            ]
        )


    # The selection formula should yield unique indices
    # whenever number <= population.

    if len(
        {
            id(vehicle)
            for vehicle
            in result
        }
    ) != number:

        raise PulseStressError(
            "Temporal selection produced "
            "duplicate vehicle references."
        )


    return result


# =========================================================
# ROUTE-PRESERVING REMOVAL ALLOCATION
# =========================================================

def proportional_removal_allocation(
    counts,
    total,
):
    """
    Select how many vehicles to move from each route
    appearing in the source window.

    At least one source-window vehicle is retained for
    every route originally active in that window.

    This is stronger than the global route-set invariant:
    the temporal source window also retains its original
    route support.
    """

    if total < 0:

        raise ValueError(
            "total must be >= 0"
        )


    if total == 0:

        return {
            key: 0
            for key in counts
        }


    population = sum(
        counts.values()
    )


    if population <= 0:

        raise PulseStressError(
            "Source window is empty."
        )


    capacities = {
        key:
            max(
                0,
                count - 1,
            )

        for key, count
        in counts.items()
    }


    available_capacity = sum(
        capacities.values()
    )


    if available_capacity < total:

        raise PulseStressError(
            "Requested pulse is too severe "
            "to preserve source-window "
            "route support. "
            f"Requested={total}, "
            f"capacity={available_capacity}."
        )


    ideal = {
        key:
            total
            * counts[
                key
            ]
            / population

        for key
        in counts
    }


    allocation = {
        key:
            min(
                int(
                    math.floor(
                        ideal[
                            key
                        ]
                    )
                ),
                capacities[
                    key
                ],
            )

        for key
        in counts
    }


    remaining = (
        total
        - sum(
            allocation.values()
        )
    )


    while remaining > 0:

        candidates = [
            key

            for key
            in counts

            if (
                allocation[
                    key
                ]
                <
                capacities[
                    key
                ]
            )
        ]


        if not candidates:

            raise PulseStressError(
                "Unable to complete "
                "route-preserving temporal "
                "redistribution."
            )


        candidates.sort(
            key=lambda key: (
                -(
                    ideal[
                        key
                    ]
                    -
                    allocation[
                        key
                    ]
                ),
                -counts[
                    key
                ],
                str(
                    key
                ),
            )
        )


        selected = (
            candidates[0]
        )


        allocation[
            selected
        ] += 1


        remaining -= 1


    if (
        sum(
            allocation.values()
        )
        != total
    ):

        raise PulseStressError(
            "Pulse allocation total mismatch."
        )


    for key in counts:

        if (
            counts[
                key
            ]
            -
            allocation[
                key
            ]
            < 1
        ):

            raise PulseStressError(
                "Pulse allocation eliminated "
                "a source-window route."
            )


    return allocation


# =========================================================
# SELECT VEHICLES TO MOVE
# =========================================================

def select_source_vehicles(
    source_vehicles,
    moved_count,
):

    if moved_count <= 0:

        return []


    route_groups = defaultdict(
        list
    )


    for vehicle in source_vehicles:

        signature = (
            vehicle_route_signature(
                vehicle
            )
        )


        route_groups[
            signature
        ].append(
            vehicle
        )


    counts = {
        route:
            len(
                vehicles
            )

        for route, vehicles
        in route_groups.items()
    }


    allocation = (
        proportional_removal_allocation(
            counts,
            moved_count,
        )
    )


    selected = []


    for route in sorted(
        route_groups
    ):

        number = allocation[
            route
        ]


        selected.extend(
            select_evenly(
                route_groups[
                    route
                ],
                number,
            )
        )


    if len(
        selected
    ) != moved_count:

        raise PulseStressError(
            "Selected source-vehicle count "
            "does not match requested count."
        )


    # Give the subsequent target-time mapping a stable
    # temporal order.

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


    return selected


# =========================================================
# PULSE DEPARTURE SCHEDULE
# =========================================================

def pulse_departure_schedule(
    *,
    number,
    begin_s,
    end_s,
    quantum_s,
):
    """
    Create deterministic departure times spread across
    the complete pulse window.

    The schedule forms a broad rectangular pulse rather
    than an instantaneous burst at one timestamp.
    """

    if number <= 0:

        return []


    if end_s <= begin_s:

        raise ValueError(
            "Pulse window end must be "
            "greater than begin."
        )


    if quantum_s <= 0:

        raise ValueError(
            "quantum_s must be > 0"
        )


    width = (
        end_s
        - begin_s
    )


    result = []


    for index in range(
        number
    ):

        raw = (
            begin_s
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
                / quantum_s
            )
            * quantum_s
        )


        # Defensive boundary protection.

        quantized = max(
            begin_s,
            quantized,
        )


        if quantized >= end_s:

            quantized = (
                end_s
                - quantum_s
            )


        result.append(
            float(
                quantized
            )
        )


    return result


# =========================================================
# SORT VEHICLES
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
# MAIN OPERATOR
# =========================================================

def generate_pulse_stress(
    *,
    baseline_file,
    output_file,
    level,
    stress_value,
    max_shift_fraction,
    pulse_begin_s,
    pulse_end_s,
    source_begin_s,
    source_end_s,
    depart_quantum_s=0.5,
    manifest_file=None,
):

    baseline_file = Path(
        baseline_file
    )


    output_file = Path(
        output_file
    )


    if manifest_file is not None:

        manifest_file = Path(
            manifest_file
        )


    # =====================================================
    # ARGUMENT VALIDATION
    # =====================================================

    if not (
        0.0
        <= stress_value
        <= 1.0
    ):

        raise ValueError(
            "stress_value must be "
            "within [0, 1]."
        )


    if not (
        0.0
        <= max_shift_fraction
        < 1.0
    ):

        raise ValueError(
            "max_shift_fraction must "
            "be within [0, 1)."
        )


    if (
        pulse_end_s
        <= pulse_begin_s
    ):

        raise ValueError(
            "Invalid pulse window."
        )


    if (
        source_end_s
        <= source_begin_s
    ):

        raise ValueError(
            "Invalid source window."
        )


    if (
        pulse_end_s
        > source_begin_s
    ):

        raise PulseStressError(
            "Pulse and source windows "
            "must not overlap in "
            "PulseStressOperator v1."
        )


    if not baseline_file.exists():

        raise FileNotFoundError(
            baseline_file
        )


    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    # =====================================================
    # BASELINE
    # =====================================================

    baseline_tree = ET.parse(
        baseline_file
    )


    baseline_root = (
        baseline_tree.getroot()
    )


    baseline_vehicles = list(
        baseline_root.findall(
            "vehicle"
        )
    )


    baseline_count = len(
        baseline_vehicles
    )


    if baseline_count == 0:

        raise PulseStressError(
            "PulseStressOperator requires "
            "explicit <vehicle> demand."
        )


    baseline_ids = set(
        vehicle_ids(
            baseline_root
        )
    )


    if len(
        baseline_ids
    ) != baseline_count:

        raise PulseStressError(
            "Baseline vehicle IDs "
            "are not unique."
        )


    baseline_routes = (
        route_counts(
            baseline_root
        )
    )


    baseline_route_set = set(
        baseline_routes
    )


    baseline_pulse_vehicles = (
        vehicles_in_window(
            baseline_root,
            begin_s=
                pulse_begin_s,
            end_s=
                pulse_end_s,
        )
    )


    baseline_source_vehicles = (
        vehicles_in_window(
            baseline_root,
            begin_s=
                source_begin_s,
            end_s=
                source_end_s,
        )
    )


    baseline_pulse_count = len(
        baseline_pulse_vehicles
    )


    baseline_source_count = len(
        baseline_source_vehicles
    )


    baseline_source_route_set = {
        vehicle_route_signature(
            vehicle
        )
        for vehicle
        in baseline_source_vehicles
    }


    shift_fraction = (
        max_shift_fraction
        * stress_value
    )


    moved_count = int(
        round(
            shift_fraction
            * baseline_source_count
        )
    )


    # =====================================================
    # P0
    # =====================================================

    if (
        stress_value <= 1e-12
        or moved_count == 0
    ):

        shutil.copy2(
            baseline_file,
            output_file,
        )


        moved_vehicle_ids = []


    # =====================================================
    # P1-P4
    # =====================================================

    else:

        tree = ET.parse(
            baseline_file
        )


        root = tree.getroot()


        source_vehicles = (
            vehicles_in_window(
                root,
                begin_s=
                    source_begin_s,
                end_s=
                    source_end_s,
            )
        )


        selected = (
            select_source_vehicles(
                source_vehicles,
                moved_count,
            )
        )


        target_departures = (
            pulse_departure_schedule(
                number=
                    moved_count,

                begin_s=
                    pulse_begin_s,

                end_s=
                    pulse_end_s,

                quantum_s=
                    depart_quantum_s,
            )
        )


        moved_vehicle_ids = []


        for (
            vehicle,
            target_depart,
        ) in zip(
            selected,
            target_departures,
        ):

            moved_vehicle_ids.append(
                vehicle.attrib[
                    "id"
                ]
            )


            vehicle.set(
                "depart",
                (
                    f"{target_depart:.3f}"
                    .rstrip("0")
                    .rstrip(".")
                ),
            )


        sort_vehicles(
            root
        )


        # =================================================
        # HARD INVARIANTS BEFORE WRITE
        # =================================================

        generated_vehicles = list(
            root.findall(
                "vehicle"
            )
        )


        if (
            len(
                generated_vehicles
            )
            != baseline_count
        ):

            raise PulseStressError(
                "Pulse Stress changed "
                "total vehicle count."
            )


        generated_ids = set(
            vehicle_ids(
                root
            )
        )


        if (
            generated_ids
            != baseline_ids
        ):

            raise PulseStressError(
                "Pulse Stress changed "
                "vehicle IDs."
            )


        generated_routes = (
            route_counts(
                root
            )
        )


        if (
            generated_routes
            != baseline_routes
        ):

            raise PulseStressError(
                "Pulse Stress changed "
                "route counts."
            )


        generated_source_route_set = (
            route_set_in_window(
                root,
                begin_s=
                    source_begin_s,
                end_s=
                    source_end_s,
            )
        )


        if (
            generated_source_route_set
            != baseline_source_route_set
        ):

            raise PulseStressError(
                "Pulse Stress changed "
                "source-window route support."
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
    # RE-READ OUTPUT
    # =====================================================

    generated_root = (
        ET.parse(
            output_file
        )
        .getroot()
    )


    generated_count = len(
        generated_root.findall(
            "vehicle"
        )
    )


    generated_ids = set(
        vehicle_ids(
            generated_root
        )
    )


    generated_routes = (
        route_counts(
            generated_root
        )
    )


    generated_route_set = set(
        generated_routes
    )


    generated_pulse_count = len(
        vehicles_in_window(
            generated_root,
            begin_s=
                pulse_begin_s,
            end_s=
                pulse_end_s,
        )
    )


    generated_source_count = len(
        vehicles_in_window(
            generated_root,
            begin_s=
                source_begin_s,
            end_s=
                source_end_s,
        )
    )


    generated_source_route_set = (
        route_set_in_window(
            generated_root,
            begin_s=
                source_begin_s,
            end_s=
                source_end_s,
        )
    )


    # =====================================================
    # FINAL HARD INVARIANTS
    # =====================================================

    if (
        generated_count
        != baseline_count
    ):

        raise PulseStressError(
            "Generated pulse file changed "
            "total demand."
        )


    if (
        generated_ids
        != baseline_ids
    ):

        raise PulseStressError(
            "Generated pulse file changed "
            "vehicle identity."
        )


    if (
        generated_routes
        != baseline_routes
    ):

        raise PulseStressError(
            "Generated pulse file changed "
            "route composition."
        )


    if (
        generated_route_set
        != baseline_route_set
    ):

        raise PulseStressError(
            "Generated pulse file changed "
            "active route set."
        )


    if (
        generated_pulse_count
        !=
        baseline_pulse_count
        + moved_count
    ):

        raise PulseStressError(
            "Pulse-window count mismatch."
        )


    if (
        generated_source_count
        !=
        baseline_source_count
        - moved_count
    ):

        raise PulseStressError(
            "Source-window count mismatch."
        )


    if (
        generated_source_route_set
        != baseline_source_route_set
    ):

        raise PulseStressError(
            "Source-window route support "
            "was not preserved."
        )


    # =====================================================
    # DERIVED METRICS
    # =====================================================

    pulse_share = (
        generated_pulse_count
        / generated_count
    )


    baseline_pulse_share = (
        baseline_pulse_count
        / baseline_count
    )


    pulse_factor = (
        generated_pulse_count
        / baseline_pulse_count
    )


    source_factor = (
        generated_source_count
        / baseline_source_count
    )


    # =====================================================
    # MANIFEST
    # =====================================================

    manifest = {
        "operator":
            "PulseStressOperator",

        "version":
            "1.0-development",

        "mechanism":
            "temporal_redistribution",

        "level":
            level,

        "stress_value":
            float(
                stress_value
            ),

        "max_shift_fraction":
            float(
                max_shift_fraction
            ),

        "realized_shift_fraction":
            float(
                moved_count
                / baseline_source_count
            ),

        "baseline_count":
            baseline_count,

        "generated_count":
            generated_count,

        "moved_count":
            moved_count,

        "moved_vehicle_ids":
            moved_vehicle_ids,

        "pulse_window": {
            "begin_s":
                float(
                    pulse_begin_s
                ),

            "end_s":
                float(
                    pulse_end_s
                ),

            "baseline_count":
                baseline_pulse_count,

            "generated_count":
                generated_pulse_count,

            "baseline_share":
                float(
                    baseline_pulse_share
                ),

            "generated_share":
                float(
                    pulse_share
                ),

            "pulse_factor":
                float(
                    pulse_factor
                ),
        },

        "source_window": {
            "begin_s":
                float(
                    source_begin_s
                ),

            "end_s":
                float(
                    source_end_s
                ),

            "baseline_count":
                baseline_source_count,

            "generated_count":
                generated_source_count,

            "source_factor":
                float(
                    source_factor
                ),

            "baseline_route_support":
                len(
                    baseline_source_route_set
                ),

            "generated_route_support":
                len(
                    generated_source_route_set
                ),
        },

        "depart_quantum_s":
            float(
                depart_quantum_s
            ),

        "vehicle_ids_preserved":
            (
                generated_ids
                == baseline_ids
            ),

        "route_counts_preserved":
            (
                generated_routes
                == baseline_routes
            ),

        "active_route_set_preserved":
            (
                generated_route_set
                == baseline_route_set
            ),

        "source_route_support_preserved":
            (
                generated_source_route_set
                ==
                baseline_source_route_set
            ),

        "baseline_route_groups":
            len(
                baseline_route_set
            ),

        "generated_route_groups":
            len(
                generated_route_set
            ),

        "baseline_sha256":
            sha256_file(
                baseline_file
            ),

        "output_sha256":
            sha256_file(
                output_file
            ),
    }


    if manifest_file is not None:

        manifest_file.parent.mkdir(
            parents=True,
            exist_ok=True,
        )


        with manifest_file.open(
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                manifest,
                file,
                indent=4,
            )


    return manifest