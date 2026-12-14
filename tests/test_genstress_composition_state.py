from pathlib import Path


from genstress.composition.state import (
    DemandSnapshot,
)


ROOT = Path(__file__).resolve().parents[1]


BASELINE = (
    ROOT
    / "networks"
    / "N1_corridor6"
    / "demand_od0.rou.xml"
)


def test_baseline_snapshot():

    snapshot = (
        DemandSnapshot.from_file(
            BASELINE
        )
    )

    assert (
        snapshot.vehicle_count
        == 720
    )

    assert (
        len(
            snapshot.vehicle_ids
        )
        == 720
    )

    assert (
        len(
            snapshot.active_routes
        )
        == 62
    )


def test_snapshot_is_deterministic():

    first = (
        DemandSnapshot.from_file(
            BASELINE
        )
    )

    second = (
        DemandSnapshot.from_file(
            BASELINE
        )
    )

    assert (
        first.sha256
        ==
        second.sha256
    )

    assert (
        first.vehicle_ids
        ==
        second.vehicle_ids
    )

    assert (
        first.route_counts
        ==
        second.route_counts
    )

    assert (
        first.departures_by_id
        ==
        second.departures_by_id
    )