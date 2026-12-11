from collections import Counter, defaultdict
from pathlib import Path

import hashlib
import json
import math
import re
import xml.etree.ElementTree as ET

import pandas as pd
import sumolib
import yaml


# =========================================================
# PATHS
# =========================================================

ROOT = Path(__file__).resolve().parents[1]

NETWORK_DIR = (
    ROOT
    / "networks"
    / "N1_corridor6"
)

GENSTRESS_ROOT = (
    NETWORK_DIR
    / "genstress_v1"
)

BASELINE_FILE = (
    NETWORK_DIR
    / "demand_od0.rou.xml"
)

NET_FILE = (
    NETWORK_DIR
    / "N1.net.xml"
)

SPEC_FILE = (
    ROOT
    / "configs"
    / "genstress"
    / "genstress_v1.yaml"
)

RESULTS_DIR = (
    ROOT
    / "results"
)

AUDIT_CSV = (
    RESULTS_DIR
    / "genstress_phase7b_global_audit.csv"
)

AUDIT_JSON = (
    RESULTS_DIR
    / "genstress_phase7b_global_audit.json"
)


# =========================================================
# EXPECTED LEVELS
# =========================================================

DEMAND_LEVELS = {
    "D0": (1.00, 720),
    "D1": (1.15, 828),
    "D2": (1.30, 936),
    "D3": (1.45, 1044),
    "D4": (1.60, 1152),
}


ASYMMETRY_LEVELS = {
    "AW2": (84, 156, 480),
    "AW1": (102, 138, 480),
    "A0": (120, 120, 480),
    "AE1": (138, 102, 480),
    "AE2": (156, 84, 480),
}


TURNING_LEVELS = {
    "TL2": (254, 358, 108),
    "TL1": (182, 430, 108),
    "T0": (108, 504, 108),
    "TR1": (108, 430, 182),
    "TR2": (108, 358, 254),
}


CAPACITY_LEVELS = {
    "C0": (0.00, 1.00),
    "C1": (0.25, 0.85),
    "C2": (0.50, 0.70),
    "C3": (0.75, 0.55),
    "C4": (1.00, 0.40),
}


PULSE_LEVELS = {
    "P0": (0, 180, 180, 1.00),
    "P1": (27, 207, 153, 1.15),
    "P2": (54, 234, 126, 1.30),
    "P3": (81, 261, 99, 1.45),
    "P4": (108, 288, 72, 1.60),
}


TARGET_CAPACITY_LANES = [
    "J3_J4_0",
    "J3_J4_1",
    "J4_J3_0",
    "J4_J3_1",
]


PULSE_BEGIN = 600.0
PULSE_END = 900.0

SOURCE_BEGIN = 900.0
SOURCE_END = 1200.0


# =========================================================
# GENERIC HELPERS
# =========================================================

