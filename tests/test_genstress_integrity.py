"""Phase 7C-4B: positive controls and integrity fault injection tests."""

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from genstress.composition.composer import GenStressComposer
from genstress.composition.integrity import GenStressIntegrityAuditor


ROOT = Path(__file__).resolve().parents[1]
NETWORK_REL = Path("networks") / "N1_corridor6"
GENSTRESS_REL = NETWORK_REL / "genstress_v1"
COMPOSED_REL = GENSTRESS_REL / "composed"

NEUTRAL = "D0_A0_T0_C0_P0"
INTERMEDIATE = "D2_AE1_TR1_C2_P3"
MAXIMUM = "D4_AE2_TR2_C4_P4"
SCENARIOS = (NEUTRAL, INTERMEDIATE, MAXIMUM)

STAGES = {
    "D": "stages/01_D/demand.rou.xml",
    "A": "stages/02_A/demand.rou.xml",
    "T": "stages/03_T/demand.rou.xml",
    "P": "stages/04_P/demand.rou.xml",
}


def digest(file):
    return hashlib.sha256(Path(file).read_bytes()).hexdigest()


def copy_reference(relative_path, destination_root):
    source = ROOT / relative_path
    destination = destination_root / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


@pytest.fixture(scope="module")
def reference_project(tmp_path_factory):
    """Build a private reference project; never touch real output directories."""
    root = tmp_path_factory.mktemp("genstress_integrity_reference")

    for filename in ("demand_od0.rou.xml", "N1.net.xml"):
        copy_reference(NETWORK_REL / filename, root)

    for level in ("D0", "D2", "D4"):
        copy_reference(
            GENSTRESS_REL / "demand" / level / f"demand_{level.lower()}.rou.xml",
            root,
        )

    for level in ("C0", "C2", "C4"):
        copy_reference(
            GENSTRESS_REL / "capacity" / level / f"capacity_{level.lower()}.add.xml",
            root,
        )

    # The real project supplies the validated operators and 7B artifacts.
    # The composer writes only into the private temporary output directory.
    composer = GenStressComposer(
        project_root=ROOT,
        output_root=root / COMPOSED_REL,
    )
    for scenario_id in SCENARIOS:
        composer.compose(scenario_id)

    return root


@pytest.fixture
def sandbox(tmp_path, reference_project):
    """Each test receives a fresh, isolated copy of the reference project."""
    root = tmp_path / "project"
    shutil.copytree(reference_project, root)
    return root


def audit(root, scenario_id):
    return GenStressIntegrityAuditor(project_root=root).audit(scenario_id)


def scenario_dir(root, scenario_id):
    return root / COMPOSED_REL / scenario_id


def read_manifest(directory):
    return json.loads((directory / "manifest.json").read_text(encoding="utf-8"))


