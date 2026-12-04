# Frozen research decisions

- Paper 1 studies discovery and characterization of vulnerabilities, not robust-controller training.
- The core claim concerns diverse plausible failure distributions, not only a single worst case.
- N1 is for development/tuning; N2 and N3 are for evaluation.
- Discovery uses common seeds; critical cases are confirmed with independent seeds.
- No scientific endpoint is changed after the main experiment begins without a new protocol version.

D10 - U-turns are disabled in N1 CORRIDOR-6.

Rationale:
The experimental corridor does not model legal U-turn movements at
signalized intersections. netconvert is therefore executed with
--no-turnarounds true.

Status:
Frozen for N1 v1.0.

D10 - U-turns disabled in N1 CORRIDOR-6

Decision:
N1 is built with --no-turnarounds true.

Rationale:
U-turn movements are outside the scope of the experimental corridor.

Status:
Frozen for N1 v1.0.


D11 - N1 lane connections inferred by netconvert

Decision:
N1 v1.0 uses netconvert-generated lane-to-lane connections
instead of an explicit connections.con.xml.

Validation:
Automated tests verify:
- no U-turns,
- three legal movements on internal approaches,
- expected westbound lane assignment at J3.

Rationale:
The automatically generated connections match the intended
two-lane arterial geometry.

Status:
Frozen unless later behavioral validation reveals a defect.


D12 - N1 traffic signal phase structure

Decision:
All six signalized intersections use the same six-phase structure:

0. EW green
1. EW yellow
2. all-red
3. NS green
4. NS yellow
5. all-red

Yellow duration = 3 s.
All-red duration = 1 s.

Permissive left turns retain the g/G relationships generated
and validated by SUMO.

Current engineering green times:
EW = 30 s
NS = 20 s

These green durations are provisional and are NOT frozen as
the final Fixed-Time baseline for the Paper 1 experiments.

Status:
Phase structure frozen.
Green split provisional.


D13 - Explicit seeds for demand validation

Decision:
All validation simulations use an explicit SUMO seed.

Initial engineering seed:
17

Rationale:
The SUMO default is deterministic, but explicit seeds improve
experimental traceability and avoid dependence on implicit defaults.

Status:
Frozen for engineering validation.


D14 - Turning movement smoke test at J3

Decision:
J3 turning behavior was validated using four route distributions,
one for each approach.

Validation turning proportions:
Right   = 0.15
Through = 0.70
Left    = 0.15

The routeDistribution mechanism is accepted for behavioral
validation but will not define the final nominal OD0 demand.

The nominal OD0 will use explicit movement flows to make
turning proportions controlled and auditable.

Seed used for turning smoke test:
17

Result:
All 12 movements were successfully observed and classified.
240/240 vehicles were analyzed.

Status:
Validated.


D15 - N1 nominal demand OD0 v1

Demand window:
1200 s

Entry demand:
W = 360 veh/h
E = 360 veh/h

N1...N6 = 120 veh/h each
S1...S6 = 120 veh/h each

Turning structure:
15% right
70% through
15% left

Expected demand:
720 vehicles.

OD0 uses deterministic departure schedules and exact
movement counts.

Status:
Frozen as the engineering nominal demand for N1.


D16 - Fixed-Time green split calibration

Experiment:
N1 + OD0, synchronized offsets, cycle = 58 s.

Calibration seeds:
17, 29, 43, 71, 97.

Candidates:
EW/NS = 20/30, 25/25, 30/20, 35/15, 40/10.

Selection rule:
1. Valid in all calibration seeds.
2. Minimum mean TimeLoss.
3. Minimum mean P95 TimeLoss.
4. Minimum mean P95 WaitingTime.

Result:
FT_EW40_NS10 selected.

Mean TimeLoss = 24.694711 s.
Mean P95 TimeLoss = 51.0234 s.
Mean P95 WaitingTime = 43.005 s.

The selected solution lies at the frozen minimum
NS green constraint (10 s). Configurations below
10 s NS green are outside the experimental design.

Status:
Green split frozen.
Offsets pending calibration.

D17 - Fixed-Time offset calibration

Selected green split:
EW = 40 s
NS = 10 s
Cycle = 58 s

Calibration seeds:
17, 29, 43, 71, 97

Offset candidates:

SYNC0  = [0, 0, 0, 0, 0, 0]
SYNC29 = [29, 29, 29, 29, 29, 29]
ALT_A  = [0, 29, 0, 29, 0, 29]
ALT_B  = [29, 0, 29, 0, 29, 0]

Selection rule:
1. Valid in all calibration seeds.
2. Minimum mean TimeLoss.
3. Minimum mean P95 TimeLoss.
4. Minimum mean P95 WaitingTime.

Selected strategy:
ALT_A

Calibration result:
mean TimeLoss = 23.535725 s
mean P95 TimeLoss = 52.7212 s
mean P95 WaitingTime = 43.010 s

ALT_A and ALT_B showed nearly equivalent performance,
consistent with the spatial symmetry of N1.

Status:
Selected from calibration.
Independent validation pending.

D18 - C1 Fixed-Time baseline frozen

Controller ID:
C1_FIXEDTIME_v1.0

Network:
N1 CORRIDOR-6

Nominal demand:
OD0 v1

Cycle:
58 s

Phase timings:
EW green   = 40 s
EW yellow  = 3 s
all-red    = 1 s
NS green   = 10 s
NS yellow  = 3 s
all-red    = 1 s

Offsets:
J1 = 0 s
J2 = 29 s
J3 = 0 s
J4 = 29 s
J5 = 0 s
J6 = 29 s

Selection process:
- 25 green-split calibration runs
- 20 offset calibration runs
- 40 independent holdout validation runs
- E2 queue audit

Holdout result:
ALT_A remained the highest-ranked configuration according
to the pre-specified primary metric.

E2 audit:
Maximum observed queue <= 3 vehicles.
Maximum observed jam length ~15.34 m.
No detector saturation was observed.
No evidence of cross-street starvation under OD0.

Status:
FROZEN as C1 Fixed-Time baseline for Paper 1.