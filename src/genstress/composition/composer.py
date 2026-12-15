from dataclasses import dataclass
from pathlib import Path

import json
import shutil


from genstress.composition.contract import (
    DEMAND_OPERATOR_ORDER,
    INFRASTRUCTURE_OPERATORS,
    STRESS_VECTOR_ORDER,
    ScenarioVector,
    parse_scenario_id,
)

from genstress.composition.state import (
    CompositionState,
    DemandSnapshot,
    sha256_file,
)

from genstress.composition.operators.demand import (
    apply_demand_stage,
)

from genstress.composition.operators.asymmetry import (
    apply_asymmetry_stage,
)

from genstress.composition.operators.turning import (
    apply_turning_stage,
)

from genstress.composition.operators.pulse import (
    apply_pulse_stage,
)

from genstress.composition.operators.capacity import (
    apply_capacity_stage,
)

from genstress.composition.provenance import (
    ProvenanceError,
    capture_provenance,
    require_clean_provenance,
)

# =========================================================
# CONSTANTS
# =========================================================

GENERATOR_NAME = "GenStressComposer"

GENERATOR_VERSION = "1.0-development"

REFERENCE_TAG = "genstress-v1-phase7b"


# =========================================================
# ERROR
# =========================================================

class GenStressComposerError(
    RuntimeError
):
    pass


# =========================================================
# RESULT
# =========================================================

@dataclass(frozen=True)
class CompositionResult:

    scenario_id: str

    scenario_dir: str

    demand_file: str

    capacity_file: str

    manifest_file: str

    demand_sha256: str

    capacity_sha256: str

    network_sha256: str

    trace_length: int

    current_stage: str


# =========================================================
# COMPOSER
# =========================================================

