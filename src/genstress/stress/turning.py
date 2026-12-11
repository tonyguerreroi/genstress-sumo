from collections import defaultdict
from copy import deepcopy
from pathlib import Path

import hashlib
import json
import math
import re
import shutil
import xml.etree.ElementTree as ET


LEFT = "LEFT"
THROUGH = "THROUGH"
RIGHT = "RIGHT"


class TurningStressError(
    RuntimeError
):
    pass


# =========================================================
# HASH
# =========================================================

def sha256_file(file):

    file = Path(file)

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
            digest.update(block)

    return digest.hexdigest()


# =========================================================
# DEPARTURE
# =========================================================

def vehicle_depart(vehicle):

    value = vehicle.attrib.get(
        "depart"
    )

    if value is None:

        raise TurningStressError(
            f"Vehicle "
            f"{vehicle.attrib.get('id')} "
            f"has no depart attribute."
        )

    try:

        return float(value)

    except ValueError as exc:

        raise TurningStressError(
            f"Non-numeric depart={value!r} "
            f"for vehicle "
            f"{vehicle.attrib.get('id')}."
        ) from exc


# =========================================================
# ROUTE SEMANTICS
# =========================================================

def parse_route_semantics(
    route_id,
):
    """
    Expected format:

        r_<approach>_<left|through|right>_<destination>

    Examples:

        r_S6_left_W
        r_E_right_N1
        r_S4_through_N4
    """

    if route_id is None:

        raise TurningStressError(
            "Vehicle does not reference "
            "a named route."
        )


    match = re.match(
        r"^r_(.+?)_(left|through|right)_(.+)$",
        route_id,
        flags=re.IGNORECASE,
    )


    if match is None:

        raise TurningStressError(
            f"Cannot classify route id "
            f"{route_id!r} as "
            f"LEFT/THROUGH/RIGHT."
        )


    approach = match.group(1)

    movement = (
        match.group(2)
        .upper()
    )

    destination = match.group(3)


    return {
        "approach":
            approach,

        "movement":
            movement,

        "destination":
            destination,
    }


def vehicle_semantics(
    vehicle,
):

    route_id = vehicle.attrib.get(
        "route"
    )


    return parse_route_semantics(
        route_id
    )


# =========================================================
# ROUTE SIGNATURE
# =========================================================

def vehicle_route_signature(
    vehicle,
):

    route_id = vehicle.attrib.get(
        "route"
    )


    if route_id is None:

        raise TurningStressError(
            f"Vehicle "
            f"{vehicle.attrib.get('id')} "
            f"does not use a named route."
        )


    return route_id


# =========================================================
# TEMPORAL SELECTION
# =========================================================

def select_evenly(
    vehicles,
    number,
):

    if number <= 0:

        return []


    if not vehicles:

        raise TurningStressError(
            "Cannot select from empty group."
        )


    ordered = sorted(
        vehicles,

        key=lambda vehicle: (
            vehicle_depart(vehicle),
            vehicle.attrib.get(
                "id",
                "",
            ),
        ),
    )


    result = []


    for index in range(number):

        position = int(
            math.floor(
                (
                    index
                    + 0.5
                )
                * len(ordered)
                / number
            )
        )


        position = min(
            position,
            len(ordered) - 1,
        )


        result.append(
            ordered[position]
        )


    return result


# =========================================================
# PROPORTIONAL ADDITION
# =========================================================

