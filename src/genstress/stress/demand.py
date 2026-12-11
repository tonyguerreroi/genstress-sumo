from copy import deepcopy
from pathlib import Path
from collections import defaultdict

import hashlib
import json
import math
import shutil
import xml.etree.ElementTree as ET


class DemandStressError(
    RuntimeError
):
    pass


# =========================================================
# FILE HASH
# =========================================================

def sha256_file(
    file,
):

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

            digest.update(
                block
            )

    return digest.hexdigest()


# =========================================================
# DEMAND MODE
# =========================================================

def detect_demand_mode(
    root,
):

    vehicles = root.findall(
        "vehicle"
    )

    flows = root.findall(
        "flow"
    )


    if vehicles and flows:

        raise DemandStressError(
            "Mixed <vehicle> and <flow> demand "
            "is not supported in GenStress v1."
        )


    if vehicles:

        return "vehicles"


    if flows:

        return "flows"


    raise DemandStressError(
        "No <vehicle> or <flow> elements "
        "found in baseline demand."
    )


# =========================================================
# VEHICLE ROUTE SIGNATURE
# =========================================================

def vehicle_route_signature(
    vehicle,
):
    """
    Return a stable signature representing the route
    followed by the vehicle.

    Supports:

    <vehicle route="R1" ... />

    and:

    <vehicle ...>
        <route edges="..." />
    </vehicle>
    """

    route_id = vehicle.attrib.get(
        "route"
    )


    if route_id is not None:

        return (
            "route_id:"
            + route_id
        )


    embedded_route = (
        vehicle.find(
            "route"
        )
    )


    if embedded_route is not None:

        edges = (
            embedded_route
            .attrib
            .get(
                "edges",
                "",
            )
        )

        return (
            "edges:"
            + edges
        )


    # Fallback for trip-like vehicle definitions.

    from_edge = (
        vehicle.attrib.get(
            "from",
            ""
        )
    )

    to_edge = (
        vehicle.attrib.get(
            "to",
            ""
        )
    )


    return (
        f"from:{from_edge}|"
        f"to:{to_edge}"
    )


# =========================================================
# COUNT DEMAND
# =========================================================

def demand_count(
    root,
    mode,
):

    if mode == "vehicles":

        return len(
            root.findall(
                "vehicle"
            )
        )


    flows = root.findall(
        "flow"
    )


    total = 0


    for flow in flows:

        if "number" not in flow.attrib:

            raise DemandStressError(
                "GenStress v1 requires "
                "<flow number='...'> when "
                "using flow-based demand."
            )


        total += int(
            round(
                float(
                    flow.attrib[
                        "number"
                    ]
                )
            )
        )


    return total


# =========================================================
# LARGEST-REMAINDER ALLOCATION
# =========================================================

def largest_remainder_targets(
    counts,
    multiplier,
):
    """
    Scale category counts while preserving their
    proportions as closely as possible.

    Example:
        route A = 100
        route B = 50

    Scaling is allocated using the largest-remainder
    method so the total count is exact.
    """

    baseline_total = sum(
        counts.values()
    )


    target_total = int(
        round(
            baseline_total
            * multiplier
        )
    )


    exact = {
        key:
            value
            * multiplier

        for key, value
        in counts.items()
    }


    targets = {
        key:
            int(
                math.floor(
                    value
                )
            )

        for key, value
        in exact.items()
    }


    remaining = (
        target_total
        - sum(
            targets.values()
        )
    )


    remainders = sorted(
        counts.keys(),

        key=lambda key: (
            -(
                exact[key]
                - targets[key]
            ),
            str(key),
        ),
    )


    for key in remainders[
        :remaining
    ]:

        targets[key] += 1


    assert (
        sum(
            targets.values()
        )
        == target_total
    )


    return targets


# =========================================================
# EVEN TEMPORAL SAMPLING
# =========================================================