def sha256_file(file):

    digest = hashlib.sha256()

    with Path(file).open(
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


def load_json(file):

    with Path(file).open(
        encoding="utf-8"
    ) as stream:

        return json.load(
            stream
        )


def route_signature(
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


def read_demand(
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

    ids = {
        vehicle.attrib[
            "id"
        ]
        for vehicle
        in vehicles
    }

    routes = Counter(
        route_signature(
            vehicle
        )
        for vehicle
        in vehicles
    )

    departures = sorted(
        float(
            vehicle.attrib[
                "depart"
            ]
        )
        for vehicle
        in vehicles
    )

    departure_by_id = {
        vehicle.attrib[
            "id"
        ]:
            float(
                vehicle.attrib[
                    "depart"
                ]
            )

        for vehicle
        in vehicles
    }

    return {
        "root":
            root,

        "vehicles":
            len(
                vehicles
            ),

        "ids":
            ids,

        "routes":
            routes,

        "route_set":
            set(
                routes
            ),

        "departures":
            departures,

        "departure_by_id":
            departure_by_id,
    }


# =========================================================
# AUDIT ROW
# =========================================================

AUDIT_ROWS = []


def add_audit_row(
    *,
    dimension,
    level,
    checks,
    details="",
):

    failed = [
        name
        for name, value
        in checks.items()
        if not bool(
            value
        )
    ]

    passed = (
        len(
            failed
        )
        == 0
    )

    AUDIT_ROWS.append(
        {
            "dimension":
                dimension,

            "level":
                level,

            "checks_passed":
                sum(
                    bool(
                        value
                    )
                    for value
                    in checks.values()
                ),

            "checks_total":
                len(
                    checks
                ),

            "status":
                (
                    "PASS"
                    if passed
                    else "FAIL"
                ),

            "failed_checks":
                (
                    ""
                    if passed
                    else ", ".join(
                        failed
                    )
                ),

            "details":
                details,
        }
    )

    return passed


# =========================================================
# CONFIG
# =========================================================

def audit_config():

    print()
    print("=" * 96)
    print(
        "CONFIGURATION AUDIT"
    )
    print("=" * 96)

    with SPEC_FILE.open(
        encoding="utf-8"
    ) as stream:

        spec = yaml.safe_load(
            stream
        )

    dimensions = (
        spec[
            "genstress"
        ][
            "stress_dimensions"
        ]
    )

    expected = {
        "demand":
            set(
                DEMAND_LEVELS
            ),

        "asymmetry":
            set(
                ASYMMETRY_LEVELS
            ),

        "turning":
            set(
                TURNING_LEVELS
            ),

        "capacity":
            set(
                CAPACITY_LEVELS
            ),

        "pulse":
            set(
                PULSE_LEVELS
            ),
    }

    all_ok = True

    for name, levels in (
        expected.items()
    ):

        configured = set(
            dimensions[
                name
            ][
                "levels"
            ]
        )

        ok = (
            configured
            == levels
        )

        all_ok &= ok

        add_audit_row(
            dimension=
                "CONFIG",

            level=
                name.upper(),

            checks={
                "expected_level_set":
                    ok,
            },

            details=(
                f"configured="
                f"{sorted(configured)}"
            ),
        )

        print(
            f"{name:12s}: "
            f"{'PASS' if ok else 'FAIL'}"
        )

    return all_ok


# =========================================================
# DEMAND STRESS
# =========================================================

def audit_demand(
    baseline,
):

    print()
    print("=" * 96)
    print(
        "D — DEMAND STRESS"
    )
    print("=" * 96)

    all_ok = True

    for level, (
        multiplier,
        expected_count,
    ) in DEMAND_LEVELS.items():

        demand_file = (
            GENSTRESS_ROOT
            / "demand"
            / level
            / (
                f"demand_"
                f"{level.lower()}"
                f".rou.xml"
            )
        )

        manifest_file = (
            GENSTRESS_ROOT
            / "demand"
            / level
            / "manifest.json"
        )

        exists = (
            demand_file.exists()
            and
            manifest_file.exists()
        )

        if not exists:

            ok = add_audit_row(
                dimension="D",
                level=level,
                checks={
                    "files_exist":
                        False,
                },
            )

            all_ok &= ok

            print(
                f"{level}: MISSING"
            )

            continue

        demand = read_demand(
            demand_file
        )

        manifest = load_json(
            manifest_file
        )

        checks = {
            "files_exist":
                True,

            "level":
                manifest.get(
                    "level"
                )
                == level,

            "vehicle_count":
                demand[
                    "vehicles"
                ]
                == expected_count,

            "manifest_count":
                int(
                    manifest.get(
                        "generated_count",
                        -1,
                    )
                )
                == expected_count,

            "route_groups":
                len(
                    demand[
                        "route_set"
                    ]
                )
                == 62,
        }

        if level == "D0":

            checks[
                "baseline_route_counts"
            ] = (
                demand[
                    "routes"
                ]
                ==
                baseline[
                    "routes"
                ]
            )

            checks[
                "baseline_departures"
            ] = (
                demand[
                    "departures"
                ]
                ==
                baseline[
                    "departures"
                ]
            )

        ok = add_audit_row(
            dimension="D",
            level=level,
            checks=checks,
            details=(
                f"multiplier="
                f"{multiplier:.2f}; "
                f"vehicles="
                f"{demand['vehicles']}"
            ),
        )

        all_ok &= ok

        print(
            f"{level}: "
            f"{demand['vehicles']:4d} vehicles "
            f"-> {'PASS' if ok else 'FAIL'}"
        )

    return all_ok


# =========================================================
# ASYMMETRY
# =========================================================

def load_route_definitions(
    root,
):

    definitions = {}

    for route in root.findall(
        "route"
    ):

        route_id = route.attrib.get(
            "id"
        )

        edges = route.attrib.get(
            "edges",
            "",
        ).split()

        if (
            route_id is not None
            and edges
        ):

            definitions[
                route_id
            ] = edges

    return definitions


def first_edge(
    vehicle,
    definitions,
):

    route_id = vehicle.attrib.get(
        "route"
    )

    if route_id is not None:

        return definitions[
            route_id
        ][0]

    embedded = vehicle.find(
        "route"
    )

    if embedded is not None:

        edges = embedded.attrib.get(
            "edges",
            "",
        ).split()

        return edges[0]

    return vehicle.attrib.get(
        "from"
    )


def asymmetry_counts(
    root,
):

    definitions = (
        load_route_definitions(
            root
        )
    )

    result = {
        "EASTBOUND": 0,
        "WESTBOUND": 0,
        "OTHER": 0,
    }

    for vehicle in root.findall(
        "vehicle"
    ):

        edge = first_edge(
            vehicle,
            definitions,
        )

        if edge == "W_J1":

            result[
                "EASTBOUND"
            ] += 1

        elif edge == "E_J6":

            result[
                "WESTBOUND"
            ] += 1

        else:

            result[
                "OTHER"
            ] += 1

    return result


def audit_asymmetry(
    baseline,
):

    print()
    print("=" * 96)
    print(
        "A — ASYMMETRY STRESS"
    )
    print("=" * 96)

    all_ok = True

    for level, (
        expected_e,
        expected_w,
        expected_other,
    ) in ASYMMETRY_LEVELS.items():

        demand_file = (
            GENSTRESS_ROOT
            / "asymmetry"
            / level
            / (
                f"demand_"
                f"{level.lower()}"
                f".rou.xml"
            )
        )

        manifest_file = (
            GENSTRESS_ROOT
            / "asymmetry"
            / level
            / "manifest.json"
        )

        exists = (
            demand_file.exists()
            and
            manifest_file.exists()
        )

        if not exists:

            ok = add_audit_row(
                dimension="A",
                level=level,
                checks={
                    "files_exist":
                        False,
                },
            )

            all_ok &= ok

            continue

        demand = read_demand(
            demand_file
        )

        manifest = load_json(
            manifest_file
        )

        directions = (
            asymmetry_counts(
                demand[
                    "root"
                ]
            )
        )

        checks = {
            "files_exist":
                True,

            "vehicles":
                demand[
                    "vehicles"
                ]
                == 720,

            "eastbound":
                directions[
                    "EASTBOUND"
                ]
                == expected_e,

            "westbound":
                directions[
                    "WESTBOUND"
                ]
                == expected_w,

            "other":
                directions[
                    "OTHER"
                ]
                == expected_other,

            "departure_multiset":
                demand[
                    "departures"
                ]
                ==
                baseline[
                    "departures"
                ],

            "active_route_set":
                demand[
                    "route_set"
                ]
                ==
                baseline[
                    "route_set"
                ],

            "manifest_level":
                manifest.get(
                    "level"
                )
                == level,
        }

        if level == "A0":

            checks[
                "a0_byte_identity"
            ] = (
                sha256_file(
                    demand_file
                )
                ==
                sha256_file(
                    BASELINE_FILE
                )
            )

        ok = add_audit_row(
            dimension="A",
            level=level,
            checks=checks,
            details=(
                f"E={expected_e}; "
                f"W={expected_w}; "
                f"OTHER={expected_other}"
            ),
        )

        all_ok &= ok

        print(
            f"{level}: "
            f"E={directions['EASTBOUND']:3d} "
            f"W={directions['WESTBOUND']:3d} "
            f"O={directions['OTHER']:3d} "
            f"-> {'PASS' if ok else 'FAIL'}"
        )

    return all_ok


# =========================================================
# TURNING
# =========================================================

TURN_RE = re.compile(
    r"^r_(.+?)_(left|through|right)_(.+)$",
    flags=re.IGNORECASE,
)


def turning_description(
    root,
):

    approach_movement = defaultdict(
        lambda: {
            "LEFT": 0,
            "THROUGH": 0,
            "RIGHT": 0,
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

        route_id = vehicle.attrib.get(
            "route"
        )

        match = TURN_RE.match(
            route_id
        )

        if match is None:

            raise RuntimeError(
                f"Cannot parse "
                f"turning route {route_id}"
            )

        approach = (
            match.group(1)
        )

        movement = (
            match.group(2)
            .upper()
        )

        approach_movement[
            approach
        ][
            movement
        ] += 1

        global_movement[
            movement
        ] += 1

    totals = {
        approach:
            sum(
                movement.values()
            )

        for approach, movement
        in approach_movement.items()
    }

    return {
        "global":
            global_movement,

        "approach_totals":
            totals,
    }


def audit_turning(
    baseline,
):

    print()
    print("=" * 96)
    print(
        "T — TURNING STRESS"
    )
    print("=" * 96)

    baseline_turning = (
        turning_description(
            baseline[
                "root"
            ]
        )
    )

    all_ok = True

    for level, (
        expected_left,
        expected_through,
        expected_right,
    ) in TURNING_LEVELS.items():

        demand_file = (
            GENSTRESS_ROOT
            / "turning"
            / level
            / (
                f"demand_"
                f"{level.lower()}"
                f".rou.xml"
            )
        )

        manifest_file = (
            GENSTRESS_ROOT
            / "turning"
            / level
            / "manifest.json"
        )

        exists = (
            demand_file.exists()
            and
            manifest_file.exists()
        )

        if not exists:

            ok = add_audit_row(
                dimension="T",
                level=level,
                checks={
                    "files_exist":
                        False,
                },
            )

            all_ok &= ok

            continue

        demand = read_demand(
            demand_file
        )

        description = (
            turning_description(
                demand[
                    "root"
                ]
            )
        )

        manifest = load_json(
            manifest_file
        )

        global_movement = (
            description[
                "global"
            ]
        )

        checks = {
            "files_exist":
                True,

            "vehicles":
                demand[
                    "vehicles"
                ]
                == 720,

            "left":
                global_movement[
                    "LEFT"
                ]
                == expected_left,

            "through":
                global_movement[
                    "THROUGH"
                ]
                == expected_through,

            "right":
                global_movement[
                    "RIGHT"
                ]
                == expected_right,

            "approach_totals":
                description[
                    "approach_totals"
                ]
                ==
                baseline_turning[
                    "approach_totals"
                ],

            "departure_multiset":
                demand[
                    "departures"
                ]
                ==
                baseline[
                    "departures"
                ],

            "active_route_set":
                demand[
                    "route_set"
                ]
                ==
                baseline[
                    "route_set"
                ],

            "manifest_level":
                manifest.get(
                    "level"
                )
                == level,
        }

        if level == "T0":

            checks[
                "t0_byte_identity"
            ] = (
                sha256_file(
                    demand_file
                )
                ==
                sha256_file(
                    BASELINE_FILE
                )
            )

        ok = add_audit_row(
            dimension="T",
            level=level,
            checks=checks,
            details=(
                f"L={expected_left}; "
                f"T={expected_through}; "
                f"R={expected_right}"
            ),
        )

        all_ok &= ok

        print(
            f"{level}: "
            f"L={global_movement['LEFT']:3d} "
            f"T={global_movement['THROUGH']:3d} "
            f"R={global_movement['RIGHT']:3d} "
            f"-> {'PASS' if ok else 'FAIL'}"
        )

    return all_ok


# =========================================================
# CAPACITY
# =========================================================

def audit_capacity():

    print()
    print("=" * 96)
    print(
        "C — CAPACITY STRESS"
    )
    print("=" * 96)

    net = sumolib.net.readNet(
        str(
            NET_FILE
        )
    )

    baseline_speeds = [
        float(
            net.getLane(
                lane_id
            ).getSpeed()
        )
        for lane_id
        in TARGET_CAPACITY_LANES
    ]

    same_baseline_speed = (
        len(
            {
                round(
                    speed,
                    9,
                )
                for speed
                in baseline_speeds
            }
        )
        == 1
    )

    baseline_speed = (
        baseline_speeds[0]
    )

    net_hash = sha256_file(
        NET_FILE
    )

    all_ok = True

    for level, (
        expected_stress,
        expected_factor,
    ) in CAPACITY_LEVELS.items():

        additional_file = (
            GENSTRESS_ROOT
            / "capacity"
            / level
            / (
                f"capacity_"
                f"{level.lower()}"
                f".add.xml"
            )
        )

        manifest_file = (
            GENSTRESS_ROOT
            / "capacity"
            / level
            / "manifest.json"
        )

        exists = (
            additional_file.exists()
            and
            manifest_file.exists()
        )

        if not exists:

            ok = add_audit_row(
                dimension="C",
                level=level,
                checks={
                    "files_exist":
                        False,
                },
            )

            all_ok &= ok

            continue

        manifest = load_json(
            manifest_file
        )

        root = (
            ET.parse(
                additional_file
            )
            .getroot()
        )

        vss = root.findall(
            "variableSpeedSign"
        )

        expected_speed = (
            baseline_speed
            * expected_factor
        )

        checks = {
            "files_exist":
                True,

            "baseline_lanes_equal_speed":
                same_baseline_speed,

            "manifest_level":
                manifest.get(
                    "level"
                )
                == level,

            "stress_value":
                math.isclose(
                    float(
                        manifest[
                            "stress_value"
                        ]
                    ),
                    expected_stress,
                    abs_tol=1e-12,
                ),

            "speed_factor":
                math.isclose(
                    float(
                        manifest[
                            "speed_factor"
                        ]
                    ),
                    expected_factor,
                    abs_tol=1e-12,
                ),

            "network_hash":
                manifest.get(
                    "net_sha256"
                )
                == net_hash,

            "target_lane_count":
                int(
                    manifest.get(
                        "target_lane_count",
                        -1,
                    )
                )
                == 4,

            "directional_symmetry":
                bool(
                    manifest.get(
                        "directionally_symmetric",
                        False,
                    )
                ),

            "topology_unchanged":
                (
                    manifest.get(
                        "network_topology_modified"
                    )
                    is False
                ),

            "lane_availability_unchanged":
                (
                    manifest.get(
                        "lane_availability_modified"
                    )
                    is False
                ),
        }

        if level == "C0":

            checks[
                "empty_vss"
            ] = (
                len(
                    vss
                )
                == 0
            )

        else:

            checks[
                "single_vss"
            ] = (
                len(
                    vss
                )
                == 1
            )

            if len(
                vss
            ) == 1:

                lanes = (
                    vss[0]
                    .attrib.get(
                        "lanes",
                        "",
                    )
                    .split()
                )

                steps = (
                    vss[0]
                    .findall(
                        "step"
                    )
                )

                checks[
                    "target_lanes"
                ] = (
                    lanes
                    ==
                    TARGET_CAPACITY_LANES
                )

                checks[
                    "two_steps"
                ] = (
                    len(
                        steps
                    )
                    == 2
                )

                if len(
                    steps
                ) == 2:

                    checks[
                        "activation_time"
                    ] = math.isclose(
                        float(
                            steps[0].attrib[
                                "time"
                            ]
                        ),
                        600.0,
                        abs_tol=1e-12,
                    )

                    checks[
                        "activation_speed"
                    ] = math.isclose(
                        float(
                            steps[0].attrib[
                                "speed"
                            ]
                        ),
                        expected_speed,
                        abs_tol=1e-5,
                    )

                    checks[
                        "restore_time"
                    ] = math.isclose(
                        float(
                            steps[1].attrib[
                                "time"
                            ]
                        ),
                        1800.0,
                        abs_tol=1e-12,
                    )

                    checks[
                        "restore_signal"
                    ] = (
                        float(
                            steps[1].attrib[
                                "speed"
                            ]
                        )
                        < 0.0
                    )

        ok = add_audit_row(
            dimension="C",
            level=level,
            checks=checks,
            details=(
                f"factor={expected_factor:.2f}; "
                f"speed="
                f"{expected_speed * 3.6:.1f} km/h"
            ),
        )

        all_ok &= ok

        print(
            f"{level}: "
            f"{expected_speed * 3.6:5.1f} km/h "
            f"-> {'PASS' if ok else 'FAIL'}"
        )

    return all_ok


# =========================================================
# PULSE
# =========================================================

def window_ids(
    demand,
    begin_s,
    end_s,
):

    return {
        vehicle_id

        for (
            vehicle_id,
            depart,
        )
        in demand[
            "departure_by_id"
        ].items()

        if (
            begin_s
            <= depart
            < end_s
        )
    }


def window_route_set(
    root,
    begin_s,
    end_s,
):

    result = set()

    for vehicle in root.findall(
        "vehicle"
    ):

        depart = float(
            vehicle.attrib[
                "depart"
            ]
        )

        if (
            begin_s
            <= depart
            < end_s
        ):

            result.add(
                route_signature(
                    vehicle
                )
            )

    return result


def audit_pulse(
    baseline,
):

    print()
    print("=" * 96)
    print(
        "P — PULSE STRESS"
    )
    print("=" * 96)

    baseline_source = (
        window_ids(
            baseline,
            SOURCE_BEGIN,
            SOURCE_END,
        )
    )

    baseline_source_routes = (
        window_route_set(
            baseline[
                "root"
            ],
            SOURCE_BEGIN,
            SOURCE_END,
        )
    )

    all_ok = True

    for level, (
        expected_moved,
        expected_pulse,
        expected_source,
        expected_factor,
    ) in PULSE_LEVELS.items():

        demand_file = (
            GENSTRESS_ROOT
            / "pulse"
            / level
            / (
                f"demand_"
                f"{level.lower()}"
                f".rou.xml"
            )
        )

        manifest_file = (
            GENSTRESS_ROOT
            / "pulse"
            / level
            / "manifest.json"
        )

        exists = (
            demand_file.exists()
            and
            manifest_file.exists()
        )

        if not exists:

            ok = add_audit_row(
                dimension="P",
                level=level,
                checks={
                    "files_exist":
                        False,
                },
            )

            all_ok &= ok

            continue

        demand = read_demand(
            demand_file
        )

        manifest = load_json(
            manifest_file
        )

        pulse_ids = (
            window_ids(
                demand,
                PULSE_BEGIN,
                PULSE_END,
            )
        )

        source_ids = (
            window_ids(
                demand,
                SOURCE_BEGIN,
                SOURCE_END,
            )
        )

        changed_ids = {
            vehicle_id

            for vehicle_id
            in baseline[
                "ids"
            ]

            if (
                baseline[
                    "departure_by_id"
                ][
                    vehicle_id
                ]
                !=
                demand[
                    "departure_by_id"
                ][
                    vehicle_id
                ]
            )
        }

        source_routes = (
            window_route_set(
                demand[
                    "root"
                ],
                SOURCE_BEGIN,
                SOURCE_END,
            )
        )

        factor = (
            len(
                pulse_ids
            )
            / 180.0
        )

        checks = {
            "files_exist":
                True,

            "vehicles":
                demand[
                    "vehicles"
                ]
                == 720,

            "vehicle_ids":
                demand[
                    "ids"
                ]
                ==
                baseline[
                    "ids"
                ],

            "route_counts":
                demand[
                    "routes"
                ]
                ==
                baseline[
                    "routes"
                ],

            "route_groups":
                len(
                    demand[
                        "route_set"
                    ]
                )
                == 62,

            "moved_count":
                len(
                    changed_ids
                )
                == expected_moved,

            "pulse_count":
                len(
                    pulse_ids
                )
                == expected_pulse,

            "source_count":
                len(
                    source_ids
                )
                == expected_source,

            "pulse_factor":
                math.isclose(
                    factor,
                    expected_factor,
                    abs_tol=1e-12,
                ),

            "moved_from_source":
                changed_ids
                <=
                baseline_source,

            "moved_into_pulse":
                changed_ids
                <=
                pulse_ids,

            "source_route_support":
                source_routes
                ==
                baseline_source_routes,

            "manifest_level":
                manifest.get(
                    "level"
                )
                == level,
        }

        if level == "P0":

            checks[
                "p0_byte_identity"
            ] = (
                sha256_file(
                    demand_file
                )
                ==
                sha256_file(
                    BASELINE_FILE
                )
            )

        ok = add_audit_row(
            dimension="P",
            level=level,
            checks=checks,
            details=(
                f"moved={expected_moved}; "
                f"pulse={expected_pulse}; "
                f"factor={expected_factor:.2f}"
            ),
        )

        all_ok &= ok

        print(
            f"{level}: "
            f"moved={len(changed_ids):3d} "
            f"pulse={len(pulse_ids):3d} "
            f"source={len(source_ids):3d} "
            f"-> {'PASS' if ok else 'FAIL'}"
        )

    return all_ok


# =========================================================
# OPTIONAL OPERATIONAL SMOKE COVERAGE
# =========================================================

SMOKE_FILES = {
    "D":
        RESULTS_DIR
        / "genstress_demand_smoke.csv",

    "A":
        RESULTS_DIR
        / "genstress_asymmetry_smoke.csv",

    "T":
        RESULTS_DIR
        / "genstress_turning_smoke.csv",

    "C":
        RESULTS_DIR
        / "genstress_capacity_smoke.csv",

    "P":
        RESULTS_DIR
        / "genstress_pulse_smoke.csv",
}


def audit_smoke_coverage():

    print()
    print("=" * 96)
    print(
        "OPERATIONAL SMOKE COVERAGE"
    )
    print("=" * 96)

    result = {}

    expected_rows = {
        "D": 5,
        "A": 5,
        "T": 5,
        "C": 5,
        "P": 5,
    }

    for dimension, file in (
        SMOKE_FILES.items()
    ):

        if not file.exists():

            result[
                dimension
            ] = {
                "status":
                    "NOT_RUN",

                "file":
                    str(
                        file
                    ),
            }

            print(
                f"{dimension}: NOT RUN"
            )

            continue

        dataframe = pd.read_csv(
            file
        )

        checks = []

        # ---------------------------------------------
        # All five levels must be present.
        # ---------------------------------------------

        checks.append(
            len(
                dataframe
            )
            ==
            expected_rows[
                dimension
            ]
        )

        # ---------------------------------------------
        # Compare actual tripinfo against the expected
        # value recorded by each smoke test.
        #
        # Critical for Demand Stress:
        #
        # D0 = 720
        # D1 = 828
        # D2 = 936
        # D3 = 1044
        # D4 = 1152
        # ---------------------------------------------

        if (
            "tripinfo"
            in dataframe.columns
        ):

            if (
                "expected"
                in dataframe.columns
            ):

                checks.append(
                    (
                        dataframe[
                            "tripinfo"
                        ]
                        ==
                        dataframe[
                            "expected"
                        ]
                    ).all()
                )

            else:

                # Backward-compatible fallback for
                # constant-demand dimensions.

                checks.append(
                    (
                        dataframe[
                            "tripinfo"
                        ]
                        == 720
                    ).all()
                )

        # ---------------------------------------------
        # SUMO must terminate normally.
        # ---------------------------------------------

        if (
            "sumo_return_code"
            in dataframe.columns
        ):

            checks.append(
                (
                    dataframe[
                        "sumo_return_code"
                    ]
                    == 0
                ).all()
            )

        # ---------------------------------------------
        # All scenarios must be load-valid.
        # ---------------------------------------------

        if (
            "load_valid"
            in dataframe.columns
        ):

            checks.append(
                dataframe[
                    "load_valid"
                ].astype(bool).all()
            )

        passed = (
            bool(
                checks
            )
            and
            all(
                checks
            )
        )

        result[
            dimension
        ] = {
            "status":
                (
                    "PASS"
                    if passed
                    else "FAIL"
                ),

            "rows":
                len(
                    dataframe
                ),

            "file":
                str(
                    file
                ),
        }

        print(
            f"{dimension}: "
            f"{result[dimension]['status']}"
        )

    return result

# =========================================================
# MAIN
# =========================================================

def main():

    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    print()
    print("=" * 110)
    print(
        "GENSTRESS v1 — PHASE 7B GLOBAL AUDIT"
    )
    print("=" * 110)

    baseline = read_demand(
        BASELINE_FILE
    )

    print()
    print(
        f"Baseline demand : "
        f"{baseline['vehicles']} vehicles"
    )

    print(
        f"Baseline routes : "
        f"{len(baseline['route_set'])}"
    )

    print(
        f"Network SHA256  : "
        f"{sha256_file(NET_FILE)}"
    )

    config_ok = audit_config()

    demand_ok = audit_demand(
        baseline
    )

    asymmetry_ok = audit_asymmetry(
        baseline
    )

    turning_ok = audit_turning(
        baseline
    )

    capacity_ok = audit_capacity()

    pulse_ok = audit_pulse(
        baseline
    )

    smoke = audit_smoke_coverage()

    dataframe = pd.DataFrame(
        AUDIT_ROWS
    )

    dataframe.to_csv(
        AUDIT_CSV,
        index=False,
    )

    structural_pass = all(
        [
            config_ok,
            demand_ok,
            asymmetry_ok,
            turning_ok,
            capacity_ok,
            pulse_ok,
        ]
    )

    dimension_summary = {
        "D":
            bool(
                demand_ok
            ),

        "A":
            bool(
                asymmetry_ok
            ),

        "T":
            bool(
                turning_ok
            ),

        "C":
            bool(
                capacity_ok
            ),

        "P":
            bool(
                pulse_ok
            ),
    }

    smoke_complete = all(
        value[
            "status"
        ]
        == "PASS"

        for value
        in smoke.values()
    )

    summary = {
        "phase":
            "7B",

        "artifact":
            "GenStress v1",

        "baseline_vehicles":
            baseline[
                "vehicles"
            ],

        "baseline_route_groups":
            len(
                baseline[
                    "route_set"
                ]
            ),

        "network_sha256":
            sha256_file(
                NET_FILE
            ),

        "configuration_pass":
            bool(
                config_ok
            ),

        "dimensions":
            dimension_summary,

        "structural_pass":
            bool(
                structural_pass
            ),

        "smoke":
            smoke,

        "operational_smoke_complete":
            bool(
                smoke_complete
            ),
    }

    with AUDIT_JSON.open(
        "w",
        encoding="utf-8",
    ) as stream:

        json.dump(
            summary,
            stream,
            indent=4,
        )

    # =====================================================
    # FINAL CONSOLE SUMMARY
    # =====================================================

    print()
    print("=" * 110)
    print(
        "PHASE 7B GLOBAL AUDIT SUMMARY"
    )
    print("=" * 110)

    print()
    print(
        dataframe[
            [
                "dimension",
                "level",
                "checks_passed",
                "checks_total",
                "status",
                "failed_checks",
            ]
        ].to_string(
            index=False
        )
    )

    print()
    print("-" * 70)

    print(
        f"D Demand      : "
        f"{'PASS' if demand_ok else 'FAIL'}"
    )

    print(
        f"A Asymmetry   : "
        f"{'PASS' if asymmetry_ok else 'FAIL'}"
    )

    print(
        f"T Turning     : "
        f"{'PASS' if turning_ok else 'FAIL'}"
    )

    print(
        f"C Capacity    : "
        f"{'PASS' if capacity_ok else 'FAIL'}"
    )

    print(
        f"P Pulse       : "
        f"{'PASS' if pulse_ok else 'FAIL'}"
    )

    print("-" * 70)

    print(
        f"STRUCTURAL PHASE 7B PASS : "
        f"{structural_pass}"
    )

    print(
        f"ALL SMOKE TESTS COMPLETE : "
        f"{smoke_complete}"
    )

    print()

    if structural_pass:

        print(
            "ALL GENSTRESS v1 PHASE 7B "
            "STRUCTURAL CHECKS PASSED."
        )

    else:

        print(
            "PHASE 7B STRUCTURAL AUDIT FAILED."
        )

    print()
    print(
        f"CSV  : {AUDIT_CSV}"
    )

    print(
        f"JSON : {AUDIT_JSON}"
    )

    # Structural failure is a hard failure.
    # Missing smoke evidence is intentionally NOT
    # treated as a structural failure.

    if not structural_pass:

        raise SystemExit(1)


if __name__ == "__main__":
    main()