def write_manifest(directory, manifest):
    (directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def alter_bytes(file):
    # Appending an XML comment changes SHA256 without requiring invalid XML.
    file = Path(file)
    with file.open("ab") as stream:
        stream.write(b"\n<!-- phase7c-4b fault injection -->\n")
    return digest(file)


@pytest.mark.parametrize("scenario_id", SCENARIOS)
def test_fi01_clean_scenario_passes(sandbox, scenario_id):
    result = audit(sandbox, scenario_id)
    assert result.passed, result.format_report()
    assert result.status == "PASS"
    assert result.failed_checks == 0
    assert result.total_checks >= 90


FAULTS = (
    ("FI-02", "I10.demand_hash"),
    ("FI-03", "I10.capacity_hash"),
    ("FI-04", "I08.stage_D.output_hash"),
    ("FI-05", "I08.stage_A.output_hash"),
    ("FI-06", "I08.stage_T.output_hash"),
    ("FI-07", "I08.stage_P.output_hash"),
    ("FI-08", "I08.stage_A.physical.file"),
    ("FI-09", "I01.manifest_file"),
    ("FI-10", "I01.manifest_json"),
    ("FI-11", "I01.manifest_json"),
    ("FI-12", "I02.manifest_scenario_id"),
    ("FI-13", "I03.stress_vector"),
    ("FI-14", "I04.normalized_vector"),
    ("FI-15", "I05.demand_order"),
    ("FI-16", "I09.chain_A"),
    ("FI-17", "I10.demand_hash"),
    ("FI-18", "I08.stage_A.path"),
    ("FI-19", "I07.network_hash"),
    ("FI-20", "I06.baseline_hash"),
    ("FI-21", "I11.final_demand_equals_P"),
    ("FI-22", "I12.capacity_equivalence"),
    ("FI-23", "I13.D_stage_equivalence"),
    ("FI-24", "I15.neutral_final_demand"),
)


def inject_fault(root, directory, case):
    manifest_file = directory / "manifest.json"

    direct_files = {
        "FI-02": directory / "demand.rou.xml",
        "FI-03": directory / "capacity.add.xml",
        "FI-04": directory / STAGES["D"],
        "FI-05": directory / STAGES["A"],
        "FI-06": directory / STAGES["T"],
        "FI-07": directory / STAGES["P"],
        "FI-19": root / NETWORK_REL / "N1.net.xml",
        "FI-20": root / NETWORK_REL / "demand_od0.rou.xml",
    }
    if case in direct_files:
        alter_bytes(direct_files[case])
        return

    if case == "FI-08":
        (directory / STAGES["A"]).unlink()
        return
    if case == "FI-09":
        manifest_file.unlink()
        return
    if case == "FI-10":
        manifest_file.write_text('{"scenario_id":', encoding="utf-8")
        return
    if case == "FI-11":
        original = manifest_file.read_text(encoding="utf-8")
        # Insert a duplicate key while retaining otherwise valid JSON.
        assert original.lstrip().startswith("{")
        manifest_file.write_text(
            '{"scenario_id": "duplicate",' + original.lstrip()[1:],
            encoding="utf-8",
        )
        return

    manifest = read_manifest(directory)
    trace = manifest["composition_trace"]

    if case == "FI-12":
        manifest["scenario_id"] = NEUTRAL
    elif case == "FI-13":
        manifest["stress_vector"]["D"] = "D3"
    elif case == "FI-14":
        manifest["normalized_vector"]["z_A"] = 0.0
    elif case == "FI-15":
        manifest["operator_order"]["demand"] = ["A", "D", "T", "P"]
    elif case == "FI-16":
        trace[1]["input_sha256"] = "0" * 64
    elif case == "FI-17":
        manifest["outputs"]["demand"]["sha256"] = "0" * 64
    elif case == "FI-18":
        trace[1]["output_file"] = "../../outside.rou.xml"
    elif case == "FI-21":
        # The final file agrees with its declared hash, but not stage P.
        manifest["outputs"]["demand"]["sha256"] = alter_bytes(
            directory / "demand.rou.xml"
        )
    elif case == "FI-22":
        # The capacity file agrees with the manifest, but not canonical C4.
        manifest["outputs"]["capacity"]["sha256"] = alter_bytes(
            directory / "capacity.add.xml"
        )
    elif case == "FI-23":
        # Repair the local hash chain, but D no longer matches canonical D4.
        new_hash = alter_bytes(directory / STAGES["D"])
        trace[0]["output_sha256"] = new_hash
        trace[1]["input_sha256"] = new_hash
    elif case == "FI-24":
        # Keep D canonical; modify the neutral A/T/P artifacts and final
        # demand consistently, including every relevant chain entry.
        previous_hash = digest(directory / STAGES["D"])
        for index, operator in enumerate(("A", "T", "P"), start=1):
            new_hash = alter_bytes(directory / STAGES[operator])
            trace[index]["input_sha256"] = previous_hash
            trace[index]["output_sha256"] = new_hash
            previous_hash = new_hash
        shutil.copy2(directory / STAGES["P"], directory / "demand.rou.xml")
        manifest["outputs"]["demand"]["sha256"] = previous_hash
    else:
        raise AssertionError(f"Unknown fault: {case}")

    write_manifest(directory, manifest)


@pytest.mark.parametrize(
    "case,expected_code", FAULTS, ids=[case for case, _ in FAULTS]
)
def test_injected_fault_is_detected(sandbox, case, expected_code):
    scenario_id = NEUTRAL if case == "FI-24" else MAXIMUM
    directory = scenario_dir(sandbox, scenario_id)

    # A clean precondition prevents false credit for pre-existing faults.
    before = audit(sandbox, scenario_id)
    assert before.passed, before.format_report()

    inject_fault(sandbox, directory, case)
    result = audit(sandbox, scenario_id)

    assert result.passed is False, result.format_report()
    assert result.status == "FAIL"
    assert result.failed_checks > 0
    failed_codes = {check.code for check in result.failures}
    assert expected_code in failed_codes, result.format_report()

    # For the coordinated cases, prove the primary hash checks still pass.
    # This demonstrates that the secondary cross-check caused the rejection.
    if case in ("FI-21", "FI-22", "FI-23", "FI-24"):
        expected_failures = {
            "FI-21": {"I11.final_demand_equals_P"},
            "FI-22": {"I12.capacity_equivalence"},
            "FI-23": {"I13.D_stage_equivalence"},
            "FI-24": {
                "I15.neutral_final_demand", "I15.neutral_stage_A",
                "I15.neutral_stage_T", "I15.neutral_stage_P",
            },
        }
        assert failed_codes == expected_failures[case], result.format_report()


def tree_hashes(root):
    return {
        path.relative_to(root).as_posix(): digest(path)
        for path in root.rglob("*") if path.is_file()
    }


def test_auditor_does_not_modify_artifacts(sandbox):
    # Check read-only behavior both for PASS and FAIL paths.
    before = tree_hashes(sandbox)
    result = audit(sandbox, MAXIMUM)
    assert result.passed, result.format_report()
    assert tree_hashes(sandbox) == before

    directory = scenario_dir(sandbox, MAXIMUM)
    inject_fault(sandbox, directory, "FI-05")
    before = tree_hashes(sandbox)
    result = audit(sandbox, MAXIMUM)
    assert not result.passed, result.format_report()
    assert tree_hashes(sandbox) == before
