from collections import Counter
from pathlib import Path
import json
import xml.etree.ElementTree as ET


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]

NETWORK_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
)

ROUTE_FILE = (
    NETWORK_DIR
    / "demand_od0.rou.xml"
)

MANIFEST_FILE = (
    NETWORK_DIR
    / "od0_manifest.json"
)


# =========================================================
# OD0 SPECIFICATION
# =========================================================

DEMAND_BEGIN = 0.0
DEMAND_DURATION = 1200.0
DEMAND_END = DEMAND_BEGIN + DEMAND_DURATION

ARTERIAL_RATE_VPH = 360
CROSS_RATE_VPH = 120

THROUGH_SHARE = 0.70
RIGHT_SHARE = 0.15
LEFT_SHARE = 0.15


# =========================================================
# VEHICLE COUNTS
# =========================================================

ARTERIAL_TOTAL = int(
    ARTERIAL_RATE_VPH
    * DEMAND_DURATION
    / 3600
)

CROSS_TOTAL = int(
    CROSS_RATE_VPH
    * DEMAND_DURATION
    / 3600
)


ARTERIAL_THROUGH = int(
    ARTERIAL_TOTAL
    * THROUGH_SHARE
)

ARTERIAL_RIGHT_TOTAL = int(
    ARTERIAL_TOTAL
    * RIGHT_SHARE
)

ARTERIAL_LEFT_TOTAL = int(
    ARTERIAL_TOTAL
    * LEFT_SHARE
)


CROSS_THROUGH = int(
    CROSS_TOTAL
    * THROUGH_SHARE
)

CROSS_RIGHT = int(
    CROSS_TOTAL
    * RIGHT_SHARE
)

CROSS_LEFT = int(
    CROSS_TOTAL
    * LEFT_SHARE
)


# =========================================================
# VALIDATE COUNTS
# =========================================================

assert ARTERIAL_TOTAL == 120
assert ARTERIAL_THROUGH == 84
assert ARTERIAL_RIGHT_TOTAL == 18
assert ARTERIAL_LEFT_TOTAL == 18

assert (
    ARTERIAL_THROUGH
    + ARTERIAL_RIGHT_TOTAL
    + ARTERIAL_LEFT_TOTAL
    == ARTERIAL_TOTAL
)

assert ARTERIAL_RIGHT_TOTAL % 6 == 0
assert ARTERIAL_LEFT_TOTAL % 6 == 0

ARTERIAL_RIGHT_PER_JUNCTION = (
    ARTERIAL_RIGHT_TOTAL // 6
)

ARTERIAL_LEFT_PER_JUNCTION = (
    ARTERIAL_LEFT_TOTAL // 6
)


assert CROSS_TOTAL == 40
assert CROSS_THROUGH == 28
assert CROSS_RIGHT == 6
assert CROSS_LEFT == 6

assert (
    CROSS_THROUGH
    + CROSS_RIGHT
    + CROSS_LEFT
    == CROSS_TOTAL
)


# =========================================================
# PATH HELPERS
# =========================================================

def west_origin_to_junction(j):
    """
    Route from W until arriving at junction Jj.
    """

    edges = ["W_J1"]

    for k in range(1, j):
        edges.append(
            f"J{k}_J{k + 1}"
        )

    return edges


def east_origin_to_junction(j):
    """
    Route from E until arriving at junction Jj.
    """

    edges = ["E_J6"]

    for k in range(6, j, -1):
        edges.append(
            f"J{k}_J{k - 1}"
        )

    return edges


def junction_to_east_boundary(j):
    """
    Route from Jj toward boundary E.
    """

    edges = []

    for k in range(j, 6):
        edges.append(
            f"J{k}_J{k + 1}"
        )

    edges.append("J6_E")

    return edges


def junction_to_west_boundary(j):
    """
    Route from Jj toward boundary W.
    """

    edges = []

    for k in range(j, 1, -1):
        edges.append(
            f"J{k}_J{k - 1}"
        )

    edges.append("J1_W")

    return edges


# =========================================================
# BALANCED DETERMINISTIC SEQUENCE
# =========================================================

def balanced_sequence(route_counts):
    """
    Build an exact but evenly distributed sequence.

    Example:
        28 through
         6 right
         6 left

    The output contains exactly these counts, but avoids
    putting all turns together at the beginning or end.
    """

    total = sum(
        route_counts.values()
    )

    used = {
        route_id: 0
        for route_id in route_counts
    }

    sequence = []

    for step in range(total):

        candidates = [
            route_id
            for route_id in route_counts
            if used[route_id]
            < route_counts[route_id]
        ]

        def deficit(route_id):

            desired = (
                route_counts[route_id]
                * (step + 1)
                / total
            )

            return (
                desired
                - used[route_id]
            )

        selected = max(
            candidates,
            key=deficit,
        )

        sequence.append(
            selected
        )

        used[selected] += 1

    return sequence


