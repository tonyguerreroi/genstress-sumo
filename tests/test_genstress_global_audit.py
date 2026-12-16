"""Phase 7C-4E-1C.3: tests of the hardened global integrity auditor.

All reports, Git responses and pytest responses are synthetic. This suite
never launches the global audit CLI as a subprocess, never executes SUMO,
and never modifies the real network, artifacts or Git working tree.
Run with pytest from the project root.
"""

from __future__ import annotations

import contextlib
import csv
import importlib.util
import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


# Load the exact script being tested, independently of PYTHONPATH.
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "audit_genstress_phase7c4.py"
SPEC = importlib.util.spec_from_file_location("genstress_global_audit_under_test", SCRIPT)
if SPEC is None or SPEC.loader is None:
    raise ImportError(f"Cannot load global auditor: {SCRIPT}")
audit = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audit)

# Frozen reference values, deliberately independent of constants in the script.
REFERENCE_COMMIT = "1f1736614c6fc8da0490188f8650906e3a0abed2"
HEAD = "a" * 40
SCENARIO_CHECKS = {
    "D0_A0_T0_C0_P0": 95,
    "D2_AE1_TR1_C2_P3": 90,
    "D4_AE2_TR2_C4_P4": 90,
    "D3_AW1_TL1_C3_P2": 90,
}
VERIFIED = "D3_AW1_TL1_C3_P2"
LEGACY = set(SCENARIO_CHECKS) - {VERIFIED}
FAULT_IDS = [f"FI-{i:02d}" for i in range(2, 25)]
TARGET_COUNTS = {"integrity": 27, "provenance": 30, "audit_cli": 18}
BASELINE_REGRESSION = 302
SUMMARY_FIELDS = (
    "scenario_id", "status", "total_checks", "passed_checks",
    "failed_checks", "provenance_status", "error",
)
FAILURE_FIELDS = ("scenario_id", "code", "message")


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def batch_reports(root, mode):
    """Construct a valid synthetic report set in the real CLI's schema."""
    records, failures = [], []
    for sid, n in sorted(SCENARIO_CHECKS.items()):
        checks = [{"code": f"SYN.{i}", "passed": True, "message": f"check {i}"}
                  for i in range(n)]
        legacy = sid in LEGACY
        provenance = "NOT_REQUESTED"
        if mode == "strict":
            code = "I16.record" if legacy else "I16.provenance"
            provenance = "FAILED" if legacy else "VERIFIED"
            checks.append({"code": code, "passed": not legacy, "message": "provenance check"})
            if legacy:
                failures.append({"scenario_id": sid, "code": code, "message": "provenance check"})
        passed_checks = sum(c["passed"] for c in checks)
        ok = passed_checks == len(checks)
        records.append({
            "scenario_id": sid, "scenario_dir": str(root / sid),
            "status": "PASS" if ok else "FAIL", "passed": ok,
            "total_checks": len(checks), "passed_checks": passed_checks,
            "failed_checks": len(checks) - passed_checks, "checks": checks,
            "provenance_status": provenance, "error": "",
        })
    count_pass = sum(r["passed"] for r in records)
    summary = {
        "status": "PASS" if count_pass == 4 else "FAIL",
        "scenarios": 4, "passed": count_pass, "failed": 4 - count_pass, "errors": 0,
        **{key: sum(r[key] for r in records)
           for key in ("total_checks", "passed_checks", "failed_checks")},
    }
    prefix = root / mode / f"genstress_composed_audit_all_{mode}"
    prefix.parent.mkdir(parents=True, exist_ok=True)
    csv_path = prefix.with_suffix(".csv")
    json_path = prefix.with_suffix(".json")
    fail_path = prefix.with_name(prefix.name + "_failures.csv")
    write_csv(csv_path, SUMMARY_FIELDS, records)
    write_csv(fail_path, FAILURE_FIELDS, failures)
    write_json(json_path, {
        "schema_version": "1.0", "mode": mode, "scope": "all",
        "require_provenance": mode == "strict", "summary": summary, "scenarios": records,
    })
    return csv_path, json_path, fail_path


