from dataclasses import dataclass
from pathlib import Path

import hashlib
import json
import math

from genstress.composition.contract import (
    CompositionContractError,
    DEMAND_OPERATOR_ORDER,
    INFRASTRUCTURE_OPERATORS,
    STRESS_VECTOR_ORDER,
    parse_scenario_id,
)

from genstress.composition.provenance import (
    verify_provenance,
)

# =========================================================
# CONSTANTS
# =========================================================

REFERENCE_TAG = "genstress-v1-phase7b"

GENERATOR_NAME = "GenStressComposer"

GENERATOR_VERSION = "1.0-development"

EXPECTED_STAGES = (
    ("D", "stages/01_D/demand.rou.xml"),
    ("A", "stages/02_A/demand.rou.xml"),
    ("T", "stages/03_T/demand.rou.xml"),
    ("P", "stages/04_P/demand.rou.xml"),
)


# =========================================================
# INDEPENDENT SHA256
# =========================================================

def calculate_sha256(file):

    digest = hashlib.sha256()

    with Path(file).open("rb") as stream:

        for block in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):

            digest.update(block)

    return digest.hexdigest()


# =========================================================
# STRICT JSON PARSING
# =========================================================

def reject_duplicate_keys(pairs):

    result = {}

    for key, value in pairs:

        if key in result:

            raise ValueError(
                f"Duplicate JSON key: {key!r}"
            )

        result[key] = value

    return result


def reject_nonfinite_constant(value):

    raise ValueError(
        f"Invalid JSON constant: {value!r}"
    )


# =========================================================
# STRICT VALUE COMPARISON
# =========================================================

def same_value(actual, expected):

    if isinstance(expected, bool):

        return actual is expected

    if isinstance(expected, float):

        return (
            type(actual) in (int, float)
            and actual == expected
        )

    if type(actual) is not type(expected):

        return False

    if isinstance(expected, dict):

        return (
            actual.keys() == expected.keys()
            and all(
                same_value(actual[key], value)
                for key, value in expected.items()
            )
        )

    if isinstance(expected, list):

        return (
            len(actual) == len(expected)
            and all(
                same_value(a, b)
                for a, b in zip(actual, expected)
            )
        )

    return actual == expected


# =========================================================
# AUDIT CHECK
# =========================================================

@dataclass(frozen=True)
class IntegrityCheck:

    code: str

    passed: bool

    message: str


# =========================================================
# AUDIT RESULT
# =========================================================

@dataclass(frozen=True)
class IntegrityAuditResult:

    scenario_id: str

    scenario_dir: str

    checks: tuple

    @property
    def passed(self):

        return bool(self.checks) and all(
            check.passed
            for check in self.checks
        )

    @property
    def status(self):

        return "PASS" if self.passed else "FAIL"

    @property
    def total_checks(self):

        return len(self.checks)

    @property
    def passed_checks(self):

        return sum(
            check.passed
            for check in self.checks
        )

    @property
    def failed_checks(self):

        return sum(
            not check.passed
            for check in self.checks
        )

    @property
    def failures(self):

        return tuple(
            check
            for check in self.checks
            if not check.passed
        )

    def as_dict(self):

        return {
            "scenario_id": self.scenario_id,
            "scenario_dir": self.scenario_dir,
            "status": self.status,
            "passed": self.passed,
            "total_checks": self.total_checks,
            "passed_checks": self.passed_checks,
            "failed_checks": self.failed_checks,
            "checks": [
                {
                    "code": check.code,
                    "passed": check.passed,
                    "message": check.message,
                }
                for check in self.checks
            ],
        }

    def format_report(self):

        lines = [
            "=" * 80,
            "GENSTRESS INDEPENDENT INTEGRITY AUDIT",
            "=" * 80,
            f"Scenario: {self.scenario_id}",
            "",
        ]

        for check in self.checks:

            status = (
                "PASS"
                if check.passed
                else "FAIL"
            )

            lines.append(
                f"[{status}] {check.code}: "
                f"{check.message}"
            )

        lines.extend(
            [
                "",
                "-" * 80,
                f"Total checks : {self.total_checks}",
                f"Passed checks: {self.passed_checks}",
                f"Failed checks: {self.failed_checks}",
                "",
                f"FINAL STATUS: {self.status}",
                "=" * 80,
            ]
        )

        return "\n".join(lines)


# =========================================================
# INDEPENDENT INTEGRITY AUDITOR
# =========================================================

