
"""GenStress Phase 7C-4E global integrity validation gate (hardened, 1C.2)."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
from collections import Counter
import platform
import subprocess
import sys
import xml.etree.ElementTree as ET

from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

REFERENCE_TAG = "genstress-v1-phase7b"

REFERENCE_COMMIT = (
    "1f1736614c6fc8da0490188f8650906e3a0abed2"
)

LEGACY_SCENARIOS = {
    "D0_A0_T0_C0_P0",
    "D2_AE1_TR1_C2_P3",
    "D4_AE2_TR2_C4_P4",
}

VERIFIED_SCENARIO = "D3_AW1_TL1_C3_P2"

EXPECTED_SCENARIOS = LEGACY_SCENARIOS | {
    VERIFIED_SCENARIO
}

EXPECTED_CHECKS = {
    "D0_A0_T0_C0_P0": 95,
    "D2_AE1_TR1_C2_P3": 90,
    "D3_AW1_TL1_C3_P2": 90,
    "D4_AE2_TR2_C4_P4": 90,
}

EXPECTED_FAULTS = {
    f"FI-{i:02d}" for i in range(2, 25)
}

EXPECTED_TEST_COUNTS = {
    "integrity": 27,
    "provenance": 30,
    "audit_cli": 18,
}

TEST_FILES = {
    "integrity": "tests/test_genstress_integrity.py",
    "provenance": "tests/test_genstress_provenance.py",
    "audit_cli": "tests/test_genstress_audit_cli.py",
}

MINIMUM_REGRESSION_TESTS = 302
AUDITOR_VERSION = "7C-4E-1C.2"
RECURSION_GUARD = "GENSTRESS_GLOBAL_AUDIT_ACTIVE"

SUMMARY_FIELDS = (
    "scenario_id", "status", "total_checks", "passed_checks",
    "failed_checks", "provenance_status", "error",
)
FAILURE_FIELDS = ("scenario_id", "code", "message")
TEST_LABELS = (*TEST_FILES, "regression")


def batch_paths(mode):
    prefix = f"{mode}/genstress_composed_audit_all_{mode}"
    return (f"{prefix}.csv", f"{prefix}.json", f"{prefix}_failures.csv")


REQUIRED_EVIDENCE = frozenset(
    (*batch_paths("ordinary"), *batch_paths("strict"),
     "ordinary/execution.log", "strict/execution.log",
     *(f"pytest/{label}.{ext}" for label in TEST_LABELS for ext in ("xml", "log")),
     "git/reference_tag.log", "git/head.log", "git/status_before.log",
     "git/head_after.log", "git/status_after.log")
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular_file(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink()
            and not getattr(path, "is_junction", lambda: False)(),
            f"Missing or non-regular file: {path}")
    return path


def read_evidence_file(root, name):
    root = Path(root).resolve()
    path = root / name
    require(path.resolve().is_relative_to(root),
            f"Evidence escapes run directory: {name}")
    for item in (path, *path.parents):
        if item == root:
            break
        require(not item.is_symlink()
                and not getattr(item, "is_junction", lambda: False)(),
                f"Evidence link is not allowed: {name}")
    regular_file(path)
    require(path.stat().st_size > 0, f"Empty evidence file: {name}")
    return path


def capture_evidence(root, names, expected):
    """Record digests immediately after producing each artifact; never overwrite."""
    for name in names:
        require(name in REQUIRED_EVIDENCE, f"Unrecognized evidence: {name}")
        require(name not in expected, f"Evidence already captured: {name}")
        expected[name] = sha256_file(read_evidence_file(root, name))


def verify_evidence_hashes(root, expected):
    require(set(expected) == REQUIRED_EVIDENCE,
            f"Incomplete evidence capture: {sorted(REQUIRED_EVIDENCE - set(expected))}")
    observed = {
        name: sha256_file(read_evidence_file(root, name))
        for name in sorted(REQUIRED_EVIDENCE)
    }
    bad = [name for name in observed if observed[name] != expected[name]]
    require(not bad, f"Evidence changed after capture: {bad}")
    return observed


def read_json_strict(path):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    def invalid_constant(value):
        raise ValueError(f"Invalid JSON constant: {value}")

    return json.loads(Path(path).read_text(encoding="utf-8-sig"),
                      object_pairs_hook=unique_pairs, parse_constant=invalid_constant)


def read_csv_exact(path, fields):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        require(tuple(reader.fieldnames or ()) == tuple(fields),
                f"Unexpected CSV header: {path}")
        rows = list(reader)
    require(all(set(row) == set(fields) and all(v is not None for v in row.values())
                for row in rows), f"Malformed CSV row: {path}")
    return rows


def verify_batch_reports(root, mode, returncode):
    """Reconcile exact report paths, schemas, counts and individual check results."""
    csv_name, json_name, failures_name = batch_paths(mode)
    rows = read_csv_exact(read_evidence_file(root, csv_name), SUMMARY_FIELDS)
    failures = read_csv_exact(read_evidence_file(root, failures_name), FAILURE_FIELDS)
    doc = read_json_strict(read_evidence_file(root, json_name))
    strict = mode == "strict"
    require(isinstance(doc, dict) and doc.get("schema_version") == "1.0"
            and doc.get("scope") == "all" and doc.get("mode") == mode
            and doc.get("require_provenance") is strict,
            f"Invalid {mode} report metadata")
    records = doc.get("scenarios")
    require(isinstance(records, list) and len(records) == len(EXPECTED_SCENARIOS)
            and all(isinstance(r, dict) for r in records),
            f"Invalid {mode} scenario list")
    ids = [r.get("scenario_id") for r in records]
    require(all(isinstance(v, str) for v in ids) and set(ids) == EXPECTED_SCENARIOS
            and len(set(ids)) == len(ids),
            f"Invalid {mode} scenario identities")
    require(len(rows) == len(records) and {r["scenario_id"] for r in rows} == EXPECTED_SCENARIOS,
            f"Invalid {mode} CSV scenario identities")
    by_id = {r["scenario_id"]: r for r in rows}
    expected_failures = []
    for record in records:
        sid = record["scenario_id"]
        checks = record.get("checks")
        require(isinstance(checks, list) and bool(checks),
                f"{mode}/{sid}: missing checks")
        for item in checks:
            require(isinstance(item, dict)
                    and isinstance(item.get("code"), str) and bool(item["code"].strip())
                    and type(item.get("passed")) is bool
                    and isinstance(item.get("message"), str),
                    f"{mode}/{sid}: malformed check")
            if not item["passed"]:
                expected_failures.append((sid, item["code"], item["message"]))
        passed = sum(item["passed"] for item in checks)
        counts = {"total_checks": len(checks), "passed_checks": passed,
                  "failed_checks": len(checks) - passed}
        require(all(type(record.get(k)) is int and record[k] == v for k, v in counts.items()),
                f"{mode}/{sid}: inconsistent JSON check counts")
        ok = passed == len(checks)
        require(record.get("passed") is ok and record.get("status") == ("PASS" if ok else "FAIL")
                and record.get("error") == "", f"{mode}/{sid}: inconsistent status")
        i16 = [(item["code"], item["passed"]) for item in checks if item["code"].startswith("I16.")]
        expected_i16 = [] if not strict else (
            [("I16.provenance", True)] if sid == VERIFIED_SCENARIO else [("I16.record", False)])
        expected_provenance = ("NOT_REQUESTED" if not strict else
                               "VERIFIED" if sid == VERIFIED_SCENARIO else "FAILED")
        require(i16 == expected_i16 and record.get("provenance_status") == expected_provenance,
                f"{mode}/{sid}: unexpected provenance evidence")
        require(all(by_id[sid][k] == str(record[k]) for k in SUMMARY_FIELDS),
                f"{mode}/{sid}: CSV and JSON disagree")
    require(Counter(expected_failures) == Counter(
        (row["scenario_id"], row["code"], row["message"]) for row in failures),
        f"{mode}: failures CSV and JSON disagree")
    n_pass = sum(r["passed"] for r in records)
    summary = dict(status="PASS" if n_pass == len(records) else "FAIL",
                   scenarios=len(records), passed=n_pass, failed=len(records)-n_pass, errors=0,
                   **{k: sum(r[k] for r in records)
                      for k in ("total_checks", "passed_checks", "failed_checks")})
    actual_summary = doc.get("summary")
    require(isinstance(actual_summary, dict) and all(
        type(actual_summary.get(k)) is type(v) and actual_summary[k] == v for k, v in summary.items()),
        f"{mode}: invalid JSON summary")
    if strict:
        result = evaluate_strict(rows, failures)
        require(returncode == 1 and result["valid_scenario_set"]
                and result["failure_set_valid"] and result["correctly_classified"] == 4,
                "Strict reports do not match frozen expectations")
    else:
        result = evaluate_ordinary(rows)
        require(returncode == 0 and result["all_pass"] and result["exact_checks"]
                and not failures, "Ordinary reports do not match frozen expectations")
    return rows, failures


def evaluate_git_identity(head, head_after, status_before, status_after, require_clean_git=False):
    commit = head["stdout"].strip()
    valid = (
        all(item["returncode"] == 0 for item in (head, head_after, status_before, status_after))
        and re.fullmatch(r"[0-9a-f]{40}", commit) is not None
        and head_after["stdout"].strip() == commit
        and status_before["stdout"] == status_after["stdout"]
    )
    clean = not status_before["stdout"].strip() and not status_after["stdout"].strip()
    return valid and (clean or not require_clean_git), valid and clean



def utc_now():
    return datetime.now(timezone.utc).isoformat()


def ratio(numerator, denominator):
    if denominator == 0:
        return None

    return numerator / denominator


def sha256_file(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def run_command(command, log_file):
    log_file = Path(log_file)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    started = utc_now()

    result = subprocess.run(
        [str(item) for item in command],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        env={**os.environ, RECURSION_GUARD: "1"},
    )

    log_file.write_text(
        result.stdout + "\n" + result.stderr,
        encoding="utf-8",
    )

    return {
        "command": [str(item) for item in command],
        "returncode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "started_at": started,
        "finished_at": utc_now(),
        "log_file": str(log_file),
    }


def read_csv(path):
    with Path(path).open(
        encoding="utf-8-sig",
        newline="",
    ) as handle:
        return list(csv.DictReader(handle))


def write_json(path, data):
    Path(path).write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
            allow_nan=False,
        ) + "\n",
        encoding="utf-8",
    )


def write_csv(path, rows, fieldnames):
    with Path(path).open(
        "w",
        encoding="utf-8",
        newline="",
    ) as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=fieldnames,
        )

        writer.writeheader()
        writer.writerows(rows)


def parse_junit(path):
    """Fail closed on malformed or internally inconsistent pytest JUnit XML."""
    root = ET.parse(regular_file(path)).getroot()
    require(root.tag in {"testsuites", "testsuite"}, "Invalid JUnit root")
    suites = [root] if root.tag == "testsuite" else list(root)
    require(bool(suites) and all(suite.tag == "testsuite" for suite in suites),
            "Missing or invalid JUnit suites")
    cases, identities = [], set()
    for suite in suites:
        suite_cases = []
        for case in suite.findall("testcase"):
            name, classname = case.get("name"), case.get("classname")
            require(bool(name and name.strip() and classname and classname.strip()),
                    "Empty JUnit testcase identity")
            identity = (classname, name)
            require(identity not in identities, f"Duplicate JUnit testcase: {identity}")
            identities.add(identity)
            outcomes = [child.tag for child in case if child.tag in {"error", "failure", "skipped"}]
            require(len(outcomes) <= 1, f"Conflicting JUnit outcomes: {identity}")
            status = {"error": "ERROR", "failure": "FAIL", "skipped": "SKIP"}.get(
                outcomes[0] if outcomes else None, "PASS")
            suite_cases.append({"name": name, "classname": classname, "status": status})
        require(len(list(suite.iter("testcase"))) == len(suite_cases),
                "Nested JUnit testcase is not allowed")
        counts = {"tests": len(suite_cases),
                  "failures": sum(c["status"] == "FAIL" for c in suite_cases),
                  "errors": sum(c["status"] == "ERROR" for c in suite_cases),
                  "skipped": sum(c["status"] == "SKIP" for c in suite_cases)}
        for key, expected in counts.items():
            value = suite.get(key)
            require(value is not None and re.fullmatch(r"[0-9]+", value)
                    and int(value) == expected, f"Inconsistent JUnit suite count: {key}")
        cases.extend(suite_cases)
    result = {"total": len(cases), "passed": sum(c["status"] == "PASS" for c in cases),
              "failed": sum(c["status"] == "FAIL" for c in cases),
              "errors": sum(c["status"] == "ERROR" for c in cases),
              "skipped": sum(c["status"] == "SKIP" for c in cases), "cases": cases}
    if root.tag == "testsuites":
        for attr, key in (("tests", "total"), ("failures", "failed"),
                          ("errors", "errors"), ("skipped", "skipped")):
            value = root.get(attr)
            if value is not None:
                require(re.fullmatch(r"[0-9]+", value) and int(value) == result[key],
                        f"Inconsistent JUnit root count: {attr}")
    return result


def tests_passed(result, expected_count=None):
    if result["returncode"] != 0:
        return False

    if result["total"] == 0:
        return False

    if result["passed"] != result["total"]:
        return False

    if expected_count is not None:
        return result["total"] == expected_count

    return True


def run_pytest(label, output_dir, test_file=None):
    xml_file = output_dir / f"{label}.xml"

    command = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
    ]

    if test_file is not None:
        command.append(test_file)

    command.append(f"--junitxml={xml_file}")

    execution = run_command(
        command,
        output_dir / f"{label}.log",
    )

    report = parse_junit(xml_file)

    report["returncode"] = execution["returncode"]
    report["xml_file"] = str(xml_file)
    report["xml_sha256"] = sha256_file(xml_file)

    return report


def evaluate_ordinary(rows):
    ids = [row["scenario_id"] for row in rows]

    total_checks = sum(
        int(row["total_checks"]) for row in rows
    )

    passed_checks = sum(
        int(row["passed_checks"]) for row in rows
    )

    valid_set = (
        len(ids) == len(EXPECTED_SCENARIOS)
        and set(ids) == EXPECTED_SCENARIOS
    )

    all_pass = valid_set and all(
        row["status"] == "PASS"
        and row["provenance_status"] == "NOT_REQUESTED"
        and int(row["failed_checks"]) == 0
        and not row.get("error", "").strip()
        for row in rows
    )

    exact_checks = valid_set and all(
        int(row["total_checks"])
        == EXPECTED_CHECKS[row["scenario_id"]]
        and int(row["passed_checks"])
        == EXPECTED_CHECKS[row["scenario_id"]]
        for row in rows
    )

    return {
        "scenario_count": len(rows),
        "valid_scenario_set": valid_set,
        "all_pass": all_pass,
        "exact_checks": exact_checks,
        "total_checks": total_checks,
        "passed_checks": passed_checks,
        "ivr": ratio(passed_checks, total_checks),
    }


def evaluate_strict(rows, failures):
    ids = [row["scenario_id"] for row in rows]

    valid_set = (
        len(ids) == len(EXPECTED_SCENARIOS)
        and set(ids) == EXPECTED_SCENARIOS
    )

    expected_rejections = 0
    verified = 0

    for row in rows:
        scenario = row["scenario_id"]

        scenario_failures = [
            failure
            for failure in failures
            if failure["scenario_id"] == scenario
        ]

        codes = [
            failure["code"]
            for failure in scenario_failures
        ]

        if scenario in LEGACY_SCENARIOS:
            if (
                row["status"] == "FAIL"
                and row["provenance_status"] == "FAILED"
                and int(row["failed_checks"]) == 1
                and int(row["total_checks"])
                == EXPECTED_CHECKS[scenario] + 1
                and int(row["passed_checks"])
                == EXPECTED_CHECKS[scenario]
                and codes == ["I16.record"]
                and not row.get("error", "").strip()
            ):
                expected_rejections += 1

        elif scenario == VERIFIED_SCENARIO:
            if (
                row["status"] == "PASS"
                and row["provenance_status"] == "VERIFIED"
                and int(row["failed_checks"]) == 0
                and int(row["total_checks"]) == 91
                and int(row["passed_checks"]) == 91
                and not codes
                and not row.get("error", "").strip()
            ):
                verified += 1

    correct = expected_rejections + verified

    failure_set_valid = (
        len(failures) == 3
        and {
            (row["scenario_id"], row["code"])
            for row in failures
        }
        == {
            (scenario, "I16.record")
            for scenario in LEGACY_SCENARIOS
        }
    )

    return {
        "valid_scenario_set": valid_set,
        "failure_set_valid": failure_set_valid,
        "expected_rejections": expected_rejections,
        "verified": verified,
        "correctly_classified": correct,
        "unexpected_results": len(rows) - correct,
        "pvr": ratio(verified, len(rows)),
        "pca": ratio(correct, len(rows)),
    }


def evaluate_fault_tests(cases):
    fault_pattern = re.compile(r"test_injected_fault_is_detected\[(FI-[0-9]{2})\]")
    control_pattern = re.compile(r"test_fi01_clean_scenario_passes\[([A-Z0-9_]+)\]")
    fault_cases = [case for case in cases if fault_pattern.fullmatch(case["name"])]
    fault_ids = [fault_pattern.fullmatch(case["name"]).group(1) for case in fault_cases]
    passed_faults = sum(case["status"] == "PASS" for case in fault_cases)
    controls = [case for case in cases if control_pattern.fullmatch(case["name"])]
    control_ids = [control_pattern.fullmatch(case["name"]).group(1) for case in controls]
    passed_controls = sum(case["status"] == "PASS" for case in controls)

    preservation = [
        case for case in cases
        if case["name"]
        == "test_auditor_does_not_modify_artifacts"
    ]

    valid_fault_set = (
        len(fault_ids) == 23
        and set(fault_ids) == EXPECTED_FAULTS
    )

    valid_control_set = (
        len(control_ids) == 3
        and set(control_ids) == LEGACY_SCENARIOS
    )

    fault_gate = (
        valid_fault_set and passed_faults == 23
    )

    control_gate = (
        valid_control_set and passed_controls == 3
    )

    return {
        "fault_cases": len(fault_cases),
        "passed_fault_cases": passed_faults,
        "valid_fault_set": valid_fault_set,
        "fault_gate": fault_gate,
        "control_cases": len(controls),
        "passed_controls": passed_controls,
        "control_gate": control_gate,
        "preservation_passed": (
            len(preservation) == 1
            and preservation[0]["status"] == "PASS"
        ),
        # These metrics are jointly certified by
        # the existing detection/localization tests.
        # A failed test requires separate diagnosis.
        "fdr": 1.0 if fault_gate else None,
        "flr": 1.0 if fault_gate else None,
        "fpr": 0.0 if control_gate else None,
    }


def tree_hashes(root):
    root = Path(root)
    require(root.is_dir() and not root.is_symlink()
            and not getattr(root, "is_junction", lambda: False)(),
            f"Missing or linked artifact directory: {root}")
    hashes = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink() and not getattr(path, "is_junction", lambda: False)(),
                f"Linked artifact is not allowed: {path}")
        if path.is_dir():
            continue
        regular_file(path)
        hashes[path.relative_to(root).as_posix()] = sha256_file(path)
    return hashes


def global_status(criteria):
    expected = {
        f"G{i:02d}" for i in range(1, 16)
    }

    actual = [item["id"] for item in criteria]

    return (
        len(actual) == 15
        and set(actual) == expected
        and all(
            item["passed"] is True
            for item in criteria
        )
    )


def execute(output_root, require_clean_git=False):
    started = utc_now()

    run_id = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    run_dir = output_root / run_id
    run_dir.mkdir(parents=True, exist_ok=False)

    evidence = run_dir / "evidence"

    ordinary_dir = evidence / "ordinary"
    strict_dir = evidence / "strict"
    pytest_dir = evidence / "pytest"
    git_dir = evidence / "git"

    for directory in (
        ordinary_dir,
        strict_dir,
        pytest_dir,
        git_dir,
    ):
        directory.mkdir(parents=True)

    criteria = []
    metrics = {}
    errors = []
    captured = {}
    head = status_before = None
    before_hashes = None
    fault = {}
    test_results = {}
    ordinary_run = strict_run = None
    scenario_root = (
        PROJECT_ROOT / "networks" / "N1_corridor6" / "genstress_v1" / "composed"
    )

    def capture(*names):
        capture_evidence(evidence, names, captured)

    def check(code, description, passed, detail):
        criteria.append({
            "id": code,
            "description": description,
            "passed": bool(passed),
            "detail": str(detail),
        })

    try:
        tag = run_command(
            [
                "git",
                "rev-list",
                "-n",
                "1",
                REFERENCE_TAG,
            ],
            git_dir / "reference_tag.log",
        )

        head = run_command(
            ["git", "rev-parse", "HEAD"],
            git_dir / "head.log",
        )

        status_before = run_command(
            ["git", "status", "--porcelain", "--untracked-files=all"],
            git_dir / "status_before.log",
        )

        capture("git/reference_tag.log", "git/head.log", "git/status_before.log")
        tag_commit = tag["stdout"].strip()
        head_commit = head["stdout"].strip()

        check(
            "G01",
            "Reference tag identity",
            tag["returncode"] == 0
            and tag_commit == REFERENCE_COMMIT,
            tag_commit,
        )

        metrics["git_commit"] = head_commit
        metrics["reference_tag"] = REFERENCE_TAG
        metrics["reference_commit"] = tag_commit
        metrics["git_dirty_before"] = bool(
            status_before["stdout"].strip()
        )

        before_hashes = tree_hashes(scenario_root)
        require(bool(before_hashes), "Composed artifact directory is empty")
        if require_clean_git:
            require(status_before["returncode"] == 0 and not status_before["stdout"].strip(),
                    "Certification requires a clean Git worktree at entry")

        audit_script = (
            PROJECT_ROOT
            / "scripts"
            / "audit_genstress_composed.py"
        )

        ordinary_run = run_command(
            [
                sys.executable,
                audit_script,
                "--all",
                "--report-dir",
                ordinary_dir,
            ],
            ordinary_dir / "execution.log",
        )

        capture("ordinary/execution.log", *batch_paths("ordinary"))
        ordinary_rows, ordinary_failures = verify_batch_reports(
            evidence, "ordinary", ordinary_run["returncode"])

        ordinary = evaluate_ordinary(ordinary_rows)

        metrics["ordinary"] = ordinary

        check(
            "G03",
            "Ordinary scenario audit",
            ordinary_run["returncode"] == 0
            and ordinary["all_pass"]
            and not ordinary_failures,
            ordinary,
        )

        check(
            "G04",
            "Ordinary integrity checks",
            ordinary["exact_checks"]
            and ordinary["total_checks"] == 365
            and ordinary["passed_checks"] == 365,
            "Expected 365/365 checks",
        )

        strict_run = run_command(
            [
                sys.executable,
                audit_script,
                "--all",
                "--require-provenance",
                "--report-dir",
                strict_dir,
            ],
            strict_dir / "execution.log",
        )

        capture("strict/execution.log", *batch_paths("strict"))
        strict_rows, strict_failures = verify_batch_reports(
            evidence, "strict", strict_run["returncode"])

        strict = evaluate_strict(
            strict_rows,
            strict_failures,
        )

        metrics["strict"] = strict

        check(
            "G05",
            "Strict batch audit classification",
            strict_run["returncode"] == 1
            and strict["valid_scenario_set"]
            and strict["failure_set_valid"]
            and strict["correctly_classified"] == 4,
            strict,
        )

        check(
            "G06",
            "Expected legacy rejection",
            strict["expected_rejections"] == 3,
            "Expected 3 legacy rejections",
        )

        check(
            "G07",
            "Verified provenance scenario",
            strict["verified"] == 1,
            VERIFIED_SCENARIO,
        )

        for label, test_file in TEST_FILES.items():
            print(f"Running {label} tests...")

            test_results[label] = run_pytest(
                label,
                pytest_dir,
                test_file,
            )
            capture(f"pytest/{label}.xml", f"pytest/{label}.log")

        integrity = test_results["integrity"]

        fault = evaluate_fault_tests(
            integrity["cases"]
        )

        metrics["fault_injection"] = fault

        integrity_ok = tests_passed(
            integrity,
            EXPECTED_TEST_COUNTS["integrity"],
        )

        check(
            "G08",
            "Injected fault detection",
            integrity_ok and fault["fault_gate"],
            "Expected 23/23 fault tests",
        )

        check(
            "G09",
            "Valid scenario controls",
            integrity_ok and fault["control_gate"],
            "Expected 3/3 clean controls",
        )

        check(
            "G10",
            "Fault localization",
            integrity_ok and fault["fault_gate"],
            "Expected-code assertions in FI-02 to FI-24",
        )

        check(
            "G12",
            "Provenance test suite",
            tests_passed(
                test_results["provenance"],
                EXPECTED_TEST_COUNTS["provenance"],
            ),
            "Expected 30/30 tests",
        )

        check(
            "G13",
            "Audit CLI test suite",
            tests_passed(
                test_results["audit_cli"],
                EXPECTED_TEST_COUNTS["audit_cli"],
            ),
            "Expected 18/18 tests",
        )

        print("Running full regression suite...")

        regression = run_pytest(
            "regression",
            pytest_dir,
        )

        test_results["regression"] = regression
        capture("pytest/regression.xml", "pytest/regression.log")

        metrics["tests"] = {
            label: {
                key: value
                for key, value in result.items()
                if key != "cases"
            }
            for label, result in test_results.items()
        }

        check(
            "G14",
            "Full regression suite",
            tests_passed(regression)
            and regression["total"]
            >= MINIMUM_REGRESSION_TESTS,
            f'{regression["passed"]}/{regression["total"]}',
        )

    except Exception as exc:
        errors.append(f"{type(exc).__name__}: {exc}")

    finally:
        # Always try both preservation checks, even after a failed subprocess or report.
        try:
            after_hashes = tree_hashes(scenario_root)
            changed = sorted(name for name in set(before_hashes or {}) | set(after_hashes)
                             if (before_hashes or {}).get(name) != after_hashes.get(name))
            metrics["artifact_preservation"] = {
                "baseline_available": bool(before_hashes),
                "before_file_count": len(before_hashes or {}),
                "after_file_count": len(after_hashes),
                "changed_files": changed,
                "before_sha256": before_hashes,
                "after_sha256": after_hashes,
            }
            check("G11", "Artifact preservation",
                  bool(before_hashes) and before_hashes == after_hashes
                  and fault.get("preservation_passed") is True,
                  f"{len(before_hashes or {})} files compared; changed={len(changed)}")
        except Exception as exc:
            errors.append(f"G11 {type(exc).__name__}: {exc}")
            check("G11", "Artifact preservation", False, str(exc))

        try:
            head_after = run_command(["git", "rev-parse", "HEAD"], git_dir / "head_after.log")
            status_after = run_command(["git", "status", "--porcelain", "--untracked-files=all"],
                                       git_dir / "status_after.log")
            capture("git/head_after.log", "git/status_after.log")
            metrics["git_dirty_after"] = bool(status_after["stdout"].strip())
            require(head is not None and status_before is not None, "Missing initial Git snapshot")
            git_ok, stable_clean = evaluate_git_identity(
                head, head_after, status_before, status_after, require_clean_git)
            metrics["git_stable_clean"] = stable_clean
            check("G02", "Execution commit identity", git_ok,
                  f'{head["stdout"].strip()}; stable_clean={stable_clean}')
        except Exception as exc:
            errors.append(f"G02 {type(exc).__name__}: {exc}")
            check("G02", "Execution commit identity", False, str(exc))

    # Missing mandatory evidence must never
    # produce a successful global validation.
    existing = {
        item["id"] for item in criteria
    }

    for i in range(1, 15):
        code = f"G{i:02d}"

        if code not in existing:
            check(
                code,
                "Mandatory criterion",
                False,
                "Not evaluated",
            )

    evidence_hashes = {}
    try:
        evidence_hashes = verify_evidence_hashes(evidence, captured)
        require(ordinary_run is not None and strict_run is not None,
                "Missing audit executions")
        verify_batch_reports(evidence, "ordinary", ordinary_run["returncode"])
        verify_batch_reports(evidence, "strict", strict_run["returncode"])
        for label in TEST_LABELS:
            require(label in test_results, f"Missing pytest execution: {label}")
            fresh = parse_junit(read_evidence_file(evidence, f"pytest/{label}.xml"))
            original = test_results[label]
            require(all(original.get(k) == v for k, v in fresh.items()),
                    f"JUnit changed after initial parsing: {label}")
            require(original["xml_sha256"] == evidence_hashes[f"pytest/{label}.xml"],
                    f"JUnit hash changed after initial parsing: {label}")
            fresh["returncode"] = original["returncode"]
            require(tests_passed(fresh, EXPECTED_TEST_COUNTS.get(label)),
                    f"JUnit is not a passing test suite: {label}")
            if label == "regression":
                require(fresh["total"] >= MINIMUM_REGRESSION_TESTS,
                        "Regression test count below frozen minimum")
        regression_ids = {(case["classname"], case["name"])
                          for case in test_results["regression"]["cases"]}
        for label in TEST_FILES:
            suite_ids = {(case["classname"], case["name"])
                         for case in test_results[label]["cases"]}
            require(suite_ids <= regression_ids,
                    f"Regression is missing targeted test identities: {label}")
        # Re-read after semantic validation to detect persistent changes during that validation.
        evidence_hashes = verify_evidence_hashes(evidence, captured)
        check("G15", "Machine-readable evidence", not errors,
              f"{len(evidence_hashes)} exact files; hashes and schemas verified")
    except Exception as exc:
        errors.append(f"G15 {type(exc).__name__}: {exc}")
        check("G15", "Machine-readable evidence", False, str(exc))

    criteria.sort(key=lambda item: item["id"])

    passed = global_status(criteria) and not errors

    summary = {
        "phase": "7C-4E",
        "auditor_version": AUDITOR_VERSION,
        "execution_mode": "certification" if require_clean_git else "development",
        "certification_eligible": bool(passed and require_clean_git
                                       and metrics.get("git_stable_clean")),
        "run_id": run_id,
        "started_at": started,
        "finished_at": utc_now(),
        "status": "PASS" if passed else "FAIL",
        "criteria_total": len(criteria),
        "criteria_passed": sum(
            item["passed"] for item in criteria
        ),
        "criteria_failed": sum(
            not item["passed"] for item in criteria
        ),
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
        },
        "metrics": metrics,
        "errors": errors,
    }

    write_csv(
        run_dir / "global_audit.csv",
        criteria,
        ["id", "description", "passed", "detail"],
    )

    write_json(
        run_dir / "global_audit.json",
        {
            **summary,
            "criteria": criteria,
            "evidence_sha256": evidence_hashes,
            "evidence_sha256_at_capture": captured,
        },
    )

    write_json(
        run_dir / "validation_summary.json",
        summary,
    )

    print("\n" + "=" * 72)
    print("GENSTRESS PHASE 7C-4 GLOBAL INTEGRITY AUDIT")
    print("=" * 72)

    for item in criteria:
        label = "PASS" if item["passed"] else "FAIL"

        print(
            f'[{label}] {item["id"]} '
            f'{item["description"]}'
        )

    print("-" * 72)

    print(
        f'Criteria passed : '
        f'{summary["criteria_passed"]}/15'
    )

    print(
        f'Criteria failed : '
        f'{summary["criteria_failed"]}'
    )

    for error in errors:
        print(f"ERROR: {error}")

    print(f'Execution mode  : {summary["execution_mode"]}')
    print(f'Certification eligible: {summary["certification_eligible"]}')
    print(f'FINAL STATUS    : {summary["status"]}')
    print(f"Results         : {run_dir}")
    print("=" * 72)

    return 0 if passed else 1


def main():
    if os.environ.get(RECURSION_GUARD) == "1":
        print("GLOBAL AUDIT ERROR: nested global audit is not allowed", file=sys.stderr)
        return 1
    parser = argparse.ArgumentParser(
        description=(
            "GenStress Phase 7C-4 global integrity audit"
        )
    )

    parser.add_argument(
        "--report-dir",
        type=Path,
        default=(
            PROJECT_ROOT
            / "results"
            / "genstress_phase7c4"
        ),
    )

    parser.add_argument(
        "--require-clean-git", action="store_true",
        help="Certification mode: require a clean, unchanged Git worktree at entry and exit",
    )
    args = parser.parse_args()

    try:
        output_root = args.report_dir.resolve()

        allowed_root = (
            PROJECT_ROOT
            / "results"
        ).resolve()

        if not output_root.is_relative_to(allowed_root):
            parser.error(
                "Report directory must be inside results/"
            )

        return execute(output_root, require_clean_git=args.require_clean_git)

    except Exception as exc:
        print(
            f"GLOBAL AUDIT ERROR: {exc}",
            file=sys.stderr,
        )

        return 1


if __name__ == "__main__":
    raise SystemExit(main())
