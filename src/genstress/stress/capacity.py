from pathlib import Path

import hashlib
import json
import math
import xml.etree.ElementTree as ET

import sumolib


# =========================================================
# EXCEPTION
# =========================================================

class CapacityStressError(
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
# TARGET INSPECTION
# =========================================================

def inspect_target_lanes(
    *,
    net_file,
    target_lanes,
):

    net_file = Path(
        net_file
    )


    if not net_file.exists():

        raise FileNotFoundError(
            net_file
        )


    net = sumolib.net.readNet(
        str(
            net_file
        )
    )


    lane_records = []


    for lane_id in target_lanes:

        try:

            lane = net.getLane(
                lane_id
            )

        except KeyError as exc:

            raise CapacityStressError(
                f"Unknown target lane: "
                f"{lane_id}"
            ) from exc


        edge = lane.getEdge()


        lane_records.append(
            {
                "lane_id":
                    lane.getID(),

                "edge_id":
                    edge.getID(),

                "speed_mps":
                    float(
                        lane.getSpeed()
                    ),

                "speed_kmh":
                    float(
                        lane.getSpeed()
                        * 3.6
                    ),

                "length_m":
                    float(
                        lane.getLength()
                    ),
            }
        )


    return lane_records


# =========================================================
# SPEED VALIDATION
# =========================================================

def common_baseline_speed(
    lane_records,
):
    """
    CapacityStressOperator v1 uses one VSS covering all
    four lanes.

    Therefore all target lanes must have the same nominal
    speed in this version of the operator.
    """

    speeds = [
        record[
            "speed_mps"
        ]
        for record
        in lane_records
    ]


    if not speeds:

        raise CapacityStressError(
            "No target lanes supplied."
        )


    reference = speeds[0]


    for speed in speeds[1:]:

        if not math.isclose(
            speed,
            reference,
            rel_tol=0.0,
            abs_tol=1e-9,
        ):

            raise CapacityStressError(
                "CapacityStressOperator v1 "
                "requires equal baseline speeds "
                "on all target lanes."
            )


    return float(
        reference
    )


# =========================================================
# BUILD ADDITIONAL XML
# =========================================================

def build_capacity_xml(
    *,
    output_file,
    level,
    target_lanes,
    begin_s,
    end_s,
    stressed_speed_mps,
    active,
):

    output_file = Path(
        output_file
    )


    root = ET.Element(
        "additional"
    )


    # -----------------------------------------------------
    # C0 is intentionally an empty additional file.
    #
    # This lets SUMO load C0 through the same experimental
    # pipeline without introducing any network change.
    # -----------------------------------------------------

    if active:

        vss = ET.SubElement(
            root,
            "variableSpeedSign",
            {
                "id":
                    (
                        f"GS_CAPACITY_"
                        f"{level}"
                    ),

                "lanes":
                    " ".join(
                        target_lanes
                    ),
            },
        )


        ET.SubElement(
            vss,
            "step",
            {
                "time":
                    str(
                        int(
                            begin_s
                        )
                    ),

                "speed":
                    (
                        f"{stressed_speed_mps:.6f}"
                    ),
            },
        )


        # Negative speed restores the original network
        # speed after the stress window.

        ET.SubElement(
            vss,
            "step",
            {
                "time":
                    str(
                        int(
                            end_s
                        )
                    ),

                "speed":
                    "-1",
            },
        )


    ET.indent(
        root,
        space="    ",
    )


    tree = ET.ElementTree(
        root
    )


    output_file.parent.mkdir(
        parents=True,
        exist_ok=True,
    )


    tree.write(
        output_file,
        encoding="UTF-8",
        xml_declaration=True,
    )


# =========================================================
# MAIN OPERATOR
# =========================================================

def generate_capacity_stress(
    *,
    net_file,
    output_file,
    level,
    stress_value,
    speed_factor,
    target_lanes,
    begin_s,
    end_s,
    manifest_file=None,
):

    net_file = Path(
        net_file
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
        <
        speed_factor
        <=
        1.0
    ):

        raise ValueError(
            "speed_factor must be "
            "within (0, 1]."
        )


    if end_s <= begin_s:

        raise ValueError(
            "Capacity-stress end time "
            "must be greater than begin time."
        )


    if not target_lanes:

        raise CapacityStressError(
            "At least one target lane "
            "is required."
        )


    if len(
        target_lanes
    ) != len(
        set(
            target_lanes
        )
    ):

        raise CapacityStressError(
            "Target lane list contains "
            "duplicates."
        )


    # =====================================================
    # INSPECT NETWORK
    # =====================================================

    lane_records = (
        inspect_target_lanes(
            net_file=
                net_file,

            target_lanes=
                target_lanes,
        )
    )


    baseline_speed_mps = (
        common_baseline_speed(
            lane_records
        )
    )


    # =====================================================
    # STRESSED SPEED
    # =====================================================

    stressed_speed_mps = (
        baseline_speed_mps
        * speed_factor
    )


    stressed_speed_kmh = (
        stressed_speed_mps
        * 3.6
    )


    active = (
        stress_value > 1e-12
        and
        speed_factor < 1.0 - 1e-12
    )


    # =====================================================
    # C0 CONSISTENCY
    # =====================================================

    if level == "C0":

        if not math.isclose(
            stress_value,
            0.0,
            abs_tol=1e-12,
        ):

            raise CapacityStressError(
                "C0 must have "
                "stress_value = 0."
            )


        if not math.isclose(
            speed_factor,
            1.0,
            abs_tol=1e-12,
        ):

            raise CapacityStressError(
                "C0 must have "
                "speed_factor = 1."
            )


        active = False


    # =====================================================
    # GENERATE XML
    # =====================================================

    build_capacity_xml(
        output_file=
            output_file,

        level=
            level,

        target_lanes=
            target_lanes,

        begin_s=
            begin_s,

        end_s=
            end_s,

        stressed_speed_mps=
            stressed_speed_mps,

        active=
            active,
    )


    # =====================================================
    # TARGET EDGES
    # =====================================================

    target_edges = sorted(
        {
            record[
                "edge_id"
            ]
            for record
            in lane_records
        }
    )


    # =====================================================
    # DIRECTIONAL STRUCTURE
    # =====================================================

    lanes_per_edge = {}


    for edge_id in target_edges:

        lanes_per_edge[
            edge_id
        ] = sum(
            record[
                "edge_id"
            ]
            == edge_id

            for record
            in lane_records
        )


    # =====================================================
    # MANIFEST
    # =====================================================

    manifest = {
        "operator":
            "CapacityStressOperator",

        "version":
            "1.0-development",

        "mechanism":
            "localized_speed_restriction",

        "level":
            level,

        "stress_value":
            float(
                stress_value
            ),

        "speed_factor":
            float(
                speed_factor
            ),

        "active":
            bool(
                active
            ),

        "begin_s":
            float(
                begin_s
            ),

        "end_s":
            float(
                end_s
            ),

        "duration_s":
            float(
                end_s
                - begin_s
            ),

        "target_edges":
            target_edges,

        "target_lanes":
            list(
                target_lanes
            ),

        "target_lane_count":
            len(
                target_lanes
            ),

        "lanes_per_edge":
            lanes_per_edge,

        "baseline_speed_mps":
            float(
                baseline_speed_mps
            ),

        "baseline_speed_kmh":
            float(
                baseline_speed_mps
                * 3.6
            ),

        "stressed_speed_mps":
            float(
                stressed_speed_mps
            ),

        "stressed_speed_kmh":
            float(
                stressed_speed_kmh
            ),

        "speed_reduction_pct":
            float(
                100.0
                * (
                    1.0
                    - speed_factor
                )
            ),

        "lane_properties":
            lane_records,

        "network_topology_modified":
            False,

        "lane_availability_modified":
            False,

        "route_set_modified":
            False,

        "directionally_symmetric":
            (
                len(
                    target_edges
                )
                == 2

                and

                len(
                    set(
                        lanes_per_edge.values()
                    )
                )
                == 1
            ),

        "net_file":
            str(
                net_file
            ),

        "output_file":
            str(
                output_file
            ),

        "net_sha256":
            sha256_file(
                net_file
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