def fixture_identities(label):
    """Return fixed fixture identities, not identities from actual test collection."""
    if label == "integrity":
        return (
            [(label, f"test_injected_fault_is_detected[{fid}]") for fid in FAULT_IDS]
            + [(label, f"test_fi01_clean_scenario_passes[{sid}]") for sid in sorted(LEGACY)]
            + [(label, "test_auditor_does_not_modify_artifacts")]
        )
    if label == "regression":
        targeted = [item for suite in TARGET_COUNTS for item in fixture_identities(suite)]
        return targeted + [
            (label, f"test_synthetic_{i}")
            for i in range(BASELINE_REGRESSION - len(targeted))
        ]
    return [(label, f"test_synthetic_{i}") for i in range(TARGET_COUNTS[label])]


def junit_report(path, label, identities=None):
    cases = fixture_identities(label) if identities is None else identities
    root = ET.Element("testsuites")
    suite = ET.SubElement(root, "testsuite", tests=str(len(cases)),
                          failures="0", errors="0", skipped="0")
    for classname, name in cases:
        ET.SubElement(suite, "testcase", classname=classname, name=name)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def git_result(stdout, returncode=0):
    return {"stdout": stdout, "returncode": returncode}


def criterion(report, code):
    matches = [entry for entry in report["criteria"] if entry["id"] == code]
    if len(matches) != 1:
        raise AssertionError(f"Expected one entry for {code}, found {len(matches)}")
    return matches[0]["passed"]


class TemporaryWorkspace(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="genstress-global-audit-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)


class TestBatchEvidence(TemporaryWorkspace):
    def test_valid_ordinary_reports(self):
        batch_reports(self.root, "ordinary")
        rows, failures = audit.verify_batch_reports(self.root, "ordinary", 0)
        self.assertEqual(len(rows), 4)
        self.assertEqual(sum(int(row["passed_checks"]) for row in rows), 365)
        self.assertEqual(failures, [])

    def test_valid_strict_reports(self):
        batch_reports(self.root, "strict")
        rows, failures = audit.verify_batch_reports(self.root, "strict", 1)
        self.assertEqual(sum(int(row["total_checks"]) for row in rows), 369)
        self.assertEqual(sum(int(row["passed_checks"]) for row in rows), 366)
        self.assertEqual({(row["scenario_id"], row["code"]) for row in failures},
                         {(sid, "I16.record") for sid in LEGACY})

    def test_inconsistent_json_summary(self):
        _, path, _ = batch_reports(self.root, "ordinary")
        data = json.loads(path.read_text(encoding="utf-8"))
        data["summary"]["total_checks"] = 366
        write_json(path, data)
        with self.assertRaises(ValueError):
            audit.verify_batch_reports(self.root, "ordinary", 0)

    def test_inconsistent_check_outcome(self):
        _, path, _ = batch_reports(self.root, "strict")
        data = json.loads(path.read_text(encoding="utf-8"))
        legacy = next(r for r in data["scenarios"] if r["scenario_id"] in LEGACY)
        legacy["checks"][-1]["passed"] = True
        write_json(path, data)
        with self.assertRaises(ValueError):
            audit.verify_batch_reports(self.root, "strict", 1)

    def test_csv_summary_disagrees_with_json(self):
        path, _, _ = batch_reports(self.root, "ordinary")
        csv_text = path.read_text(encoding="utf-8")
        self.assertIn("95,95", csv_text)
        path.write_text(csv_text.replace("95,95", "95,94"), encoding="utf-8")
        with self.assertRaises(ValueError):
            audit.verify_batch_reports(self.root, "ordinary", 0)

    def test_failure_csv_disagrees_with_json(self):
        _, _, path = batch_reports(self.root, "strict")
        path.write_text(path.read_text(encoding="utf-8").replace("I16.record", "I16.fake"),
                        encoding="utf-8")
        with self.assertRaises(ValueError):
            audit.verify_batch_reports(self.root, "strict", 1)

    def test_duplicate_json_key(self):
        path = self.root / "duplicate.json"
        path.write_text('{"passed":1,"passed":2}', encoding="utf-8")
        with self.assertRaises(ValueError):
            audit.read_json_strict(path)

    def test_nonfinite_json_constant(self):
        path = self.root / "nonfinite.json"
        path.write_text('{"passed":NaN}', encoding="utf-8")
        with self.assertRaises(ValueError):
            audit.read_json_strict(path)

    def test_missing_json_report(self):
        _, path, _ = batch_reports(self.root, "ordinary")
        path.unlink()
        with self.assertRaises(ValueError):
            audit.verify_batch_reports(self.root, "ordinary", 0)

    def test_wrong_strict_exit_code(self):
        batch_reports(self.root, "strict")
        with self.assertRaises(ValueError):
            audit.verify_batch_reports(self.root, "strict", 0)

    def test_duplicate_scenario_identity(self):
        _, path, _ = batch_reports(self.root, "ordinary")
        data = json.loads(path.read_text(encoding="utf-8"))
        data["scenarios"][1]["scenario_id"] = data["scenarios"][0]["scenario_id"]
        write_json(path, data)
        with self.assertRaises(ValueError):
            audit.verify_batch_reports(self.root, "ordinary", 0)

    def test_invalid_csv_header(self):
        path, _, _ = batch_reports(self.root, "ordinary")
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace("scenario_id", "scenario_ID", 1), encoding="utf-8")
        with self.assertRaises(ValueError):
            audit.verify_batch_reports(self.root, "ordinary", 0)


