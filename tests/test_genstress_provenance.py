"""Phase 7C-4C: isolated Git provenance and integration tests."""

import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from genstress.composition.provenance import (
    CONFIGURATION_FILE, REFERENCE_TAG, ProvenanceError,
    capture_provenance, require_clean_provenance, verify_provenance,
)

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = "D0_A0_T0_C0_P0"


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    if shutil.which("git") is None:
        pytest.skip("Git executable unavailable")
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.name", "GenStress Test")
    git(root, "config", "user.email", "genstress-test@example.invalid")
    git(root, "config", "core.autocrlf", "false")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "config", "tag.gpgsign", "false")
    config = root / CONFIGURATION_FILE
    config.parent.mkdir(parents=True)
    config.write_bytes(b"genstress:\n  version: 1\n")
    (root / ".gitattributes").write_bytes(b"*.yaml text eol=lf\n")
    (root / ".gitignore").write_bytes(b"generated/\n")
    git(root, "add", ".")
    git(root, "commit", "-qm", "Reference")
    git(root, "tag", REFERENCE_TAG)
    (root / "source.py").write_bytes(b"VALUE = 1\n")
    git(root, "add", "source.py")
    git(root, "commit", "-qm", "Composer")
    return root


def codes(root, record):
    return {code for code, _ in verify_provenance(root, record)}


def test_clean_record(repo):
    record = capture_provenance(repo)
    assert record["git_status"] == "clean"
    assert record["git_dirty"] is False
    assert record["git_commit"] == git(repo, "rev-parse", "HEAD")
    assert record["reference_tag_commit"] == git(repo, "rev-parse", REFERENCE_TAG + "^{commit}")
    assert record["configuration_sha256"] == hashlib.sha256((repo / CONFIGURATION_FILE).read_bytes()).hexdigest()
    assert verify_provenance(repo, record) == ()
    require_clean_provenance(repo, record)


def test_capture_deterministic(repo):
    assert capture_provenance(repo) == capture_provenance(repo)


@pytest.mark.parametrize("kind", ["tracked", "untracked", "staged"])
def test_dirty_record_rejected(repo, kind):
    if kind == "tracked":
        (repo / "source.py").write_bytes(b"VALUE = 2\n")
    elif kind == "untracked":
        (repo / "untracked.py").write_bytes(b"VALUE = 3\n")
    else:
        (repo / "source.py").write_bytes(b"VALUE = 4\n")
        git(repo, "add", "source.py")
    record = capture_provenance(repo)
    assert record["git_dirty"] is True
    assert record["git_status"] == "dirty"
    with pytest.raises(ProvenanceError, match="clean"):
        require_clean_provenance(repo, record)


def test_ignored_output_does_not_mark_dirty(repo):
    (repo / "generated").mkdir()
    (repo / "generated" / "scenario.xml").write_bytes(b"<routes/>\n")
    assert capture_provenance(repo)["git_dirty"] is False


def test_no_git_is_not_clean(tmp_path):
    record = capture_provenance(tmp_path)
    assert record["git_status"] == "unavailable"
    assert record["git_dirty"] is None
    with pytest.raises(ProvenanceError):
        require_clean_provenance(tmp_path, record)


def test_missing_reference_tag(repo):
    git(repo, "tag", "-d", REFERENCE_TAG)
    record = capture_provenance(repo)
    assert record["reference_tag_commit"] is None
    assert "tag_commit" in codes(repo, record)


def test_historical_commit_after_head_moves(repo):
    record = capture_provenance(repo)
    (repo / CONFIGURATION_FILE).write_bytes(b"genstress:\n  version: 2\n")
    git(repo, "add", CONFIGURATION_FILE)
    git(repo, "commit", "-qm", "New config")
    assert git(repo, "rev-parse", "HEAD") != record["git_commit"]
    assert verify_provenance(repo, record) == ()


def test_crlf_config_checkout(repo):
    config = repo / CONFIGURATION_FILE
    original = capture_provenance(repo)
    (repo / ".gitattributes").write_bytes(b"*.yaml text eol=crlf\n")
    git(repo, "add", ".gitattributes")
    git(repo, "commit", "-qm", "CRLF checkout policy")
    config.unlink()
    git(repo, "checkout", "--", CONFIGURATION_FILE)
    assert b"\r\n" in config.read_bytes()
    converted = capture_provenance(repo)
    assert converted["configuration_sha256"] != original["configuration_sha256"]
    assert converted["configuration_lf_sha256"] == original["configuration_lf_sha256"]
    assert converted["git_dirty"] is False
    assert verify_provenance(repo, converted) == ()


