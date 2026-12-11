from collections import defaultdict
from copy import deepcopy
from pathlib import Path

import hashlib
import json
import math
import shutil
import xml.etree.ElementTree as ET


# =========================================================
# CONSTANTS
# =========================================================

EASTBOUND = "EASTBOUND"
WESTBOUND = "WESTBOUND"
OTHER = "OTHER"


# =========================================================
# EXCEPTIONS
# =========================================================

class AsymmetryStressError(
    RuntimeError
):
    pass


# =========================================================
# FILE HASH
# =========================================================

def sha256_file(
    file,
):
    """
    Calculate SHA256 hash of a file.
    """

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
# DEPARTURE TIME
# =========================================================

def vehicle_depart(
    vehicle,
):
    """
    Return numeric departure time.

    GenStress v1 assumes explicit numeric depart times.
    """

    value = vehicle.attrib.get(
        "depart"
    )


    if value is None:

        raise AsymmetryStressError(
            f"Vehicle "
            f"{vehicle.attrib.get('id')} "
            f"has no depart attribute."
        )


    try:

        return float(
            value
        )

    except ValueError as exc:

        raise AsymmetryStressError(
            f"Vehicle "
            f"{vehicle.attrib.get('id')} "
            f"has non-numeric depart="
            f"{value!r}."
        ) from exc


# =========================================================
# ROUTE DEFINITIONS
# =========================================================

def load_route_definitions(
    root,
):
    """
    Read named <route> definitions.

    Returns:
        {
            route_id: [edge1, edge2, ...]
        }
    """

    definitions = {}


    for route in root.findall(
        "route"
    ):

        route_id = route.attrib.get(
            "id"
        )


        edges_text = route.attrib.get(
            "edges",
            "",
        )


        edges = edges_text.split()


        if (
            route_id is not None
            and edges
        ):

            definitions[
                route_id
            ] = edges


    return definitions


# =========================================================
# VEHICLE ROUTE
# =========================================================

def vehicle_edges(
    vehicle,
    route_definitions,
):
    """
    Return the ordered edge sequence used by a vehicle.

    Supported representations:

    1.
        <vehicle route="route_id" ... />

    2.
        <vehicle ...>
            <route edges="edge1 edge2 ..." />
        </vehicle>

    3.
        Trip-like definition using 'from'.
    """

    # -----------------------------------------------------
    # CASE 1
    # Named route reference
    # -----------------------------------------------------

    route_id = vehicle.attrib.get(
        "route"
    )


    if route_id is not None:

        if (
            route_id
            not in route_definitions
        ):

            raise AsymmetryStressError(
                f"Vehicle "
                f"{vehicle.attrib.get('id')} "
                f"references unknown route "
                f"{route_id!r}."
            )


        edges = route_definitions[
            route_id
        ]


        if not edges:

            raise AsymmetryStressError(
                f"Route {route_id!r} "
                f"has no edges."
            )


        return edges


    # -----------------------------------------------------
    # CASE 2
    # Embedded route
    # -----------------------------------------------------

    embedded = vehicle.find(
        "route"
    )


    if embedded is not None:

        edges_text = (
            embedded.attrib.get(
                "edges",
                ""
            )
        )


        edges = edges_text.split()


        if not edges:

            raise AsymmetryStressError(
                f"Vehicle "
                f"{vehicle.attrib.get('id')} "
                f"has an empty embedded route."
            )


        return edges


    # -----------------------------------------------------
    # CASE 3
    # Trip-like definition
    # -----------------------------------------------------

    from_edge = vehicle.attrib.get(
        "from"
    )


    if from_edge is not None:

        return [
            from_edge
        ]


    # -----------------------------------------------------
    # UNSUPPORTED
    # -----------------------------------------------------

    raise AsymmetryStressError(
        f"Cannot determine route for vehicle "
        f"{vehicle.attrib.get('id')}."
    )


# =========================================================
# ROUTE SIGNATURE
# =========================================================