def select_evenly(
    elements,
    number,
):
    """
    Select source vehicles evenly across the original
    temporal sequence.

    This avoids adding all new vehicles at the beginning
    or end of the simulation.
    """

    if number <= 0:

        return []


    if not elements:

        raise DemandStressError(
            "Cannot sample from an empty "
            "vehicle group."
        )


    ordered = sorted(
        elements,

        key=lambda element: (
            float(
                element.attrib.get(
                    "depart",
                    0.0,
                )
            ),
            element.attrib.get(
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
# SCALE EXPLICIT VEHICLES
# =========================================================

def scale_vehicles(
    root,
    *,
    multiplier,
    level,
):

    vehicles = list(
        root.findall(
            "vehicle"
        )
    )


    baseline_count = len(
        vehicles
    )


    # -----------------------------------------------------
    # Group vehicles by route.
    # -----------------------------------------------------

    groups = defaultdict(
        list
    )


    for vehicle in vehicles:

        signature = (
            vehicle_route_signature(
                vehicle
            )
        )

        groups[
            signature
        ].append(
            vehicle
        )


    baseline_group_counts = {
        signature:
            len(group)

        for signature, group
        in groups.items()
    }


    target_group_counts = (
        largest_remainder_targets(
            baseline_group_counts,
            multiplier,
        )
    )


    # -----------------------------------------------------
    # Preserve every original vehicle.
    # -----------------------------------------------------

    generated_vehicles = [
        deepcopy(
            vehicle
        )
        for vehicle
        in vehicles
    ]


    clone_counter = 0


    # -----------------------------------------------------
    # Add only the required extra vehicles.
    # -----------------------------------------------------

    for signature in sorted(
        groups
    ):

        group = groups[
            signature
        ]


        extra = (
            target_group_counts[
                signature
            ]
            - len(group)
        )


        if extra < 0:

            raise DemandStressError(
                "DemandStressOperator v1 "
                "does not support demand "
                "reduction."
            )


        sources = select_evenly(
            group,
            extra,
        )


        for source in sources:

            clone_counter += 1


            clone = deepcopy(
                source
            )


            original_id = (
                source.attrib.get(
                    "id",
                    "vehicle",
                )
            )


            clone.set(
                "id",
                (
                    f"GS_{level}__"
                    f"{original_id}__"
                    f"{clone_counter:04d}"
                ),
            )


            generated_vehicles.append(
                clone
            )


    # -----------------------------------------------------
    # Remove original vehicle elements.
    # -----------------------------------------------------

    for vehicle in vehicles:

        root.remove(
            vehicle
        )


    # -----------------------------------------------------
    # Sort the full vehicle list by departure time.
    # -----------------------------------------------------

    generated_vehicles.sort(
        key=lambda vehicle: (
            float(
                vehicle.attrib.get(
                    "depart",
                    0.0,
                )
            ),
            vehicle.attrib.get(
                "id",
                "",
            ),
        )
    )


    for vehicle in generated_vehicles:

        root.append(
            vehicle
        )


    generated_count = len(
        generated_vehicles
    )


    expected_count = int(
        round(
            baseline_count
            * multiplier
        )
    )


    assert (
        generated_count
        == expected_count
    )


    return {
        "baseline_count":
            baseline_count,

        "generated_count":
            generated_count,

        "route_groups":
            len(groups),
    }


# =========================================================
# SCALE FLOWS
# =========================================================

def scale_flows(
    root,
    *,
    multiplier,
):

    flows = list(
        root.findall(
            "flow"
        )
    )


    flow_counts = {}


    for flow in flows:

        flow_id = flow.attrib.get(
            "id"
        )


        if flow_id is None:

            raise DemandStressError(
                "Every flow must have an id."
            )


        if "number" not in flow.attrib:

            raise DemandStressError(
                "Flow-based GenStress demand "
                "requires the number attribute."
            )


        flow_counts[
            flow_id
        ] = int(
            round(
                float(
                    flow.attrib[
                        "number"
                    ]
                )
            )
        )


    targets = (
        largest_remainder_targets(
            flow_counts,
            multiplier,
        )
    )


    for flow in flows:

        flow_id = flow.attrib[
            "id"
        ]

        flow.set(
            "number",
            str(
                targets[
                    flow_id
                ]
            ),
        )


    return {
        "baseline_count":
            sum(
                flow_counts.values()
            ),

        "generated_count":
            sum(
                targets.values()
            ),

        "route_groups":
            len(flows),
    }


# =========================================================
# MAIN OPERATOR
# =========================================================

def generate_demand_stress(
    *,
    baseline_file,
    output_file,
    level,
    multiplier,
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


    if multiplier < 1.0:

        raise DemandStressError(
            "DemandStressOperator v1 "
            "supports multiplier >= 1 only."
        )


    if not baseline_file.exists():

        raise FileNotFoundError(
            baseline_file
        )


    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    # -----------------------------------------------------
    # Parse baseline for metadata.
    # -----------------------------------------------------

    baseline_root = (
        ET.parse(
            baseline_file
        )
        .getroot()
    )


    mode = detect_demand_mode(
        baseline_root
    )


    baseline_count = demand_count(
        baseline_root,
        mode,
    )


    expected_count = int(
        round(
            baseline_count
            * multiplier
        )
    )


    # -----------------------------------------------------
    # D0 identity requirement.
    # -----------------------------------------------------

    if abs(
        multiplier - 1.0
    ) <= 1e-12:

        shutil.copy2(
            baseline_file,
            output_file,
        )


        generated_count = (
            baseline_count
        )


        route_groups = None


    else:

        tree = ET.parse(
            baseline_file
        )

        root = tree.getroot()


        if mode == "vehicles":

            result = (
                scale_vehicles(
                    root,
                    multiplier=
                        multiplier,
                    level=
                        level,
                )
            )

        else:

            result = (
                scale_flows(
                    root,
                    multiplier=
                        multiplier,
                )
            )


        generated_count = (
            result[
                "generated_count"
            ]
        )

        route_groups = (
            result[
                "route_groups"
            ]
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


    assert (
        generated_count
        == expected_count
    )


    manifest = {
        "operator":
            "DemandStressOperator",

        "version":
            "1.0-development",

        "level":
            level,

        "multiplier":
            float(
                multiplier
            ),

        "mode":
            mode,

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

        "expected_count":
            expected_count,

        "generated_count":
            generated_count,

        "route_groups":
            route_groups,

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