# =========================================================
# STORAGE
# =========================================================

routes = {}
vehicles = []

origin_counts = Counter()
route_counts = Counter()


# =========================================================
# HELPERS
# =========================================================

def add_route(route_id, edges):

    if route_id in routes:
        raise ValueError(
            f"Duplicate route: {route_id}"
        )

    routes[route_id] = edges


def add_origin_vehicles(
    origin_id,
    route_counts_for_origin,
    color,
):

    total = sum(
        route_counts_for_origin.values()
    )

    spacing = (
        DEMAND_DURATION
        / total
    )

    sequence = balanced_sequence(
        route_counts_for_origin
    )

    for index, route_id in enumerate(
        sequence
    ):

        depart = (
            DEMAND_BEGIN
            + index * spacing
        )

        vehicle_id = (
            f"veh_{origin_id}_{index:03d}"
        )

        vehicles.append(
            {
                "id": vehicle_id,
                "origin": origin_id,
                "route": route_id,
                "depart": depart,
                "color": color,
            }
        )

        origin_counts[
            origin_id
        ] += 1

        route_counts[
            route_id
        ] += 1


# =========================================================
# WEST ORIGIN
# =========================================================

w_counts = {}


# Through W -> E

route_id = "r_W_through_E"

add_route(
    route_id,
    west_origin_to_junction(6)
    + ["J6_E"],
)

w_counts[
    route_id
] = ARTERIAL_THROUGH


# Turns at J1 ... J6

for j in range(1, 7):

    # Right turn -> South

    route_id = (
        f"r_W_right_S{j}"
    )

    add_route(
        route_id,
        west_origin_to_junction(j)
        + [f"J{j}_S{j}"],
    )

    w_counts[
        route_id
    ] = ARTERIAL_RIGHT_PER_JUNCTION


    # Left turn -> North

    route_id = (
        f"r_W_left_N{j}"
    )

    add_route(
        route_id,
        west_origin_to_junction(j)
        + [f"J{j}_N{j}"],
    )

    w_counts[
        route_id
    ] = ARTERIAL_LEFT_PER_JUNCTION


add_origin_vehicles(
    origin_id="W",
    route_counts_for_origin=w_counts,
    color="0,0,1",
)


# =========================================================
# EAST ORIGIN
# =========================================================

e_counts = {}


# Through E -> W

route_id = "r_E_through_W"

add_route(
    route_id,
    east_origin_to_junction(1)
    + ["J1_W"],
)

e_counts[
    route_id
] = ARTERIAL_THROUGH


for j in range(1, 7):

    # Heading west:
    # right turn -> North

    route_id = (
        f"r_E_right_N{j}"
    )

    add_route(
        route_id,
        east_origin_to_junction(j)
        + [f"J{j}_N{j}"],
    )

    e_counts[
        route_id
    ] = ARTERIAL_RIGHT_PER_JUNCTION


    # Heading west:
    # left turn -> South

    route_id = (
        f"r_E_left_S{j}"
    )

    add_route(
        route_id,
        east_origin_to_junction(j)
        + [f"J{j}_S{j}"],
    )

    e_counts[
        route_id
    ] = ARTERIAL_LEFT_PER_JUNCTION


add_origin_vehicles(
    origin_id="E",
    route_counts_for_origin=e_counts,
    color="1,0,0",
)


# =========================================================
# CROSS-STREET ORIGINS
# =========================================================

