from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import hashlib
import xml.etree.ElementTree as ET


# =========================================================
# HASH
# =========================================================

def sha256_file(file):

    file = Path(file)

    digest = hashlib.sha256()

    with file.open("rb") as stream:

        for block in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):

            digest.update(block)

    return digest.hexdigest()


# =========================================================
# ROUTE SIGNATURE
# =========================================================

def route_signature(vehicle):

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
# DEMAND SNAPSHOT
# =========================================================

@dataclass(frozen=True)
class DemandSnapshot:

    file: str

    sha256: str

    vehicle_count: int

    vehicle_ids: frozenset

    route_counts: tuple

    active_routes: frozenset

    departures_by_id: tuple

    # -----------------------------------------------------
    # Construct snapshot from demand file
    # -----------------------------------------------------

    @classmethod
    def from_file(
        cls,
        file,
    ):

        file = Path(file)

        if not file.exists():

            raise FileNotFoundError(
                file
            )

        root = (
            ET.parse(file)
            .getroot()
        )

        vehicles = list(
            root.findall(
                "vehicle"
            )
        )

        ids = []

        routes = Counter()

        departures = []

        for vehicle in vehicles:

            vehicle_id = (
                vehicle.attrib.get(
                    "id"
                )
            )

            if vehicle_id is None:

                raise ValueError(
                    "Every composed-demand "
                    "vehicle must have an id."
                )

            ids.append(
                vehicle_id
            )

            routes[
                route_signature(
                    vehicle
                )
            ] += 1

            depart_value = (
                vehicle.attrib.get(
                    "depart"
                )
            )

            if depart_value is None:

                raise ValueError(
                    f"Vehicle {vehicle_id!r} "
                    f"has no depart attribute."
                )

            try:

                depart = float(
                    depart_value
                )

            except ValueError as exc:

                raise ValueError(
                    f"Vehicle {vehicle_id!r} "
                    f"has non-numeric depart="
                    f"{depart_value!r}."
                ) from exc

            departures.append(
                (
                    vehicle_id,
                    depart,
                )
            )

        if (
            len(ids)
            !=
            len(set(ids))
        ):

            raise ValueError(
                "Duplicate vehicle IDs "
                "detected."
            )

        return cls(
            file=str(file),

            sha256=sha256_file(
                file
            ),

            vehicle_count=len(
                vehicles
            ),

            vehicle_ids=frozenset(
                ids
            ),

            route_counts=tuple(
                sorted(
                    routes.items()
                )
            ),

            active_routes=frozenset(
                routes.keys()
            ),

            departures_by_id=tuple(
                sorted(
                    departures
                )
            ),
        )

    # -----------------------------------------------------
    # Recover route counter
    # -----------------------------------------------------

    def route_counter(self):

        return Counter(
            dict(
                self.route_counts
            )
        )

    # -----------------------------------------------------
    # Recover departure dictionary
    # -----------------------------------------------------

    def departure_dict(self):

        return dict(
            self.departures_by_id
        )


# =========================================================
# STAGE TRACE
# =========================================================

@dataclass(frozen=True)
class StageTraceEntry:

    stage: str

    operator: str

    input_sha256: str

    output_sha256: str

    output_file: str


# =========================================================
# COMPOSITION STATE
# =========================================================

@dataclass
class CompositionState:

    scenario_id: str

    baseline_demand_file: str

    network_file: str

    current_demand_file: str

    current_stage: str = "BASELINE"

    capacity_file: str | None = None

    trace: list = field(
        default_factory=list
    )

    # -----------------------------------------------------
    # Snapshot current demand
    # -----------------------------------------------------

    def snapshot(self):

        return (
            DemandSnapshot.from_file(
                self.current_demand_file
            )
        )

    # -----------------------------------------------------
    # Baseline snapshot
    # -----------------------------------------------------

    def baseline_snapshot(self):

        return (
            DemandSnapshot.from_file(
                self.baseline_demand_file
            )
        )

    # -----------------------------------------------------
    # Advance demand stage
    # -----------------------------------------------------

    def advance_demand(
        self,
        *,
        operator,
        output_file,
    ):

        before = self.snapshot()

        after = (
            DemandSnapshot.from_file(
                output_file
            )
        )

        self.trace.append(
            StageTraceEntry(
                stage=operator,

                operator=operator,

                input_sha256=
                    before.sha256,

                output_sha256=
                    after.sha256,

                output_file=
                    str(
                        output_file
                    ),
            )
        )

        self.current_demand_file = str(
            output_file
        )

        self.current_stage = operator

        return after

    # -----------------------------------------------------
    # Attach capacity artifact
    # -----------------------------------------------------

    def attach_capacity(
        self,
        file,
    ):

        self.capacity_file = str(
            file
        )

    # -----------------------------------------------------
    # Serialisable trace
    # -----------------------------------------------------

    def trace_as_dicts(self):

        return [
            {
                "stage":
                    entry.stage,

                "operator":
                    entry.operator,

                "input_sha256":
                    entry.input_sha256,

                "output_sha256":
                    entry.output_sha256,

                "output_file":
                    entry.output_file,
            }

            for entry
            in self.trace
        ]