def proportional_allocation(
    counts,
    total,
):

    if total == 0:

        return {
            key: 0
            for key in counts
        }


    population = sum(
        counts.values()
    )


    if population <= 0:

        raise TurningStressError(
            "Cannot allocate additions "
            "over empty target movement."
        )


    exact = {
        key:
            total
            * count
            / population

        for key, count
        in counts.items()
    }


    allocation = {
        key:
            int(
                math.floor(
                    exact[key]
                )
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


    order = sorted(
        counts,

        key=lambda key: (
            -(
                exact[key]
                - allocation[key]
            ),
            -counts[key],
            str(key),
        ),
    )


    for key in order[:remaining]:

        allocation[key] += 1


    assert (
        sum(
            allocation.values()
        )
        == total
    )


    return allocation


# =========================================================
# PROPORTIONAL REMOVAL
# =========================================================

def proportional_removal_allocation(
    counts,
    total,
):
    """
    Remove vehicles proportionally while preserving
    at least one active vehicle in every THROUGH route.
    """

    if total == 0:

        return {
            key: 0
            for key in counts
        }


    population = sum(
        counts.values()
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


    if (
        sum(
            capacities.values()
        )
        < total
    ):

        raise TurningStressError(
            "Requested turning stress would "
            "eliminate an active THROUGH route."
        )


    ideal = {
        key:
            total
            * counts[key]
            / population

        for key
        in counts
    }


    allocation = {
        key:
            min(
                int(
                    math.floor(
                        ideal[key]
                    )
                ),
                capacities[key],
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
                allocation[key]
                <
                capacities[key]
            )
        ]


        if not candidates:

            raise TurningStressError(
                "Unable to complete "
                "route-preserving removal."
            )


        candidates.sort(
            key=lambda key: (
                -(
                    ideal[key]
                    - allocation[key]
                ),
                -counts[key],
                str(key),
            )
        )


        chosen = candidates[0]

        allocation[
            chosen
        ] += 1

        remaining -= 1


    return allocation


# =========================================================
# DEMAND DESCRIPTION
# =========================================================

def describe_demand(
    root,
):

    approach_movement = defaultdict(
        lambda: {
            LEFT: 0,
            THROUGH: 0,
            RIGHT: 0,
        }
    )


    route_counts = defaultdict(int)


    for vehicle in root.findall(
        "vehicle"
    ):

        semantics = vehicle_semantics(
            vehicle
        )


        approach = semantics[
            "approach"
        ]

        movement = semantics[
            "movement"
        ]


        approach_movement[
            approach
        ][
            movement
        ] += 1


        route_counts[
            vehicle_route_signature(
                vehicle
            )
        ] += 1


    return {
        "approach_movement":
            dict(
                approach_movement
            ),

        "route_counts":
            dict(
                route_counts
            ),
    }


# =========================================================
# DEPARTURE MULTISET
# =========================================================

def departure_multiset(
    root,
):

    return sorted(
        vehicle_depart(
            vehicle
        )

        for vehicle in root.findall(
            "vehicle"
        )
    )


# =========================================================
# ACTIVE ROUTES
# =========================================================

def active_route_set(
    root,
):

    return {
        vehicle_route_signature(
            vehicle
        )

        for vehicle
        in root.findall(
            "vehicle"
        )
    }


# =========================================================
# APPROACH TOTALS
# =========================================================

def approach_totals(
    description,
):

    result = {}


    for (
        approach,
        movements,
    ) in description[
        "approach_movement"
    ].items():

        result[
            approach
        ] = sum(
            movements.values()
        )


    return result


# =========================================================
# UNIQUE GENERATED ID
# =========================================================

def generated_vehicle_id(
    *,
    level,
    approach,
    index,
    existing_ids,
):

    base = (
        f"GS_{level}__"
        f"{approach}__"
        f"{index:04d}"
    )


    candidate = base

    suffix = 1


    while candidate in existing_ids:

        candidate = (
            f"{base}__"
            f"{suffix:02d}"
        )

        suffix += 1


    existing_ids.add(
        candidate
    )


    return candidate


# =========================================================
# TRANSFER WITHIN ONE APPROACH
# =========================================================

def transfer_approach_turns(
    root,
    *,
    approach,
    donor_vehicles,
    target_vehicles,
    transfer_count,
    level,
    existing_ids,
):

    if transfer_count <= 0:

        return 0


    # -----------------------------------------------------
    # Group donor THROUGH vehicles by route.
    # -----------------------------------------------------

    donor_groups = defaultdict(
        list
    )


    for vehicle in donor_vehicles:

        donor_groups[
            vehicle_route_signature(
                vehicle
            )
        ].append(
            vehicle
        )


    target_groups = defaultdict(
        list
    )


    for vehicle in target_vehicles:

        target_groups[
            vehicle_route_signature(
                vehicle
            )
        ].append(
            vehicle
        )


    if not donor_groups:

        raise TurningStressError(
            f"Approach {approach} has "
            f"no THROUGH donor routes."
        )


    if not target_groups:

        raise TurningStressError(
            f"Approach {approach} has "
            f"no target-turn routes."
        )


    donor_counts = {
        route:
            len(vehicles)

        for route, vehicles
        in donor_groups.items()
    }


    target_counts = {
        route:
            len(vehicles)

        for route, vehicles
        in target_groups.items()
    }


    remove_by_route = (
        proportional_removal_allocation(
            donor_counts,
            transfer_count,
        )
    )


    add_by_route = (
        proportional_allocation(
            target_counts,
            transfer_count,
        )
    )


    # -----------------------------------------------------
    # Select donors.
    # -----------------------------------------------------

    donors = []


    for route in sorted(
        donor_groups
    ):

        selected = select_evenly(
            donor_groups[
                route
            ],
            remove_by_route[
                route
            ],
        )

        donors.extend(
            selected
        )


    if len(donors) != transfer_count:

        raise TurningStressError(
            f"{approach}: donor count mismatch."
        )


    donor_departures = sorted(
        [
            donor.attrib[
                "depart"
            ]
            for donor
            in donors
        ],
        key=float,
    )


    # -----------------------------------------------------
    # Select target-route templates.
    # -----------------------------------------------------

    templates = []


    for route in sorted(
        target_groups
    ):

        selected = select_evenly(
            target_groups[
                route
            ],
            add_by_route[
                route
            ],
        )

        templates.extend(
            selected
        )


    if len(templates) != transfer_count:

        raise TurningStressError(
            f"{approach}: template count mismatch."
        )


    # -----------------------------------------------------
    # Remove THROUGH vehicles.
    # -----------------------------------------------------

    for donor in donors:

        root.remove(
            donor
        )


    # -----------------------------------------------------
    # Replace one-for-one using target-turn routes but the
    # exact departure times removed from THROUGH.
    # -----------------------------------------------------

    for index, (
        template,
        depart,
    ) in enumerate(
        zip(
            templates,
            donor_departures,
        ),
        start=1,
    ):

        clone = deepcopy(
            template
        )


        clone.set(
            "id",
            generated_vehicle_id(
                level=
                    level,

                approach=
                    approach,

                index=
                    index,

                existing_ids=
                    existing_ids,
            ),
        )


        clone.set(
            "depart",
            depart,
        )


        root.append(
            clone
        )


    return transfer_count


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

def generate_turning_stress(
    *,
    baseline_file,
    output_file,
    level,
    stress_value,
    target,
    max_transfer_fraction=0.30,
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


    if not (
        0.0
        <= stress_value
        <= 1.0
    ):

        raise ValueError(
            "stress_value must be "
            "within [0, 1]."
        )


    target = target.upper()


    if target not in {
        "NONE",
        LEFT,
        RIGHT,
    }:

        raise ValueError(
            "target must be NONE, "
            "LEFT, or RIGHT."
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


    baseline_vehicles = (
        baseline_root.findall(
            "vehicle"
        )
    )


    baseline_count = len(
        baseline_vehicles
    )


    if baseline_count == 0:

        raise TurningStressError(
            "TurningStressOperator requires "
            "explicit vehicles."
        )


    baseline_description = (
        describe_demand(
            baseline_root
        )
    )


    baseline_approach_totals = (
        approach_totals(
            baseline_description
        )
    )


    baseline_departures = (
        departure_multiset(
            baseline_root
        )
    )


    baseline_routes = (
        active_route_set(
            baseline_root
        )
    )


    # =====================================================
    # T0
    # =====================================================

    if (
        stress_value <= 1e-12
        or target == "NONE"
    ):

        if (
            stress_value > 1e-12
            and target == "NONE"
        ):

            raise TurningStressError(
                "Non-zero turning stress "
                "cannot use target=NONE."
            )


        shutil.copy2(
            baseline_file,
            output_file,
        )


        transfer_by_approach = {}


    # =====================================================
    # STRESSED SCENARIO
    # =====================================================

    else:

        tree = ET.parse(
            baseline_file
        )

        root = tree.getroot()


        # -------------------------------------------------
        # Organize vehicles by approach/movement.
        # -------------------------------------------------

        groups = defaultdict(
            lambda: defaultdict(
                list
            )
        )


        for vehicle in root.findall(
            "vehicle"
        ):

            semantics = (
                vehicle_semantics(
                    vehicle
                )
            )


            groups[
                semantics[
                    "approach"
                ]
            ][
                semantics[
                    "movement"
                ]
            ].append(
                vehicle
            )


        existing_ids = {
            vehicle.attrib.get(
                "id"
            )
            for vehicle
            in root.findall(
                "vehicle"
            )
            if vehicle.attrib.get(
                "id"
            )
            is not None
        }


        transfer_by_approach = {}


        for approach in sorted(
            groups
        ):

            donor_vehicles = (
                groups[
                    approach
                ][
                    THROUGH
                ]
            )


            target_vehicles = (
                groups[
                    approach
                ][
                    target
                ]
            )


            if not donor_vehicles:

                raise TurningStressError(
                    f"Approach {approach} "
                    f"contains no THROUGH demand."
                )


            if not target_vehicles:

                raise TurningStressError(
                    f"Approach {approach} "
                    f"contains no {target} demand."
                )


            transfer_count = int(
                round(
                    max_transfer_fraction
                    * stress_value
                    * len(
                        donor_vehicles
                    )
                )
            )


            transfer_by_approach[
                approach
            ] = transfer_count


            transfer_approach_turns(
                root,

                approach=
                    approach,

                donor_vehicles=
                    donor_vehicles,

                target_vehicles=
                    target_vehicles,

                transfer_count=
                    transfer_count,

                level=
                    level,

                existing_ids=
                    existing_ids,
            )


        # -------------------------------------------------
        # Restore chronological vehicle order.
        # -------------------------------------------------

        sort_vehicles(
            root
        )


        # =================================================
        # HARD INVARIANTS BEFORE WRITING
        # =================================================

        generated_count = len(
            root.findall(
                "vehicle"
            )
        )


        if generated_count != baseline_count:

            raise TurningStressError(
                "Turning Stress changed "
                "total demand."
            )


        if (
            departure_multiset(
                root
            )
            != baseline_departures
        ):

            raise TurningStressError(
                "Turning Stress changed "
                "departure-time multiset."
            )


        if (
            active_route_set(
                root
            )
            != baseline_routes
        ):

            raise TurningStressError(
                "Turning Stress changed "
                "active route set."
            )


        generated_description = (
            describe_demand(
                root
            )
        )


        generated_approach_totals = (
            approach_totals(
                generated_description
            )
        )


        if (
            generated_approach_totals
            != baseline_approach_totals
        ):

            raise TurningStressError(
                "Turning Stress changed "
                "approach totals."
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
    # FINAL READ
    # =====================================================

    generated_root = (
        ET.parse(
            output_file
        )
        .getroot()
    )


    generated_description = (
        describe_demand(
            generated_root
        )
    )


    generated_count = len(
        generated_root.findall(
            "vehicle"
        )
    )


    generated_approach_totals = (
        approach_totals(
            generated_description
        )
    )


    generated_departures = (
        departure_multiset(
            generated_root
        )
    )


    generated_routes = (
        active_route_set(
            generated_root
        )
    )


    # =====================================================
    # MANIFEST
    # =====================================================

    manifest = {

        "operator":
            "TurningStressOperator",

        "version":
            "1.0-development",

        "level":
            level,

        "stress_value":
            float(
                stress_value
            ),

        "target":
            target,

        "donor":
            THROUGH,

        "max_transfer_fraction":
            float(
                max_transfer_fraction
            ),

        "baseline_count":
            baseline_count,

        "generated_count":
            generated_count,

        "baseline_approach_totals":
            baseline_approach_totals,

        "generated_approach_totals":
            generated_approach_totals,

        "baseline_approach_movement":
            baseline_description[
                "approach_movement"
            ],

        "generated_approach_movement":
            generated_description[
                "approach_movement"
            ],

        "transfer_by_approach":
            transfer_by_approach,

        "total_transferred":
            int(
                sum(
                    transfer_by_approach.values()
                )
            ),

        "total_demand_preserved":
            (
                generated_count
                == baseline_count
            ),

        "approach_totals_preserved":
            (
                generated_approach_totals
                ==
                baseline_approach_totals
            ),

        "departure_multiset_preserved":
            (
                generated_departures
                ==
                baseline_departures
            ),

        "active_route_set_preserved":
            (
                generated_routes
                ==
                baseline_routes
            ),

        "baseline_route_groups":
            len(
                baseline_routes
            ),

        "generated_route_groups":
            len(
                generated_routes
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