@pytest.mark.parametrize("field,value,expected", [
    ("git_commit", "0" * 40, "commit_exists"),
    ("reference_tag_commit", "0" * 40, "tag_identity"),
    ("configuration_lf_sha256", "0" * 64, "config_history"),
    ("configuration_sha256", "0" * 64, "config_raw_history"),
    ("configuration_file", "../../other.yaml", "config_path"),
    ("git_dirty", 0, "clean"),
])
def test_tampered_metadata_rejected(repo, field, value, expected):
    record = capture_provenance(repo)
    record[field] = value
    assert expected in codes(repo, record)


def test_reference_tag_moved(repo):
    record = capture_provenance(repo)
    git(repo, "tag", "-f", REFERENCE_TAG, "HEAD")
    assert "tag_identity" in codes(repo, record)


def test_detached_head_is_supported(repo):
    git(repo, "checkout", "--detach", "-q", "HEAD")
    record = capture_provenance(repo)
    assert record["git_branch"] is None
    assert verify_provenance(repo, record) == ()


# Integration tests require the real GenStress project and the edits to
# composer.py and integrity.py described in the Phase 7C-4C instructions.
@pytest.mark.parametrize("legacy", [False, True])
def test_integration_manifest_and_audit(tmp_path, legacy):
    from genstress.composition.composer import GenStressComposer
    from genstress.composition.integrity import GenStressIntegrityAuditor

    output = tmp_path / "composed"
    result = GenStressComposer(project_root=ROOT, output_root=output).compose(SCENARIO)
    manifest_path = Path(result.manifest_file)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["provenance"] == capture_provenance(ROOT)
    if legacy:
        manifest.pop("provenance")
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    auditor = GenStressIntegrityAuditor(project_root=ROOT, output_root=output)
    assert auditor.audit(SCENARIO).passed
    strict = auditor.audit(SCENARIO, require_provenance=True)
    if legacy:
        assert not strict.passed
        assert "I16.record" in {c.code for c in strict.failures}
    else:
        expected = verify_provenance(ROOT, manifest["provenance"])
        assert strict.passed is (not expected)
        assert {c.code for c in strict.failures} == {f"I16.{code}" for code, _ in expected}


def test_integration_strict_rejects_before_output(tmp_path, monkeypatch):
    from genstress.composition import composer as module
    output = tmp_path / "composed"
    record = copy.deepcopy(capture_provenance(ROOT))
    record.update(git_dirty=True, git_status="dirty")
    monkeypatch.setattr(module, "capture_provenance", lambda root: record)
    composer = module.GenStressComposer(project_root=ROOT, output_root=output)
    with pytest.raises(ProvenanceError):
        composer.compose(SCENARIO, require_clean_git=True)
    assert not output.exists()