def vehicle_route_signature(
    vehicle,
):
    """
    Return a stable route-group identifier.

    Used to preserve the internal route composition
    during directional transfer.
    """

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
# DIRECTION CLASSIFICATION
# =========================================================

def classify_vehicle_direction(
    vehicle,
    route_definitions,
):
    """
    Classify vehicles according to the first edge.

    EASTBOUND:
        enters corridor through W_J1

    WESTBOUND:
        enters corridor through E_J6

    OTHER:
        all remaining demand.
    """

    edges = vehicle_edges(
        vehicle,
        route_definitions,
    )


    if not edges:

        raise AsymmetryStressError(
            f"Vehicle "
            f"{vehicle.attrib.get('id')} "
            f"produced an empty edge list."
        )


    first_edge = edges[0]


    if first_edge == "W_J1":

        return EASTBOUND


    if first_edge == "E_J6":

        return WESTBOUND


    return OTHER


# =========================================================
# EVEN TEMPORAL SELECTION
# =========================================================

def select_evenly(
    vehicles,
    number,
):
    """
    Select vehicles approximately evenly across the
    temporal sequence.

    For donor groups, number will not exceed the number
    of available vehicles.

    For receiver templates, the same template may be
    reused only if a caller requests more templates than
    the group contains.
    """

    if number <= 0:

        return []


    if not vehicles:

        raise AsymmetryStressError(
            "Cannot select vehicles from "
            "an empty group."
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
                * len(ordered)
                / number
            )
        )


        position = min(
            position,
            len(ordered) - 1,
        )


        result.append(
            ordered[
                position
            ]
        )


    return result


# =========================================================
# PROPORTIONAL ADDITION ALLOCATION
# =========================================================