class GenStressComposer:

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

        self.project_root = (
            Path(
                project_root
            )
            .resolve()
        )

        self.network_dir = (
            self.project_root
            / "networks"
            / "N1_corridor6"
        )

        self.baseline_file = (
            self.network_dir
            / "demand_od0.rou.xml"
        )

        self.network_file = (
            self.network_dir
            / "N1.net.xml"
        )

        self.genstress_root = (
            self.network_dir
            / "genstress_v1"
        )

        if output_root is None:

            output_root = (
                self.genstress_root
                / "composed"
            )

        self.output_root = Path(
            output_root
        )

        self._validate_environment()

    # =====================================================
    # ENVIRONMENT
    # =====================================================

    def _validate_environment(
        self,
    ):

        required = [
            self.baseline_file,
            self.network_file,
            self.genstress_root,
        ]

        for path in required:

            if not path.exists():

                raise FileNotFoundError(
                    path
                )

    # =====================================================
    # PATH IDENTITY
    # =====================================================

    def _project_relative(
        self,
        path,
    ):

        path = (
            Path(path)
            .resolve()
        )

        try:

            return (
                path.relative_to(
                    self.project_root
                )
                .as_posix()
            )

        except ValueError:

            return path.name

    # =====================================================
    # PREPARE SCENARIO DIRECTORY
    # =====================================================

    def _prepare_scenario_dir(
        self,
        *,
        scenario,
        overwrite,
    ):

        scenario_dir = (
            self.output_root
            / scenario.scenario_id
        )

        if scenario_dir.exists():

            if not overwrite:

                raise GenStressComposerError(
                    f"Scenario already exists: "
                    f"{scenario_dir}. "
                    f"Use overwrite=True to "
                    f"regenerate it."
                )

            shutil.rmtree(
                scenario_dir
            )

        scenario_dir.mkdir(
            parents=True,
            exist_ok=False,
        )

        return scenario_dir

    # =====================================================
    # MANIFEST TRACE
    # =====================================================

    def _manifest_trace(
        self,
        *,
        state,
        scenario_dir,
    ):

        trace = []

        for entry in state.trace:

            output_path = Path(
                entry.output_file
            )

            try:

                output_identity = (
                    output_path
                    .resolve()
                    .relative_to(
                        scenario_dir.resolve()
                    )
                    .as_posix()
                )

            except ValueError:

                output_identity = (
                    output_path.name
                )

            trace.append(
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
                        output_identity,
                }
            )

        return trace

    # =====================================================
    # BUILD MANIFEST
    # =====================================================

    def _build_manifest(
        self,
        *,
        scenario,
        state,
        scenario_dir,
        final_demand_file,
        capacity_file,
        capacity_result,
    ):

        baseline_hash = (
            sha256_file(
                self.baseline_file
            )
        )

        network_hash = (
            sha256_file(
                self.network_file
            )
        )

        demand_hash = (
            sha256_file(
                final_demand_file
            )
        )

        capacity_hash = (
            sha256_file(
                capacity_file
            )
        )

        return {
            "generator": {
                "name":
                    GENERATOR_NAME,

                "version":
                    GENERATOR_VERSION,
            },

            "scenario_id":
                scenario.scenario_id,

            "stress_vector":
                scenario.as_dict(),

            "normalized_vector":
                scenario.normalized(),

            "neutral":
                scenario.is_neutral,

            "active_dimensions":
                list(
                    scenario.active_dimensions
                ),

            "operator_order": {
                "demand":
                    list(
                        DEMAND_OPERATOR_ORDER
                    ),

                "infrastructure":
                    list(
                        INFRASTRUCTURE_OPERATORS
                    ),

                "canonical_id":
                    list(
                        STRESS_VECTOR_ORDER
                    ),
            },

            "reference_tag":
                REFERENCE_TAG,

            "inputs": {
                "baseline_demand": {
                    "file":
                        self._project_relative(
                            self.baseline_file
                        ),

                    "sha256":
                        baseline_hash,
                },

                "network": {
                    "file":
                        self._project_relative(
                            self.network_file
                        ),

                    "sha256":
                        network_hash,
                },
            },

            "composition_trace":
                self._manifest_trace(
                    state=
                        state,

                    scenario_dir=
                        scenario_dir,
                ),

            "outputs": {
                "demand": {
                    "file":
                        "demand.rou.xml",

                    "sha256":
                        demand_hash,
                },

                "capacity": {
                    "file":
                        "capacity.add.xml",

                    "sha256":
                        capacity_hash,
                },
            },

            "capacity": {
                "level":
                    scenario.C,

                "stress_value":
                    capacity_result.stress_value,

                "speed_factor":
                    capacity_result.speed_factor,

                "target_lane_count":
                    capacity_result.target_lane_count,

                "directionally_symmetric":
                    capacity_result.directionally_symmetric,

                "canonical_equivalent":
                    capacity_result.canonical_equivalent,
            },

            "final_state": {
                "current_stage":
                    state.current_stage,

                "trace_length":
                    len(
                        state.trace
                    ),

                "capacity_attached":
                    (
                        state.capacity_file
                        is not None
                    ),
            },
        }

    # =====================================================
    # COMPOSE
    # =====================================================

    def compose(
        self,
        scenario,
        *,
        overwrite=False,
        require_clean_git=False,
    ):

        # -------------------------------------------------
        # Parse / validate scenario
        # -------------------------------------------------

        if isinstance(
            scenario,
            str,
        ):

            scenario = (
                parse_scenario_id(
                    scenario
                )
            )

        if not isinstance(
            scenario,
            ScenarioVector,
        ):

            raise TypeError(
                "scenario must be either "
                "a canonical scenario ID "
                "or ScenarioVector."
            )