def test_integration_strict_clean_generation(tmp_path):
    """Use a synthetic local commit with the actual source and neutral inputs."""
    if shutil.which("git") is None:
        pytest.skip("Git executable unavailable")
    root = tmp_path / "project"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.name", "GenStress Test")
    git(root, "config", "user.email", "genstress-test@example.invalid")
    git(root, "config", "core.autocrlf", "false")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "config", "tag.gpgsign", "false")
    shutil.copytree(ROOT / "src" / "genstress", root / "src" / "genstress",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    network = Path("networks/N1_corridor6")
    for rel in (Path(CONFIGURATION_FILE), network / "N1.net.xml",
                network / "demand_od0.rou.xml"):
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, target)
    for family, level in (("demand", "D0"), ("asymmetry", "A0"),
                          ("turning", "T0"), ("pulse", "P0"), ("capacity", "C0")):
        rel = network / "genstress_v1" / family / level
        shutil.copytree(ROOT / rel, root / rel)
    (root / ".gitignore").write_text("__pycache__/\n*.pyc\n/networks/N1_corridor6/genstress_v1/composed/\n", encoding="utf-8")
    git(root, "add", ".")
    git(root, "commit", "-qm", "Synthetic integration fixture")
    git(root, "tag", REFERENCE_TAG)
    script = (
        "import sys,json; from pathlib import Path; "
        "root=Path.cwd(); sys.path.insert(0,str(root/'src')); "
        "from genstress.composition.composer import GenStressComposer; "
        "from genstress.composition.integrity import GenStressIntegrityAuditor; "
        "r=GenStressComposer(project_root=root).compose('D0_A0_T0_C0_P0',require_clean_git=True); "
        "m=json.loads(Path(r.manifest_file).read_text(encoding='utf-8')); "
        "assert m['provenance']['git_dirty'] is False; "
        "a=GenStressIntegrityAuditor(project_root=root).audit(r.scenario_id,require_provenance=True); "
        "assert a.passed,a.format_report(); print('STRICT PASS')"
    )
    result = subprocess.run([sys.executable, "-B", "-c", script], cwd=root,
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "STRICT PASS" in result.stdout
    assert git(root, "status", "--porcelain") == ""







# =========================================================
# PHASE 7C-4C-1
# PROVENANCE CONTROL FLOW REGRESSION
# =========================================================

import json
from pathlib import Path

import pytest

import genstress.composition.integrity as integrity_module

from genstress.composition.composer import (
    GenStressComposer,
)

from genstress.composition.integrity import (
    GenStressIntegrityAuditor,
)


@pytest.mark.parametrize(
    "scenario_id",
    [
        "D0_A0_T0_C0_P0",
        "D3_AW1_TL1_C3_P2",
    ],
)
@pytest.mark.parametrize(
    "mode",
    [
        "ordinary",
        "strict_accept",
        "strict_reject",
    ],
)
def test_i16_control_flow_regression(
    tmp_path,
    monkeypatch,
    scenario_id,
    mode,
):

    project_root = (
        Path(__file__)
        .resolve()
        .parents[1]
    )

    output_root = (
        tmp_path
        / "composed"
    )

    composer = GenStressComposer(
        project_root=project_root,
        output_root=output_root,
    )

    composer.compose(
        scenario_id
    )

    calls = []

    # -----------------------------------------------------
    # Controlled provenance verifier
    # -----------------------------------------------------

    def fake_verify_provenance(
        project_root,
        provenance,
    ):

        calls.append(
            provenance
        )

        if mode == "strict_reject":

            return [
                (
                    "regression_probe",
                    "Controlled provenance failure",
                )
            ]

        return []

    monkeypatch.setattr(
        integrity_module,
        "verify_provenance",
        fake_verify_provenance,
    )

    auditor = GenStressIntegrityAuditor(
        project_root=project_root,
        output_root=output_root,
    )

    strict = (
        mode != "ordinary"
    )

    result = auditor.audit(
        scenario_id,
        require_provenance=strict,
    )

    all_codes = {
        check.code
        for check in result.checks
    }

    failed_codes = {
        check.code
        for check in result.failures
    }

    # -----------------------------------------------------
    # ORDINARY AUDIT
    # -----------------------------------------------------

    if mode == "ordinary":

        assert result.passed is True

        assert len(calls) == 0

        assert not any(
            code.startswith("I16.")
            for code in all_codes
        )

    # -----------------------------------------------------
    # STRICT AUDIT ACCEPTED
    # -----------------------------------------------------

    elif mode == "strict_accept":

        assert result.passed is True

        assert len(calls) == 1

        assert (
            "I16.provenance"
            in all_codes
        )

        assert (
            "I16.provenance"
            not in failed_codes
        )

    # -----------------------------------------------------
    # STRICT AUDIT REJECTED
    # -----------------------------------------------------

    else:

        assert result.passed is False

        assert result.status == "FAIL"

        assert len(calls) == 1

        assert (
            "I16.regression_probe"
            in failed_codes
        )


# =========================================================
# LEGACY SCENARIOS MUST FAIL STRICT PROVENANCE
# =========================================================

@pytest.mark.parametrize(
    "scenario_id",
    [
        "D0_A0_T0_C0_P0",
        "D3_AW1_TL1_C3_P2",
    ],
)
def test_i16_legacy_rejected_for_all_scenarios(
    tmp_path,
    scenario_id,
):

    project_root = (
        Path(__file__)
        .resolve()
        .parents[1]
    )

    output_root = (
        tmp_path
        / "composed"
    )

    composer = GenStressComposer(
        project_root=project_root,
        output_root=output_root,
    )

    generated = composer.compose(
        scenario_id
    )

    manifest_file = Path(
        generated.manifest_file
    )

    manifest = json.loads(
        manifest_file.read_text(
            encoding="utf-8"
        )
    )

    # Simulate a legacy manifest.

    manifest.pop(
        "provenance",
        None,
    )

    manifest_file.write_text(
        json.dumps(
            manifest,
            indent=2,
            sort_keys=True,
        ) + "\n",
        encoding="utf-8",
    )

    auditor = GenStressIntegrityAuditor(
        project_root=project_root,
        output_root=output_root,
    )

    # -----------------------------------------------------
    # Legacy scenario remains structurally valid.
    # -----------------------------------------------------

    ordinary = auditor.audit(
        scenario_id,
        require_provenance=False,
    )

    assert ordinary.passed is True

    # -----------------------------------------------------
    # But strict provenance must reject it.
    # -----------------------------------------------------

    strict = auditor.audit(
        scenario_id,
        require_provenance=True,
    )

    assert strict.passed is False

    assert strict.status == "FAIL"

    failed_codes = {
        check.code
        for check in strict.failures
    }

    assert (
        "I16.record"
        in failed_codes
    )