def proportional_allocation(
    counts,
    total,
):
    """
    Allocate 'total' elements among route groups in
    proportion to their existing counts.

    Uses largest-remainder allocation so the resulting
    integer allocation sums exactly to 'total'.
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

        raise AsymmetryStressError(
            "Cannot allocate over an "
            "empty population."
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
                    exact[
                        key
                    ]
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


    for key in order[
        :remaining
    ]:

        allocation[
            key
        ] += 1


    assert (
        sum(
            allocation.values()
        )
        == total
    )


    return allocation


# =========================================================
# PROPORTIONAL REMOVAL ALLOCATION
# =========================================================

def proportional_removal_allocation(
    counts,
    total,
):
    """
    Allocate removals proportionally while preserving
    at least one vehicle in every active donor route.

    This prevents a route from disappearing after
    applying Asymmetry Stress.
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

        raise AsymmetryStressError(
            "Cannot remove from an "
            "empty population."
        )


    # Maximum number that can be removed from each route
    # while retaining at least one active vehicle.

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

        raise AsymmetryStressError(
            "Requested directional transfer "
            "cannot preserve all active "
            "donor routes."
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


    # -----------------------------------------------------
    # Assign remaining removals one by one, always to the
    # route that is currently most below its proportional
    # ideal while still having removal capacity.
    # -----------------------------------------------------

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

            raise AsymmetryStressError(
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


        selected = (
            candidates[0]
        )


        allocation[
            selected
        ] += 1


        remaining -= 1


    assert (
        sum(
            allocation.values()
        )
        == total
    )


    for key in counts:

        assert (
            counts[key]
            - allocation[key]
            >= 1
        )


    return allocation


# =========================================================
# UNIQUE GENERATED ID
# =========================================================

def make_generated_id(
    *,
    level,
    index,
    existing_ids,
):
    """
    Create an ID guaranteed not to collide with any
    existing vehicle ID.
    """

    base = (
        f"GS_{level}__"
        f"TRANSFER__"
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
# DIRECTIONAL TRANSFER
# =========================================================

def transfer_direction(
    root,
    *,
    donor_vehicles,
    receiver_vehicles,
    transfer_count,
    level,
):
    """
    Transfer demand from one arterial direction to the
    other while preserving:

    - total vehicle count,
    - exact multiset of departure times,
    - all active route groups,
    - approximately the within-direction route
      distribution.

    Donor vehicles are removed proportionally by route.

    Receiver vehicles are cloned proportionally by route.

    Each clone receives exactly one departure time from a
    removed donor vehicle.
    """

    if transfer_count <= 0:

        return 0


    if not donor_vehicles:

        raise AsymmetryStressError(
            "Donor direction is empty."
        )


    if not receiver_vehicles:

        raise AsymmetryStressError(
            "Receiver direction is empty."
        )


    if transfer_count >= len(
        donor_vehicles
    ):

        raise AsymmetryStressError(
            "Transfer would remove the "
            "entire donor direction."
        )


    # =====================================================
    # GROUP DONOR / RECEIVER VEHICLES BY ROUTE
    # =====================================================

    donor_groups = defaultdict(
        list
    )


    receiver_groups = defaultdict(
        list
    )


    for vehicle in donor_vehicles:

        signature = (
            vehicle_route_signature(
                vehicle
            )
        )


        donor_groups[
            signature
        ].append(
            vehicle
        )


    for vehicle in receiver_vehicles:

        signature = (
            vehicle_route_signature(
                vehicle
            )
        )


        receiver_groups[
            signature
        ].append(
            vehicle
        )


    donor_counts = {
        route:
            len(
                vehicles
            )

        for route, vehicles
        in donor_groups.items()
    }


    receiver_counts = {
        route:
            len(
                vehicles
            )

        for route, vehicles
        in receiver_groups.items()
    }


    # =====================================================
    # ALLOCATE REMOVALS AND ADDITIONS BY ROUTE
    # =====================================================

    remove_by_route = (
        proportional_removal_allocation(
            donor_counts,
            transfer_count,
        )
    )


    add_by_route = (
        proportional_allocation(
            receiver_counts,
            transfer_count,
        )
    )


    assert (
        sum(
            remove_by_route.values()
        )
        == transfer_count
    )


    assert (
        sum(
            add_by_route.values()
        )
        == transfer_count
    )


    # =====================================================
    # SELECT DONORS
    # =====================================================

    donors = []


    for route in sorted(
        donor_groups
    ):

        number = (
            remove_by_route[
                route
            ]
        )


        selected = select_evenly(
            donor_groups[
                route
            ],
            number,
        )


        donors.extend(
            selected
        )


    if len(
        donors
    ) != transfer_count:

        raise AsymmetryStressError(
            "Donor selection count mismatch."
        )


    # =====================================================
    # EXACT DEPARTURE TIMES TO PRESERVE
    # =====================================================

    donor_departures = sorted(
        [
            donor.attrib.get(
                "depart",
                "0",
            )
            for donor
            in donors
        ],
        key=float,
    )


    # =====================================================
    # SELECT RECEIVER ROUTE TEMPLATES
    # =====================================================

    templates = []


    for route in sorted(
        receiver_groups
    ):

        number = (
            add_by_route[
                route
            ]
        )


        selected = select_evenly(
            receiver_groups[
                route
            ],
            number,
        )


        templates.extend(
            selected
        )


    if len(
        templates
    ) != transfer_count:

        raise AsymmetryStressError(
            "Receiver-template count mismatch."
        )


    # =====================================================
    # REMOVE DONORS
    # =====================================================

    for donor in donors:

        root.remove(
            donor
        )


    # =====================================================
    # EXISTING IDS
    # =====================================================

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


    # =====================================================
    # CREATE RECEIVER CLONES
    # =====================================================

    new_vehicles = []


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


        generated_id = (
            make_generated_id(
                level=
                    level,

                index=
                    index,

                existing_ids=
                    existing_ids,
            )
        )


        clone.set(
            "id",
            generated_id,
        )


        # Critical invariant:
        # use exactly the removed donor's departure time.

        clone.set(
            "depart",
            depart,
        )


        new_vehicles.append(
            clone
        )


    for vehicle in new_vehicles:

        root.append(
            vehicle
        )


    # =====================================================
    # RESTORE CHRONOLOGICAL ORDER
    # =====================================================

    all_vehicles = list(
        root.findall(
            "vehicle"
        )
    )


    for vehicle in all_vehicles:

        root.remove(
            vehicle
        )


    all_vehicles.sort(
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


    for vehicle in all_vehicles:

        root.append(
            vehicle
        )


    return transfer_count


# =========================================================
# COUNT DIRECTIONS
# =========================================================

def count_directions(
    root,
):
    """
    Count EASTBOUND / WESTBOUND / OTHER vehicles.
    """

    route_definitions = (
        load_route_definitions(
            root
        )
    )


    counts = {
        EASTBOUND: 0,
        WESTBOUND: 0,
        OTHER: 0,
    }


    for vehicle in root.findall(
        "vehicle"
    ):

        direction = (
            classify_vehicle_direction(
                vehicle,
                route_definitions,
            )
        )


        counts[
            direction
        ] += 1


    return counts


# =========================================================
# ACTIVE ROUTE SET
# =========================================================

def active_route_signatures(
    root,
):
    """
    Return all route signatures currently used by at
    least one vehicle.
    """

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
# DEPARTURE MULTISET
# =========================================================

def departure_multiset(
    root,
):
    """
    Return sorted departure times.

    Useful for asserting exact temporal preservation.
    """

    return sorted(
        vehicle_depart(
            vehicle
        )

        for vehicle
        in root.findall(
            "vehicle"
        )
    )


# =========================================================
# MAIN OPERATOR
# =========================================================

def generate_asymmetry_stress(
    *,
    baseline_file,
    output_file,
    level,
    stress_value,
    max_transfer_fraction=0.30,
    manifest_file=None,
):
    """
    Generate a directional-asymmetry stress scenario.

    stress_value:
        -1.0 -> strongest WESTBOUND dominance
         0.0 -> baseline
        +1.0 -> strongest EASTBOUND dominance

    The operator preserves:
        - total number of vehicles,
        - OTHER demand,
        - exact departure-time multiset,
        - active route set.

    Only the EASTBOUND/WESTBOUND balance is intentionally
    changed.
    """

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
    # VALIDATE ARGUMENTS
    # =====================================================

    if not (
        -1.0
        <= stress_value
        <= 1.0
    ):

        raise ValueError(
            "stress_value must be "
            "within [-1, 1]."
        )


    if not (
        0.0
        <= max_transfer_fraction
        < 1.0
    ):

        raise ValueError(
            "max_transfer_fraction must "
            "be within [0, 1)."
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
    # READ BASELINE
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

        raise AsymmetryStressError(
            "AsymmetryStressOperator v1 "
            "requires explicit <vehicle> demand."
        )


    baseline_direction_counts = (
        count_directions(
            baseline_root
        )
    )


    baseline_route_set = (
        active_route_signatures(
            baseline_root
        )
    )


    baseline_departures = (
        departure_multiset(
            baseline_root
        )
    )


    # =====================================================
    # REQUIRE BOTH ARTERIAL DIRECTIONS
    # =====================================================

    if (
        baseline_direction_counts[
            EASTBOUND
        ]
        <= 0
    ):

        raise AsymmetryStressError(
            "No EASTBOUND vehicles detected "
            "in baseline demand."
        )


    if (
        baseline_direction_counts[
            WESTBOUND
        ]
        <= 0
    ):

        raise AsymmetryStressError(
            "No WESTBOUND vehicles detected "
            "in baseline demand."
        )


    # =====================================================
    # A0
    # Exact byte-identical baseline
    # =====================================================

    if abs(
        stress_value
    ) <= 1e-12:

        shutil.copy2(
            baseline_file,
            output_file,
        )


        transfer_count = 0


        donor_direction = None

        receiver_direction = None


        generated_direction_counts = dict(
            baseline_direction_counts
        )


    # =====================================================
    # ASYMMETRIC SCENARIO
    # =====================================================

    else:

        tree = ET.parse(
            baseline_file
        )


        root = tree.getroot()


        route_definitions = (
            load_route_definitions(
                root
            )
        )


        eastbound = []

        westbound = []


        for vehicle in root.findall(
            "vehicle"
        ):

            direction = (
                classify_vehicle_direction(
                    vehicle,
                    route_definitions,
                )
            )


            if (
                direction
                == EASTBOUND
            ):

                eastbound.append(
                    vehicle
                )


            elif (
                direction
                == WESTBOUND
            ):

                westbound.append(
                    vehicle
                )


        # -------------------------------------------------
        # Positive stress:
        # WESTBOUND -> EASTBOUND
        # -------------------------------------------------

        if stress_value > 0:

            donor = westbound

            receiver = eastbound


            donor_direction = (
                WESTBOUND
            )

            receiver_direction = (
                EASTBOUND
            )


        # -------------------------------------------------
        # Negative stress:
        # EASTBOUND -> WESTBOUND
        # -------------------------------------------------

        else:

            donor = eastbound

            receiver = westbound


            donor_direction = (
                EASTBOUND
            )

            receiver_direction = (
                WESTBOUND
            )


        # -------------------------------------------------
        # Transfer magnitude
        # -------------------------------------------------

        transfer_count = int(
            round(
                max_transfer_fraction
                * abs(
                    stress_value
                )
                * len(
                    donor
                )
            )
        )


        transferred = (
            transfer_direction(
                root,

                donor_vehicles=
                    donor,

                receiver_vehicles=
                    receiver,

                transfer_count=
                    transfer_count,

                level=
                    level,
            )
        )


        if (
            transferred
            != transfer_count
        ):

            raise AsymmetryStressError(
                "Transfer count mismatch."
            )


        # =================================================
        # POST-TRANSFER HARD INVARIANTS
        # =================================================

        generated_count = len(
            root.findall(
                "vehicle"
            )
        )


        if (
            generated_count
            != baseline_count
        ):

            raise AsymmetryStressError(
                "Total demand changed during "
                "Asymmetry Stress."
            )


        generated_departures = (
            departure_multiset(
                root
            )
        )


        if (
            generated_departures
            != baseline_departures
        ):

            raise AsymmetryStressError(
                "Departure-time multiset changed "
                "during Asymmetry Stress."
            )


        generated_route_set = (
            active_route_signatures(
                root
            )
        )


        if (
            generated_route_set
            != baseline_route_set
        ):

            missing = (
                baseline_route_set
                - generated_route_set
            )


            extra = (
                generated_route_set
                - baseline_route_set
            )


            raise AsymmetryStressError(
                "Active route set changed.\n"
                f"Missing: {sorted(missing)}\n"
                f"Extra: {sorted(extra)}"
            )


        generated_direction_counts = (
            count_directions(
                root
            )
        )


        # -------------------------------------------------
        # Expected directional counts
        # -------------------------------------------------

        expected_donor = (
            baseline_direction_counts[
                donor_direction
            ]
            - transfer_count
        )


        expected_receiver = (
            baseline_direction_counts[
                receiver_direction
            ]
            + transfer_count
        )


        if (
            generated_direction_counts[
                donor_direction
            ]
            != expected_donor
        ):

            raise AsymmetryStressError(
                f"{donor_direction} count "
                f"does not match expected "
                f"value."
            )


        if (
            generated_direction_counts[
                receiver_direction
            ]
            != expected_receiver
        ):

            raise AsymmetryStressError(
                f"{receiver_direction} count "
                f"does not match expected "
                f"value."
            )


        # -------------------------------------------------
        # OTHER demand must remain exactly unchanged.
        # -------------------------------------------------

        if (
            generated_direction_counts[
                OTHER
            ]
            != baseline_direction_counts[
                OTHER
            ]
        ):

            raise AsymmetryStressError(
                "OTHER demand changed during "
                "Asymmetry Stress."
            )


        # =================================================
        # WRITE XML
        # =================================================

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
    # RE-READ GENERATED OUTPUT
    # =====================================================

    generated_tree = ET.parse(
        output_file
    )


    generated_root = (
        generated_tree.getroot()
    )


    generated_count = len(
        generated_root.findall(
            "vehicle"
        )
    )


    # =====================================================
    # FINAL INVARIANTS
    # =====================================================

    if (
        generated_count
        != baseline_count
    ):

        raise AsymmetryStressError(
            "Generated file does not preserve "
            "total demand."
        )


    generated_departures = (
        departure_multiset(
            generated_root
        )
    )


    if (
        generated_departures
        != baseline_departures
    ):

        raise AsymmetryStressError(
            "Generated file does not preserve "
            "the exact departure-time multiset."
        )


    generated_route_set = (
        active_route_signatures(
            generated_root
        )
    )


    if (
        generated_route_set
        != baseline_route_set
    ):

        raise AsymmetryStressError(
            "Generated file does not preserve "
            "the active route set."
        )


    generated_direction_counts = (
        count_directions(
            generated_root
        )
    )


    # =====================================================
    # DERIVED METRICS
    # =====================================================

    eastbound_count = (
        generated_direction_counts[
            EASTBOUND
        ]
    )


    westbound_count = (
        generated_direction_counts[
            WESTBOUND
        ]
    )


    arterial_total = (
        eastbound_count
        + westbound_count
    )


    if arterial_total <= 0:

        raise AsymmetryStressError(
            "Generated scenario contains no "
            "arterial vehicles."
        )


    eastbound_share = (
        eastbound_count
        / arterial_total
    )


    westbound_share = (
        westbound_count
        / arterial_total
    )


    asymmetry_index = (
        (
            eastbound_count
            - westbound_count
        )
        / arterial_total
    )


    realized_transfer_fraction = (
        transfer_count
        / baseline_direction_counts[
            donor_direction
        ]
        if (
            donor_direction
            is not None
        )
        else 0.0
    )


    # =====================================================
    # MANIFEST
    # =====================================================

    manifest = {

        "operator":
            "AsymmetryStressOperator",

        "version":
            "1.0-development",

        "level":
            level,

        "stress_value":
            float(
                stress_value
            ),

        "max_transfer_fraction":
            float(
                max_transfer_fraction
            ),

        "baseline_file":
            str(
                baseline_file
            ),

        "output_file":
            str(
                output_file
            ),

        "baseline_count":
            baseline_count,

        "generated_count":
            generated_count,

        "transfer_count":
            transfer_count,

        "realized_transfer_fraction":
            float(
                realized_transfer_fraction
            ),

        "donor_direction":
            donor_direction,

        "receiver_direction":
            receiver_direction,

        "baseline_direction_counts":
            baseline_direction_counts,

        "generated_direction_counts":
            generated_direction_counts,

        "arterial_total":
            arterial_total,

        "eastbound_share":
            float(
                eastbound_share
            ),

        "westbound_share":
            float(
                westbound_share
            ),

        "asymmetry_index":
            float(
                asymmetry_index
            ),

        "total_demand_preserved":
            (
                generated_count
                == baseline_count
            ),

        "departure_multiset_preserved":
            (
                generated_departures
                == baseline_departures
            ),

        "active_route_set_preserved":
            (
                generated_route_set
                == baseline_route_set
            ),

        "other_demand_preserved":
            (
                generated_direction_counts[
                    OTHER
                ]
                ==
                baseline_direction_counts[
                    OTHER
                ]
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


    # =====================================================
    # WRITE MANIFEST
    # =====================================================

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