class GenStressIntegrityAuditor:

    def __init__(
        self,
        *,
        project_root=None,
        output_root=None,
    ):

        if project_root is None:

            project_root = (
                Path(__file__)
                .resolve()
                .parents[3]
            )

        self.project_root = Path(
            project_root
        ).resolve()

        self.network_dir = (
            self.project_root
            / "networks"
            / "N1_corridor6"
        )

        self.genstress_root = (
            self.network_dir
            / "genstress_v1"
        )

        self.baseline_file = (
            self.network_dir
            / "demand_od0.rou.xml"
        )

        self.network_file = (
            self.network_dir
            / "N1.net.xml"
        )

        if output_root is None:

            output_root = (
                self.genstress_root
                / "composed"
            )

        self.output_root = Path(
            output_root
        ).resolve()

    # =====================================================
    # AUDIT
    # =====================================================

    def audit(self, scenario_id, *, require_provenance=False, ):

        checks = []

        scenario_dir = self.output_root

        # -------------------------------------------------
        # Local check helpers
        # -------------------------------------------------

        def check(code, condition, message):

            condition = bool(condition)

            checks.append(
                IntegrityCheck(
                    code=code,
                    passed=condition,
                    message=message,
                )
            )

            return condition

        def expect(code, actual, expected):

            valid = same_value(
                actual,
                expected,
            )

            if valid:

                message = (
                    f"Expected value confirmed: "
                    f"{expected!r}"
                )

            else:

                message = (
                    f"Expected {expected!r}, "
                    f"observed {actual!r}"
                )

            return check(
                code,
                valid,
                message,
            )

        def result():

            return IntegrityAuditResult(
                scenario_id=str(scenario_id),
                scenario_dir=str(scenario_dir),
                checks=tuple(checks),
            )

        def mapping(parent, key, code):

            value = parent.get(key)

            if not check(
                code,
                isinstance(value, dict),
                f"{key!r} must be a JSON object",
            ):

                return {}

            return value

        # -------------------------------------------------
        # Safe file access
        # -------------------------------------------------

        def safe_file(path, allowed_root, code):

            try:

                path = Path(path)

                resolved = path.resolve()

                allowed_root = Path(
                    allowed_root
                ).resolve()

                if not resolved.is_relative_to(
                    allowed_root
                ):

                    check(
                        code,
                        False,
                        f"Path outside allowed root: {path}",
                    )

                    return None

                if not resolved.is_file():

                    check(
                        code,
                        False,
                        f"Missing file: {path}",
                    )

                    return None

                check(
                    code,
                    True,
                    f"File exists: {path.name}",
                )

                return resolved

            except (OSError, RuntimeError, ValueError) as exc:

                check(
                    code,
                    False,
                    f"File access error: {exc}",
                )

                return None

        def physical_hash(path, allowed_root, code):

            file = safe_file(
                path,
                allowed_root,
                f"{code}.file",
            )

            if file is None:

                return None

            try:

                value = calculate_sha256(file)

            except OSError as exc:

                check(
                    code,
                    False,
                    f"SHA256 calculation failed: {exc}",
                )

                return None

            check(
                code,
                True,
                f"Physical SHA256: {value}",
            )

            return value

        def compare_hash(code, observed, expected):

            valid = (
                isinstance(observed, str)
                and isinstance(expected, str)
                and observed == expected
            )

            if valid:

                message = (
                    f"SHA256 verified: {observed}"
                )

            else:

                message = (
                    f"SHA256 mismatch. "
                    f"Expected: {expected!r}; "
                    f"observed: {observed!r}"
                )

            return check(
                code,
                valid,
                message,
            )

        # =================================================
        # I02 - VALIDATE SCENARIO ID
        # =================================================

        try:

            scenario = parse_scenario_id(
                scenario_id
            )

        except (
            CompositionContractError,
            AttributeError,
            TypeError,
        ) as exc:

            check(
                "I02.scenario_id",
                False,
                f"Invalid scenario ID: {exc}",
            )

            return result()

        check(
            "I02.scenario_id",
            True,
            scenario.scenario_id,
        )

        scenario_dir = (
            self.output_root
            / scenario.scenario_id
        )

        # =================================================
        # I01 - READ MANIFEST
        # =================================================

        manifest_file = safe_file(
            scenario_dir / "manifest.json",
            self.output_root,
            "I01.manifest_file",
        )

        if manifest_file is None:

            return result()

        try:

            with manifest_file.open(
                encoding="utf-8"
            ) as stream:

                manifest = json.load(
                    stream,
                    object_pairs_hook=reject_duplicate_keys,
                    parse_constant=reject_nonfinite_constant,
                )

        except (OSError, ValueError) as exc:

            check(
                "I01.manifest_json",
                False,
                f"Invalid manifest: {exc}",
            )

            return result()

        if not check(
            "I01.manifest_json",
            isinstance(manifest, dict),
            "Manifest must be a valid JSON object",
        ):

            return result()

        # =================================================
        # I01 - GENERATOR METADATA
        # =================================================

        generator = mapping(
            manifest,
            "generator",
            "I01.generator",
        )

        expect(
            "I01.generator_name",
            generator.get("name"),
            GENERATOR_NAME,
        )

        expect(
            "I01.generator_version",
            generator.get("version"),
            GENERATOR_VERSION,
        )

        expect(
            "I01.reference_tag",
            manifest.get("reference_tag"),
            REFERENCE_TAG,
        )

        # =================================================
        # I02-I04 - SCENARIO CONTRACT
        # =================================================

        expect(
            "I02.manifest_scenario_id",
            manifest.get("scenario_id"),
            scenario.scenario_id,
        )

        expect(
            "I03.stress_vector",
            manifest.get("stress_vector"),
            scenario.as_dict(),
        )

        expect(
            "I04.normalized_vector",
            manifest.get("normalized_vector"),
            scenario.normalized(),
        )

        expect(
            "I04.neutral",
            manifest.get("neutral"),
            scenario.is_neutral,
        )

        expect(
            "I04.active_dimensions",
            manifest.get("active_dimensions"),
            list(scenario.active_dimensions),
        )

        # =================================================
        # I05 - OPERATOR ORDER
        # =================================================

        operator_order = mapping(
            manifest,
            "operator_order",
            "I05.operator_order",
        )

        expect(
            "I05.demand_order",
            operator_order.get("demand"),
            list(DEMAND_OPERATOR_ORDER),
        )

        expect(
            "I05.infrastructure_order",
            operator_order.get("infrastructure"),
            list(INFRASTRUCTURE_OPERATORS),
        )

        expect(
            "I05.canonical_id_order",
            operator_order.get("canonical_id"),
            list(STRESS_VECTOR_ORDER),
        )

        # =================================================
        # I06-I07 - INPUT FILES
        # =================================================

        inputs = mapping(
            manifest,
            "inputs",
            "I06.inputs",
        )

        baseline_info = mapping(
            inputs,
            "baseline_demand",
            "I06.baseline",
        )

        network_info = mapping(
            inputs,
            "network",
            "I07.network",
        )

        expect(
            "I06.baseline_path",
            baseline_info.get("file"),
            "networks/N1_corridor6/demand_od0.rou.xml",
        )

        expect(
            "I07.network_path",
            network_info.get("file"),
            "networks/N1_corridor6/N1.net.xml",
        )

        baseline_hash = physical_hash(
            self.baseline_file,
            self.project_root,
            "I06.baseline_physical",
        )

        network_hash = physical_hash(
            self.network_file,
            self.project_root,
            "I07.network_physical",
        )

        compare_hash(
            "I06.baseline_hash",
            baseline_hash,
            baseline_info.get("sha256"),
        )

        compare_hash(
            "I07.network_hash",
            network_hash,
            network_info.get("sha256"),
        )

        # =================================================
        # I08-I09 - TRACE AND PHYSICAL STAGES
        # =================================================

        trace = manifest.get(
            "composition_trace"
        )

        if not check(
            "I08.trace_type",
            isinstance(trace, list),
            "Composition trace must be a list",
        ):

            trace = []

        expect(
            "I08.trace_length",
            len(trace),
            len(EXPECTED_STAGES),
        )

        previous_hash = baseline_hash

        stage_hashes = {}

        for index, (operator, relative_path) in enumerate(
            EXPECTED_STAGES
        ):

            code = f"I08.stage_{operator}"

            if index < len(trace):

                entry = trace[index]

            else:

                entry = None

            if not check(
                f"{code}.entry",
                isinstance(entry, dict),
                f"Trace entry for {operator}",
            ):

                entry = {}

            expect(
                f"{code}.stage",
                entry.get("stage"),
                operator,
            )

            expect(
                f"{code}.operator",
                entry.get("operator"),
                operator,
            )

            expect(
                f"{code}.path",
                entry.get("output_file"),
                relative_path,
            )

            # Read the fixed physical stage path.
            # Never trust a path supplied by the manifest.

            observed_hash = physical_hash(
                scenario_dir / relative_path,
                scenario_dir,
                f"{code}.physical",
            )

            compare_hash(
                f"{code}.output_hash",
                observed_hash,
                entry.get("output_sha256"),
            )

            # Chain must agree with the actual previous
            # physical artifact, not only the manifest.

            compare_hash(
                f"I09.chain_{operator}",
                entry.get("input_sha256"),
                previous_hash,
            )

            stage_hashes[operator] = (
                observed_hash
            )

            previous_hash = observed_hash

        # =================================================
        # I10 - FINAL OUTPUTS
        # =================================================

        outputs = mapping(
            manifest,
            "outputs",
            "I10.outputs",
        )

        demand_info = mapping(
            outputs,
            "demand",
            "I10.demand",
        )

        capacity_info = mapping(
            outputs,
            "capacity",
            "I10.capacity",
        )

        expect(
            "I10.demand_path",
            demand_info.get("file"),
            "demand.rou.xml",
        )

        expect(
            "I10.capacity_path",
            capacity_info.get("file"),
            "capacity.add.xml",
        )

        demand_hash = physical_hash(
            scenario_dir / "demand.rou.xml",
            scenario_dir,
            "I10.demand_physical",
        )

        capacity_hash = physical_hash(
            scenario_dir / "capacity.add.xml",
            scenario_dir,
            "I10.capacity_physical",
        )

        compare_hash(
            "I10.demand_hash",
            demand_hash,
            demand_info.get("sha256"),
        )

        compare_hash(
            "I10.capacity_hash",
            capacity_hash,
            capacity_info.get("sha256"),
        )

        # =================================================
        # I11 - FINAL DEMAND MUST MATCH P
        # =================================================

        compare_hash(
            "I11.final_demand_equals_P",
            demand_hash,
            stage_hashes.get("P"),
        )

        # =================================================
        # I12 - CANONICAL CAPACITY EQUIVALENCE
        # =================================================

        canonical_capacity = (
            self.genstress_root
            / "capacity"
            / scenario.C
            / f"capacity_{scenario.C.lower()}.add.xml"
        )

        canonical_capacity_hash = physical_hash(
            canonical_capacity,
            self.genstress_root,
            "I12.canonical_capacity",
        )

        compare_hash(
            "I12.capacity_equivalence",
            capacity_hash,
            canonical_capacity_hash,
        )

        # -------------------------------------------------
        # Capacity metadata
        # -------------------------------------------------

        capacity_metadata = mapping(
            manifest,
            "capacity",
            "I12.capacity_metadata",
        )

        expected_z = scenario.normalized()["z_C"]

        expected_speed_factor = (
            1.0 - 0.60 * expected_z
        )

        expect(
            "I12.capacity_level",
            capacity_metadata.get("level"),
            scenario.C,
        )

        expect(
            "I12.capacity_stress_value",
            capacity_metadata.get("stress_value"),
            expected_z,
        )

        observed_speed_factor = (
            capacity_metadata.get("speed_factor")
        )

        check(
            "I12.capacity_speed_factor",
            (
                type(observed_speed_factor) in (int, float)
                and math.isclose(
                    observed_speed_factor,
                    expected_speed_factor,
                    rel_tol=0.0,
                    abs_tol=1e-12,
                )
            ),
            (
                f"Expected speed factor "
                f"{expected_speed_factor:.4f}; "
                f"observed {observed_speed_factor!r}"
            ),
        )

        expect(
            "I12.target_lane_count",
            capacity_metadata.get("target_lane_count"),
            4,
        )

        expect(
            "I12.directional_symmetry",
            capacity_metadata.get("directionally_symmetric"),
            True,
        )

        expect(
            "I12.canonical_equivalent",
            capacity_metadata.get("canonical_equivalent"),
            True,
        )

        # =================================================
        # I13 - CANONICAL DEMAND EQUIVALENCE
        # =================================================

        canonical_demand = (
            self.genstress_root
            / "demand"
            / scenario.D
            / f"demand_{scenario.D.lower()}.rou.xml"
        )

        canonical_demand_hash = physical_hash(
            canonical_demand,
            self.genstress_root,
            "I13.canonical_demand",
        )

        compare_hash(
            "I13.D_stage_equivalence",
            stage_hashes.get("D"),
            canonical_demand_hash,
        )

        # =================================================
        # I14 - FINAL COMPOSITION STATE
        # =================================================

        final_state = mapping(
            manifest,
            "final_state",
            "I14.final_state",
        )

        expect(
            "I14.current_stage",
            final_state.get("current_stage"),
            "P",
        )

        expect(
            "I14.trace_length",
            final_state.get("trace_length"),
            4,
        )

        expect(
            "I14.capacity_attached",
            final_state.get("capacity_attached"),
            True,
        )

        # =================================================
        # I15 - NEUTRAL EQUIVALENCE
        # =================================================

        if scenario.is_neutral:

            compare_hash(
                "I15.neutral_final_demand",
                demand_hash,
                baseline_hash,
            )

            for operator in (
                "D",
                "A",
                "T",
                "P",
            ):

                compare_hash(
                    f"I15.neutral_stage_{operator}",
                    stage_hashes.get(operator),
                    baseline_hash,
                )



            # =================================================
            # I16 - CODE AND CONFIGURATION PROVENANCE
            # =================================================

            if require_provenance:

                provenance_failures = verify_provenance(
                    self.project_root,
                    manifest.get("provenance"),
                )

                if provenance_failures:

                    for code, message in provenance_failures:

                        check(
                            f"I16.{code}",
                            False,
                            message,
                        )

                else:

                    check(
                        "I16.provenance",
                        True,
                        "Recorded Git commit, reference tag "
                        "and historical configuration verified.",
                    )




        return result()