for j in range(1, 7):

    # -----------------------------------------------------
    # NORTH -> Jj
    # -----------------------------------------------------

    n_counts = {}


    # Through -> South

    route_id = (
        f"r_N{j}_through_S{j}"
    )

    add_route(
        route_id,
        [
            f"N{j}_J{j}",
            f"J{j}_S{j}",
        ],
    )

    n_counts[
        route_id
    ] = CROSS_THROUGH


    # Right -> West

    route_id = (
        f"r_N{j}_right_W"
    )

    add_route(
        route_id,
        [f"N{j}_J{j}"]
        + junction_to_west_boundary(j),
    )

    n_counts[
        route_id
    ] = CROSS_RIGHT


    # Left -> East

    route_id = (
        f"r_N{j}_left_E"
    )

    add_route(
        route_id,
        [f"N{j}_J{j}"]
        + junction_to_east_boundary(j),
    )

    n_counts[
        route_id
    ] = CROSS_LEFT


    add_origin_vehicles(
        origin_id=f"N{j}",
        route_counts_for_origin=n_counts,
        color="0,1,0",
    )


    # -----------------------------------------------------
    # SOUTH -> Jj
    # -----------------------------------------------------

    s_counts = {}


    # Through -> North

    route_id = (
        f"r_S{j}_through_N{j}"
    )

    add_route(
        route_id,
        [
            f"S{j}_J{j}",
            f"J{j}_N{j}",
        ],
    )

    s_counts[
        route_id
    ] = CROSS_THROUGH


    # Right -> East

    route_id = (
        f"r_S{j}_right_E"
    )

    add_route(
        route_id,
        [f"S{j}_J{j}"]
        + junction_to_east_boundary(j),
    )

    s_counts[
        route_id
    ] = CROSS_RIGHT


    # Left -> West

    route_id = (
        f"r_S{j}_left_W"
    )

    add_route(
        route_id,
        [f"S{j}_J{j}"]
        + junction_to_west_boundary(j),
    )

    s_counts[
        route_id
    ] = CROSS_LEFT


    add_origin_vehicles(
        origin_id=f"S{j}",
        route_counts_for_origin=s_counts,
        color="1,0.5,0",
    )


# =========================================================
# SORT VEHICLES BY DEPARTURE TIME
# =========================================================

vehicles.sort(
    key=lambda vehicle: (
        vehicle["depart"],
        vehicle["id"],
    )
)


# =========================================================
# BUILD XML
# =========================================================

root = ET.Element("routes")


ET.SubElement(
    root,
    "vType",
    {
        "id": "passenger_car",
        "vClass": "passenger",
        "accel": "2.6",
        "decel": "4.5",
        "sigma": "0.5",
        "tau": "1.0",
        "length": "5.0",
        "minGap": "2.5",
        "maxSpeed": "13.89",
    },
)


# Routes first

for route_id, edges in routes.items():

    ET.SubElement(
        root,
        "route",
        {
            "id": route_id,
            "edges": " ".join(edges),
        },
    )


# Vehicles sorted by departure time

for vehicle in vehicles:

    ET.SubElement(
        root,
        "vehicle",
        {
            "id": vehicle["id"],
            "type": "passenger_car",
            "route": vehicle["route"],
            "depart": (
                f"{vehicle['depart']:.1f}"
            ),
            "departLane": "best",
            "color": vehicle["color"],
        },
    )


ET.indent(
    root,
    space="    ",
)


tree = ET.ElementTree(root)

tree.write(
    ROUTE_FILE,
    encoding="UTF-8",
    xml_declaration=True,
)


# =========================================================
# MANIFEST
# =========================================================

manifest = {
    "name": "N1_OD0_v1",
    "network": "N1_corridor6",

    "demand_begin_s": DEMAND_BEGIN,
    "demand_end_s": DEMAND_END,
    "demand_duration_s": DEMAND_DURATION,

    "arterial_rate_vph_per_entry": (
        ARTERIAL_RATE_VPH
    ),

    "cross_rate_vph_per_entry": (
        CROSS_RATE_VPH
    ),

    "turning_shares": {
        "right": RIGHT_SHARE,
        "through": THROUGH_SHARE,
        "left": LEFT_SHARE,
    },

    "arterial_entry_vehicle_count": (
        ARTERIAL_TOTAL
    ),

    "cross_entry_vehicle_count": (
        CROSS_TOTAL
    ),

    "expected_total_vehicles": len(
        vehicles
    ),

    "number_of_routes": len(
        routes
    ),

    "origin_counts": dict(
        sorted(origin_counts.items())
    ),

    "route_counts": dict(
        sorted(route_counts.items())
    ),
}


with MANIFEST_FILE.open(
    "w",
    encoding="utf-8",
) as file:

    json.dump(
        manifest,
        file,
        indent=4,
    )


# =========================================================
# CONSOLE SUMMARY
# =========================================================

print()
print("=" * 60)
print("N1 OD0 GENERATION COMPLETE")
print("=" * 60)

print(
    f"Routes generated : {len(routes)}"
)

print(
    f"Vehicles generated: {len(vehicles)}"
)

print(
    f"Route file       : {ROUTE_FILE}"
)

print(
    f"Manifest         : {MANIFEST_FILE}"
)

print()
print("Origin counts:")

for origin, count in sorted(
    origin_counts.items()
):
    print(
        f"  {origin:3s}: {count}"
    )