# =================================================
# CAPTURE GENERATION PROVENANCE
# =================================================

        provenance = capture_provenance(
            self.project_root
        )

        if require_clean_git:

            require_clean_provenance(
                self.project_root,
                provenance,
            )


        # -------------------------------------------------
        # Workspace
        # -------------------------------------------------

        scenario_dir = (
            self._prepare_scenario_dir(
                scenario=
                    scenario,

                overwrite=
                    overwrite,
            )
        )

        stages_dir = (
            scenario_dir
            / "stages"
        )

        d_dir = (
            stages_dir
            / "01_D"
        )

        a_dir = (
            stages_dir
            / "02_A"
        )

        t_dir = (
            stages_dir
            / "03_T"
        )

        p_dir = (
            stages_dir
            / "04_P"
        )

        for directory in (
            d_dir,
            a_dir,
            t_dir,
            p_dir,
        ):

            directory.mkdir(
                parents=True,
                exist_ok=False,
            )

        # -------------------------------------------------
        # Stage files
        # -------------------------------------------------

        d_file = (
            d_dir
            / "demand.rou.xml"
        )

        a_file = (
            a_dir
            / "demand.rou.xml"
        )

        t_file = (
            t_dir
            / "demand.rou.xml"
        )

        p_file = (
            p_dir
            / "demand.rou.xml"
        )

        final_demand_file = (
            scenario_dir
            / "demand.rou.xml"
        )

        capacity_file = (
            scenario_dir
            / "capacity.add.xml"
        )

        manifest_file = (
            scenario_dir
            / "manifest.json"
        )

        # -------------------------------------------------
        # Initial state
        # -------------------------------------------------

        state = CompositionState(
            scenario_id=
                scenario.scenario_id,

            baseline_demand_file=
                str(
                    self.baseline_file
                ),

            network_file=
                str(
                    self.network_file
                ),

            current_demand_file=
                str(
                    self.baseline_file
                ),
        )

        # =================================================
        # D
        # =================================================

        apply_demand_stage(
            state=
                state,

            level=
                scenario.D,

            output_file=
                d_file,

            genstress_root=
                self.genstress_root,
        )

        # =================================================
        # A
        # =================================================

        apply_asymmetry_stage(
            state=
                state,

            level=
                scenario.A,

            output_file=
                a_file,

            genstress_root=
                self.genstress_root,
        )

        # =================================================
        # T
        # =================================================

        apply_turning_stage(
            state=
                state,

            level=
                scenario.T,

            output_file=
                t_file,

            genstress_root=
                self.genstress_root,
        )

        # =================================================
        # P
        # =================================================

        apply_pulse_stage(
            state=
                state,

            level=
                scenario.P,

            output_file=
                p_file,

            genstress_root=
                self.genstress_root,
        )

        if (
            state.current_stage
            != "P"
        ):

            raise GenStressComposerError(
                "Demand composition did not "
                "finish at P stage."
            )

        if (
            len(
                state.trace
            )
            != 4
        ):

            raise GenStressComposerError(
                "Demand composition trace "
                "must contain exactly "
                "four stages."
            )

        # =================================================
        # FINAL DEMAND
        # =================================================

        shutil.copy2(
            p_file,
            final_demand_file,
        )

        if (
            sha256_file(
                final_demand_file
            )
            !=
            sha256_file(
                p_file
            )
        ):

            raise GenStressComposerError(
                "Final demand is not "
                "byte-identical to P-stage "
                "output."
            )

        # =================================================
        # CAPACITY
        # =================================================

        capacity_result = (
            apply_capacity_stage(
                state=
                    state,

                level=
                    scenario.C,

                output_file=
                    capacity_file,

                genstress_root=
                    self.genstress_root,
            )
        )

        # Capacity must remain orthogonal.

        if (
            state.current_stage
            != "P"
        ):

            raise GenStressComposerError(
                "Capacity changed the "
                "demand stage."
            )

        if (
            len(
                state.trace
            )
            != 4
        ):

            raise GenStressComposerError(
                "Capacity changed the "
                "demand trace."
            )

        # =================================================
        # FINAL SNAPSHOT
        # =================================================

        final_snapshot = (
            DemandSnapshot.from_file(
                final_demand_file
            )
        )

        # =================================================
        # MANIFEST
        # =================================================

        manifest = (
            self._build_manifest(
                scenario=
                    scenario,

                state=
                    state,

                scenario_dir=
                    scenario_dir,

                final_demand_file=
                    final_demand_file,

                capacity_file=
                    capacity_file,

                capacity_result=
                    capacity_result,
            )
        )


        # =================================================
        # FINAL PROVENANCE CONSISTENCY CHECK
        # =================================================

        if require_clean_git:

            final_provenance = capture_provenance(
                self.project_root
            )

            require_clean_provenance(
                self.project_root,
                final_provenance,
            )

            if final_provenance != provenance:

                raise ProvenanceError(
                    "Repository or configuration provenance "
                    "changed during scenario generation."
                )

        # =================================================
        # ATTACH PROVENANCE TO MANIFEST
        # =================================================

        manifest["provenance"] = provenance




        with manifest_file.open(
            "w",
            encoding="utf-8",
            newline="\n",
        ) as file:

            json.dump(
                manifest,
                file,
                indent=2,
                sort_keys=True,
            )

            file.write(
                "\n"
            )

        # =================================================
        # RESULT
        # =================================================

        return CompositionResult(
            scenario_id=
                scenario.scenario_id,

            scenario_dir=
                str(
                    scenario_dir
                ),

            demand_file=
                str(
                    final_demand_file
                ),

            capacity_file=
                str(
                    capacity_file
                ),

            manifest_file=
                str(
                    manifest_file
                ),

            demand_sha256=
                final_snapshot.sha256,

            capacity_sha256=
                sha256_file(
                    capacity_file
                ),

            network_sha256=
                sha256_file(
                    self.network_file
                ),

            trace_length=
                len(
                    state.trace
                ),

            current_stage=
                state.current_stage,
        )