class TestJUnitEvidence(TemporaryWorkspace):
    def test_valid_junit(self):
        path = self.root / "integrity.xml"
        junit_report(path, "integrity")
        result = audit.parse_junit(path)
        self.assertEqual(result["total"], 27)
        self.assertEqual(result["passed"], 27)
        self.assertEqual(result["errors"], 0)

    def test_inconsistent_junit_counters(self):
        path = self.root / "integrity.xml"
        junit_report(path, "integrity")
        text = path.read_text(encoding="utf-8")
        path.write_text(text.replace('tests="27"', 'tests="26"'), encoding="utf-8")
        with self.assertRaises(ValueError):
            audit.parse_junit(path)

    def test_duplicate_junit_identities(self):
        path = self.root / "duplicate.xml"
        junit_report(path, "integrity", [("a", "test_x"), ("a", "test_x")])
        with self.assertRaises(ValueError):
            audit.parse_junit(path)

    def test_conflicting_junit_outcomes(self):
        path = self.root / "conflict.xml"
        path.write_text(
            '<testsuite tests="1" failures="1" errors="1" skipped="0">'
            '<testcase classname="a" name="x"><error/><failure/></testcase></testsuite>',
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            audit.parse_junit(path)

    def test_missing_junit_classname(self):
        path = self.root / "missing-class.xml"
        path.write_text(
            '<testsuite tests="1" failures="0" errors="0" skipped="0">'
            '<testcase name="test_x"/></testsuite>', encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            audit.parse_junit(path)

    def test_skipped_junit_is_not_passing(self):
        path = self.root / "skipped.xml"
        path.write_text(
            '<testsuite tests="1" failures="0" errors="0" skipped="1">'
            '<testcase classname="a" name="test_x"><skipped/></testcase></testsuite>',
            encoding="utf-8",
        )
        result = audit.parse_junit(path)
        result["returncode"] = 0
        self.assertEqual(result["skipped"], 1)
        self.assertFalse(audit.tests_passed(result))

    def test_invalid_junit_root(self):
        path = self.root / "invalid.xml"
        path.write_text("<not-junit/>", encoding="utf-8")
        with self.assertRaises(ValueError):
            audit.parse_junit(path)


class TestFaultAndHashEvidence(TemporaryWorkspace):
    def integrity_cases(self):
        return [{"classname": c, "name": n, "status": "PASS"}
                for c, n in fixture_identities("integrity")]

    def test_exact_fault_names(self):
        cases = self.integrity_cases()
        self.assertTrue(audit.evaluate_fault_tests(cases)["fault_gate"])
        cases[0]["name"] += "]"
        self.assertFalse(audit.evaluate_fault_tests(cases)["fault_gate"])

    def test_missing_fault_identity(self):
        cases = self.integrity_cases()[1:]
        self.assertFalse(audit.evaluate_fault_tests(cases)["fault_gate"])

    def test_missing_control_identity(self):
        cases = [case for case in self.integrity_cases()
                 if not case["name"].startswith("test_fi01_clean_scenario_passes[")]
        self.assertFalse(audit.evaluate_fault_tests(cases)["control_gate"])

    def test_modified_hash_is_rejected(self):
        hashes = {}
        for name in audit.REQUIRED_EVIDENCE:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("original evidence", encoding="utf-8")
            audit.capture_evidence(self.root, [name], hashes)
        self.assertEqual(audit.verify_evidence_hashes(self.root, hashes), hashes)
        (self.root / "ordinary/execution.log").write_text("changed evidence", encoding="utf-8")
        with self.assertRaises(ValueError):
            audit.verify_evidence_hashes(self.root, hashes)

    def test_exact_evidence_path_required(self):
        wrong_path = self.root / "wrong" / "regression.xml"
        wrong_path.parent.mkdir()
        wrong_path.write_text("wrong location", encoding="utf-8")
        with self.assertRaises(ValueError):
            audit.capture_evidence(self.root, ["pytest/regression.xml"], {})

    def test_empty_evidence_rejected(self):
        path = self.root / "pytest" / "regression.xml"
        path.parent.mkdir()
        path.touch()
        with self.assertRaises(ValueError):
            audit.capture_evidence(self.root, ["pytest/regression.xml"], {})

    def test_incomplete_capture_rejected(self):
        with self.assertRaises(ValueError):
            audit.verify_evidence_hashes(self.root, {})


class TestGitAndRecursion(TemporaryWorkspace):
    def test_development_and_certification_modes(self):
        head = git_result(HEAD)
        dirty = git_result(" M scripts/audit_genstress_phase7c4.py\n")
        clean = git_result("")
        self.assertEqual(audit.evaluate_git_identity(head, head, dirty, dirty), (True, False))
        self.assertEqual(audit.evaluate_git_identity(head, head, dirty, dirty, True), (False, False))
        self.assertEqual(audit.evaluate_git_identity(head, head, clean, clean, True), (True, True))
        self.assertEqual(audit.evaluate_git_identity(head, head, clean, dirty), (False, False))

    def test_changed_or_invalid_git_head(self):
        head = git_result(HEAD)
        clean = git_result("")
        self.assertEqual(audit.evaluate_git_identity(head, git_result("b" * 40), clean, clean),
                         (False, False))
        invalid = git_result("z" * 40)
        self.assertEqual(audit.evaluate_git_identity(invalid, invalid, clean, clean), (False, False))
        self.assertEqual(audit.evaluate_git_identity(head, head, git_result("", 1), clean),
                         (False, False))

    def test_nested_cli_rejected_without_subprocess(self):
        with patch.dict(audit.os.environ, {audit.RECURSION_GUARD: "1"}), \
                patch.object(audit, "execute") as execute, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(audit.main(), 1)
            execute.assert_not_called()

    def test_subprocess_receives_recursion_guard(self):
        synthetic = SimpleNamespace(stdout="out", stderr="err", returncode=0)
        with patch.object(audit, "PROJECT_ROOT", self.root), \
                patch.object(audit.subprocess, "run", return_value=synthetic) as run:
            report = audit.run_command(["synthetic-command"], self.root / "execution.log")
        self.assertEqual(report["returncode"], 0)
        self.assertEqual(run.call_args.kwargs["env"][audit.RECURSION_GUARD], "1")
        self.assertIn("out", (self.root / "execution.log").read_text(encoding="utf-8"))

    def test_cli_rejects_output_outside_results(self):
        with patch.dict(audit.os.environ, {audit.RECURSION_GUARD: "0"}), \
                patch.object(audit, "PROJECT_ROOT", self.root), \
                patch.object(sys, "argv", ["audit", "--report-dir", str(self.root / "outside")]), \
                patch.object(audit, "execute") as execute, contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                audit.main()
            self.assertEqual(raised.exception.code, 2)
            execute.assert_not_called()


class TestSyntheticGlobalAudit(TemporaryWorkspace):
    def run_synthetic(self, *, dirty=False, certification=False, mutate_evidence=False,
                      corrupt_report=False, change_artifact=False, changed_head=False,
                      missing_regression_identity=False, short_regression=False,
                      wrong_tag=False):
        scenario = self.root / "networks" / "N1_corridor6" / "genstress_v1" / "composed"
        scenario.mkdir(parents=True)
        artifact = scenario / "manifest.json"
        artifact.write_text("original", encoding="utf-8")

        def mocked_command(command, log_file):
            args = [str(value) for value in command]
            log = Path(log_file)
            log.parent.mkdir(parents=True, exist_ok=True)
            stdout, rc = "", 0

            if args[0] == "git":
                if args[1] == "rev-list":
                    stdout = ("c" * 40 if wrong_tag else REFERENCE_COMMIT) + "\n"
                elif args[1] == "rev-parse":
                    stdout = ("b" * 40 if changed_head and log.stem == "head_after" else HEAD) + "\n"
                elif args[1] == "status":
                    stdout = " M scripts/audit_genstress_phase7c4.py\n" if dirty else ""
                else:
                    raise AssertionError(f"Unexpected synthetic Git command: {args}")
            elif len(args) > 1 and Path(args[1]).name == "audit_genstress_composed.py":
                mode = "strict" if "--require-provenance" in args else "ordinary"
                _, json_path, _ = batch_reports(log.parent.parent, mode)
                if corrupt_report and mode == "ordinary":
                    artifact.write_text("corrupted", encoding="utf-8")
                    json_path.write_text("{}", encoding="utf-8")
                rc = 1 if mode == "strict" else 0
            elif args[1:3] == ["-m", "pytest"]:
                label = log.stem
                identities = fixture_identities(label)
                if label == "regression":
                    if missing_regression_identity:
                        identities = [("unrelated", "test_replacement")] + identities[1:]
                    if short_regression:
                        identities = identities[:-1]
                    if mutate_evidence:
                        (log.parent.parent / "ordinary" / "execution.log").write_text(
                            "rewritten", encoding="utf-8")
                    if change_artifact:
                        artifact.write_text("changed", encoding="utf-8")
                junit_report(log.with_suffix(".xml"), label, identities)
            else:
                raise AssertionError(f"Unexpected synthetic subprocess: {args}")

            log.write_text(stdout + "\n", encoding="utf-8")
            return {"stdout": stdout, "stderr": "", "returncode": rc}

        # Intercept all subprocesses. No real Git, SUMO, pytest or nested audit runs here.
        with patch.object(audit, "PROJECT_ROOT", self.root), \
                patch.object(audit, "run_command", side_effect=mocked_command), \
                contextlib.redirect_stdout(io.StringIO()):
            rc = audit.execute(self.root / "results", require_clean_git=certification)

        reports = list((self.root / "results").glob("*/global_audit.json"))
        self.assertEqual(len(reports), 1)
        report = json.loads(reports[0].read_text(encoding="utf-8"))
        self.assertEqual({r["id"] for r in report["criteria"]},
                         {f"G{i:02d}" for i in range(1, 16)})
        self.assertEqual(len(report["criteria"]), 15)
        return rc, report

    def test_development_pipeline_passes(self):
        rc, report = self.run_synthetic(dirty=True)
        self.assertEqual(rc, 0, report)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["criteria_passed"], 15)
        self.assertFalse(report["certification_eligible"])
        self.assertEqual(len(report["evidence_sha256"]), 21)
        self.assertEqual(report["evidence_sha256"], report["evidence_sha256_at_capture"])

    def test_clean_certification_pipeline_passes(self):
        rc, report = self.run_synthetic(certification=True)
        self.assertEqual(rc, 0, report)
        self.assertTrue(report["certification_eligible"])

    def test_dirty_certification_pipeline_fails(self):
        rc, report = self.run_synthetic(dirty=True, certification=True)
        self.assertEqual(rc, 1)
        self.assertFalse(report["certification_eligible"])
        self.assertFalse(criterion(report, "G02"))

    def test_changed_evidence_fails_global_gate(self):
        rc, report = self.run_synthetic(mutate_evidence=True)
        self.assertEqual(rc, 1)
        self.assertFalse(criterion(report, "G15"))

    def test_preservation_is_checked_even_after_exception(self):
        rc, report = self.run_synthetic(corrupt_report=True)
        self.assertEqual(rc, 1)
        self.assertEqual(report["metrics"]["artifact_preservation"]["changed_files"],
                         ["manifest.json"])
        self.assertFalse(criterion(report, "G11"))
        self.assertTrue(criterion(report, "G02"))

    def test_changed_artifact_fails_global_gate(self):
        rc, report = self.run_synthetic(change_artifact=True)
        self.assertEqual(rc, 1)
        self.assertFalse(criterion(report, "G11"))

    def test_changed_git_head_fails_global_gate(self):
        rc, report = self.run_synthetic(changed_head=True)
        self.assertEqual(rc, 1)
        self.assertFalse(criterion(report, "G02"))

    def test_regression_missing_target_identity_fails(self):
        rc, report = self.run_synthetic(missing_regression_identity=True)
        self.assertEqual(rc, 1)
        self.assertFalse(criterion(report, "G15"))

    def test_regression_below_baseline_fails(self):
        rc, report = self.run_synthetic(short_regression=True)
        self.assertEqual(rc, 1)
        self.assertFalse(criterion(report, "G14"))

    def test_wrong_reference_tag_fails_global_gate(self):
        rc, report = self.run_synthetic(wrong_tag=True)
        self.assertEqual(rc, 1)
        self.assertFalse(criterion(report, "G01"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
