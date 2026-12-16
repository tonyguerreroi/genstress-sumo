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


D19 - C2 MaxPressure v1 diagnostic

Context:
C2 MaxPressure v1 was compared against the frozen
C1 Fixed-Time baseline using 10 paired holdout seeds.

Operational validity:
C2 valid runs = 10/10.
No network instability or queue collapse was observed.

Paired performance:

Mean TimeLoss:
C1 = 23.601 s
C2 = 30.140 s
Change = +27.74%
95% paired bootstrap CI = [5.708, 7.345] s
C1 wins = 10/10

P95 TimeLoss:
C1 = 53.001 s
C2 = 78.746 s
Change = +48.58%
95% paired bootstrap CI = [23.220, 27.998] s
C1 wins = 10/10

Mean WaitingTime:
C1 = 14.391 s
C2 = 14.608 s
Change = +1.56%
95% paired bootstrap CI = [-0.284, 0.706] s
No clear performance difference.

P95 WaitingTime:
C1 = 42.465 s
C2 = 44.965 s
Change = +5.95%
95% paired bootstrap CI = [0.407, 4.605] s


C2 switching diagnostics:

Mean switches per run = 617.8
Observed range = 611-622 switches

C2 switches per TLS-hour = 154.45
C1 switches per TLS-hour = 124.14

C2 transition-time fraction = 17.16%
C1 transition-time fraction = 13.79%

Mean C2 green duration = 18.56 s
Mean EW green duration = 19.06 s
Mean NS green duration = 18.07 s


Pressure-switch diagnostics:

Median pressure margin = 3.0

Fraction of pressure-triggered switches with:
margin <= 0.5 = 0.7%
margin <= 1.0 = 14.7%


Interpretation:

C2 v1 is operationally stable, but performs substantially
worse than the calibrated C1 baseline in TimeLoss.

The degradation is not explained by excessive stopped
waiting or by network saturation.

C2 performs approximately 24% more phase switching per
TLS-hour than C1 and spends approximately 3.37 additional
percentage points of signal time in yellow/all-red
transitions.

However, the pressure-margin analysis does not support the
hypothesis that most switches are caused by extremely small
pressure differences:
only 0.7% occur with margin <= 0.5 and 14.7% with
margin <= 1.0.

Therefore, simple pressure chattering is unlikely to be the
dominant explanation.

The current evidence instead supports two stronger
hypotheses:

1. C2 introduces higher transition overhead than C1.
2. Local decentralized phase selection removes the
   coordinated arterial progression provided by C1.

The combination of similar Mean WaitingTime but much larger
Mean and P95 TimeLoss is consistent with degraded corridor
progression, repeated deceleration, and less favorable
signal arrival patterns.

C2 v1 will be preserved as the vanilla/reference
MaxPressure implementation.

Any improved MaxPressure controller must be implemented as
a new version and must not overwrite C2 v1.

Status:
FASE 6G CLOSED.


D20 - C2 MaxPressure persistence calibration

Objective:
Test whether the performance degradation observed in C2
could be mitigated by reducing phase switching through a
larger minimum green time.

Development seeds:
17, 29, 43, 71, 97.

Candidates:
MP10: min green = 10 s
MP15: min green = 15 s
MP20: min green = 20 s
MP25: min green = 25 s
MP30: min green = 30 s

All candidates completed 5/5 valid runs.

Results:

MP10:
Mean TimeLoss = 30.681 s
Mean P95 TimeLoss = 80.492 s
Mean switches = 619.6
Transition time = 17.21%

MP15:
Mean TimeLoss = 32.827 s
Mean P95 TimeLoss = 90.119 s
Mean switches = 474.4
Transition time = 13.18%

MP20:
Mean TimeLoss = 41.064 s
Mean P95 TimeLoss = 115.174 s
Mean switches = 396.2
Transition time = 11.01%

MP25:
Mean TimeLoss = 43.485 s
Mean P95 TimeLoss = 119.543 s
Mean switches = 354.8
Transition time = 9.86%

MP30:
Mean TimeLoss = 49.178 s
Mean P95 TimeLoss = 135.086 s
Mean switches = 325.0
Transition time = 9.03%

Decision:
MP10 is retained.

Interpretation:
Increasing minimum green substantially reduces switching and
transition overhead, but consistently worsens TimeLoss,
WaitingTime, and tail performance.

Therefore, excessive transition overhead is not the dominant
cause of the C2-v1 performance gap relative to C1.

The evidence supports retaining min_green = 10 s and
investigating loss of arterial coordination as the next
mechanism.

Status:
FASE 6H-1 CLOSED.


D21 - Coordination-Aware MaxPressure calibration

Objective:
Test whether a soft temporal coordination prior can recover
the corridor-progression performance lost by vanilla
MaxPressure.

Development seeds:
17, 29, 43, 71, 97.

Candidates:
CMP0: lambda = 0
CMP1: lambda = 1
CMP2: lambda = 2
CMP3: lambda = 3
CMP4: lambda = 4

All candidates completed 5/5 valid runs.

Critical ablation:
CMP0 reproduced MP10/C2-v1 exactly for all development
seeds.

Results:

CMP0:
Mean TimeLoss = 30.681 s
Mean P95 TimeLoss = 80.492 s
Coordination override rate = 0%

CMP1:
Mean TimeLoss = 28.614 s
Mean P95 TimeLoss = 75.607 s
Coordination override rate = 13.58%

CMP2:
Mean TimeLoss = 27.711 s
Mean P95 TimeLoss = 66.322 s
Coordination override rate = 22.43%

CMP3:
Mean TimeLoss = 24.712 s
Mean P95 TimeLoss = 53.354 s
Coordination override rate = 31.96%

CMP4:
Mean TimeLoss = 23.308 s
Mean P95 TimeLoss = 53.056 s
Coordination override rate = 35.58%

Selected candidate:
CMP4
lambda = 4

Interpretation:

Increasing the coordination prior progressively recovered
the TimeLoss performance lost by vanilla MaxPressure.

The result strongly supports the hypothesis that loss of
corridor progression was a major contributor to C2-v1
performance degradation.

The improvement cannot be attributed only to reduced
switching, since the previous minimum-green experiment
showed that reducing switching alone worsened performance.

CMP4 performs fewer switches than vanilla MaxPressure, but
the timing of those switches is structured by the
coordination prior.

Important limitation:
CMP4 operates in a strongly coordination-dominated regime.

When coordination and raw pressure disagree:
coordination wins approximately 99.43% of conflicts,
while raw pressure wins approximately 0.57%.

Therefore CMP4 remains technically adaptive, but its
behavior is very close to the coordination reference during
conflicting decisions.

Zero-pressure coordination switches remain common,
suggesting that part of the coordination benefit may come
from anticipatory signal changes before queues form.

Status:
FASE 6H-2 CLOSED.

CMP4 is retained as the performance-selected CA-MP
development candidate.

Independent validation is required before freezing the
controller.



D22 - Development comparison C1 vs C2 vs CMP4

Controllers:

C1:
Calibrated Fixed-Time
EW/NS = 40/10 s
Offsets = [0,29,0,29,0,29]

C2:
Vanilla MaxPressure
min_green = 10 s
max_green = 60 s
decision interval = 5 s

CMP4:
Coordination-Aware MaxPressure
lambda = 4
same MaxPressure timing parameters as C2.

Development seeds:
17, 29, 43, 71, 97.

--------------------------------------------------
C1 vs C2
--------------------------------------------------

Mean TimeLoss:
C1 = 23.536 s
C2 = 30.681 s
C2-C1 = +7.146 s
Change = +30.37%
C1 wins = 5/5.

P95 TimeLoss:
C1 = 52.721 s
C2 = 80.492 s
Change = +52.67%
C1 wins = 5/5.

Conclusion:
Vanilla MaxPressure performs substantially worse than the
calibrated coordinated Fixed-Time baseline.

--------------------------------------------------
C2 vs CMP4
--------------------------------------------------

Mean TimeLoss:
C2 = 30.681 s
CMP4 = 23.308 s
Change = -23.98%
CMP4 wins = 5/5.

P95 TimeLoss:
Change = -33.95%
CMP4 wins = 5/5.

Mean WaitingTime:
Change = -6.34%
CMP4 wins = 5/5.

P95 WaitingTime:
Change = -10.52%
CMP4 wins = 5/5.

Conclusion:
The coordination-aware term recovers essentially the full
performance gap observed between vanilla MaxPressure and C1.

--------------------------------------------------
C1 vs CMP4
--------------------------------------------------

Mean TimeLoss:
C1 = 23.536 s
CMP4 = 23.308 s
Change = -0.96%
CMP4 wins = 3/5.
95% bootstrap CI includes zero.

P95 TimeLoss:
C1 = 52.721 s
CMP4 = 53.056 s
Change = +0.64%.
No clear difference.

Mean WaitingTime:
C1 = 14.444 s
CMP4 = 14.017 s
Change = -2.94%
CMP4 wins = 5/5.

P95 WaitingTime:
C1 = 43.010 s
CMP4 = 41.700 s
Change = -3.02%.

Interpretation:

CMP4 reaches approximately the same TimeLoss performance
as the calibrated C1 baseline while showing lower waiting
metrics on the development seeds.

Together with the failed persistence experiment, these
results support loss of arterial progression rather than
transition overhead alone as the principal mechanism
behind the vanilla MaxPressure performance degradation.

Important limitation:
CMP4 is strongly coordination-dominated when raw pressure
and the coordination prior disagree.

These results are DEVELOPMENT evidence only.

No final superiority claim will be made until evaluation
on completely unseen seeds.

Status:
FASE 6H CLOSED.

CMP4 is promoted as the candidate controller for
independent validation and is provisionally designated:

C3_COORD_MAXPRESSURE_v1.0


D23 - Phase 6I independent validation protocol

Purpose:
Perform an independent evaluation of the three frozen
traffic-signal controllers before beginning GenStress
experiments.

Controllers:

C1_FIXEDTIME
EW green = 40 s
NS green = 10 s
Cycle = 58 s
Offsets = [0,29,0,29,0,29]

C2_MAXPRESSURE
min_green = 10 s
max_green = 60 s
decision_interval = 5 s
hysteresis = 0

C3_COORD_MAXPRESSURE_v1.0
Base controller = C2_MAXPRESSURE
coordination_weight lambda = 4
coordination cycle reference = 58 s
reference offsets = [0,29,0,29,0,29]

No controller parameter may be modified after beginning
Phase 6I.

Independent validation seeds:

67, 73, 79, 83, 89,
101, 103, 107, 109, 113,
127, 131, 137, 139, 149,
151, 157, 163, 167, 173

Seed-selection rule:
First 20 prime numbers greater than 61 that were not used
in any previous calibration, development, or holdout set.

Total experimental runs:
3 controllers x 20 seeds = 60 runs.

Primary endpoint:
Mean TimeLoss.

Secondary endpoints:
P95 TimeLoss
Mean WaitingTime
P95 WaitingTime
Mean queue
P95 queue
Maximum queue
Completion rate
Teleports
Collisions

Primary comparisons:
C1 vs C2
C2 vs C3
C1 vs C3

All comparisons are paired by random seed.

No parameter tuning will be performed using Phase 6I
results.

Status:
PROTOCOL FROZEN BEFORE EXECUTION.



D24 - Phase 6I independent validation

Purpose:
Evaluate the frozen C1, C2, and C3 controllers on a fully
independent set of random seeds not used during controller
development, calibration, or previous holdout analysis.

Independent seeds:
67, 73, 79, 83, 89,
101, 103, 107, 109, 113,
127, 131, 137, 139, 149,
151, 157, 163, 167, 173.

Total runs:
60.

Operational validation:
C1 = 20/20 valid.
C2 = 20/20 valid.
C3 = 20/20 valid.

Total valid runs = 60/60.

Teleports = 0.
Collisions = 0.

Primary endpoint:
Mean TimeLoss.

--------------------------------------------------
C1 vs C2
--------------------------------------------------

C1 mean = 23.4554 s.
C2 mean = 30.4672 s.

Delta C2-C1 = +7.0118 s.
Percent change = +29.95%.

95% paired bootstrap CI:
[6.3829, 7.6389] s.

C1 wins = 20/20.
C2 wins = 0/20.

Cohen dz = 4.7335.

Conclusion:
Vanilla MaxPressure consistently underperforms the
calibrated coordinated Fixed-Time baseline under OD0.

--------------------------------------------------
C2 vs C3
--------------------------------------------------

C2 mean = 30.4672 s.
C3 mean = 23.5106 s.

Delta C3-C2 = -6.9565 s.
Percent change = -22.70%.

95% paired bootstrap CI:
[-7.5413, -6.3770] s.

C3 wins = 20/20.
C2 wins = 0/20.

Cohen dz = -5.0830.

Conclusion:
The coordination-aware controller consistently and
substantially improves upon vanilla MaxPressure on all
20 independent seeds.

The improvement observed during development therefore
generalizes to unseen stochastic realizations.

--------------------------------------------------
C1 vs C3
--------------------------------------------------

C1 mean = 23.4554 s.
C3 mean = 23.5106 s.

Delta C3-C1 = +0.0553 s.
Percent change = +0.24%.

95% paired bootstrap CI:
[-0.1176, 0.2314] s.

C3 wins = 10/20.
C1 wins = 10/20.

Cohen dz = 0.1346.

Interpretation:
No clear difference in Mean TimeLoss was observed between
C1 and C3 on the independent validation set.

C3 therefore matches the Mean TimeLoss performance of the
calibrated Fixed-Time baseline within the observed
independent variability.

This result must not be described as formal statistical
equivalence unless an equivalence margin and equivalence
test are defined separately.

Scientific interpretation:
The independent results support the hypothesis that the
major performance degradation of vanilla MaxPressure on
the corridor is primarily associated with loss of arterial
coordination/progression rather than transition overhead
alone.

Introducing the temporal coordination prior recovers
essentially the full TimeLoss performance gap while
preserving an adaptive pressure-based controller structure.

Important limitation:
The selected C3 configuration operates in a strongly
coordination-dominated regime when coordination and raw
pressure disagree.

Decision:
CMP4 is promoted and frozen as:

C3_COORD_MAXPRESSURE_v1.0

with coordination_weight lambda = 4.

No further tuning of C1, C2, or C3 will be performed using
Phase 6I results.

Status:
PHASE 6I PRIMARY-ENDPOINT VALIDATION PASSED.


D25 - Phase 6I final controller freeze

Phase 6I independent validation has been completed.

Independent validation set:
20 unseen random seeds.

Controllers:
C1 = C1_FIXEDTIME_v1
C2 = C2_MAXPRESSURE_v1
C3 = C3_COORD_MAXPRESSURE_v1.0

C3 parameters:
coordination_weight = 4
min_green = 10 s
max_green = 60 s
decision_interval = 5 s
hysteresis = 0

Operational validation:
60/60 valid runs.
20/20 valid runs per controller.
Teleports = 0.
Collisions = 0.

Primary endpoint:
Mean TimeLoss.

Independent results:

C1 vs C2:
C1 = 23.4554 s
C2 = 30.4672 s
Delta C2-C1 = +7.0118 s
Change = +29.95%
C1 wins = 20/20
95% paired bootstrap CI = [6.3829, 7.6389] s

C2 vs C3:
C2 = 30.4672 s
C3 = 23.5106 s
Delta C3-C2 = -6.9565 s
Change = -22.70%
C3 wins = 20/20
95% paired bootstrap CI = [-7.5413, -6.3770] s

C1 vs C3:
C1 = 23.4554 s
C3 = 23.5106 s
Delta C3-C1 = +0.0553 s
Change = +0.24%
C1 wins = 10/20
C3 wins = 10/20
95% paired bootstrap CI = [-0.1176, 0.2314] s

Interpretation:
Vanilla MaxPressure consistently underperforms the
coordinated Fixed-Time baseline under OD0.

Coordination-Aware MaxPressure recovers essentially the
entire Mean TimeLoss performance gap observed for vanilla
MaxPressure.

C3 matches the Mean TimeLoss performance of C1 within the
observed independent variability.

Important limitation:
C3 operates in a strongly coordination-dominated regime
when raw pressure and the coordination prior disagree.

Decision:
C1, C2, and C3 are frozen.

No further tuning of these controller versions will be
performed using Phase 6I data.

Any future controller modification must use a new
controller version.

C3 is formally promoted from:
C3_COORD_MAXPRESSURE_v1.0

to:
C3_COORD_MAXPRESSURE_v1.0

Phase 6I status:
CLOSED AND FROZEN.


D26 - GenStress v1 stress-space definition

GenStress v1 is defined as a constrained scenario-stress
framework applied to the frozen N1/OD0 baseline.

Stress vector:

z = (D, A, T, C, P)

D = total demand intensity stress
A = directional asymmetry stress
T = turning-pattern stress
C = localized capacity stress
P = temporal demand-pulse stress

GenStress separates stochastic variation from structural
stress:

scenario = G(S0, z, seed)

where S0 is the frozen baseline and z is the stress vector.

The full stress vector will be retained for analysis.
No single scalar stress score will replace the vector.

Experimental progression:

1. One-factor-at-a-time stress sweeps.
2. Compound stress scenarios.
3. Generative/adversarial scenario search.

Operational failure and performance degradation will be
treated separately.

Controllers under test remain frozen:

C1_FIXEDTIME_v1
C2_MAXPRESSURE_v1
C3_COORD_MAXPRESSURE_v1.0

Status:
GENSTRESS FORMALIZATION STARTED.


D27 - GenStress AsymmetryStressOperator validation

Asymmetry Stress was implemented as directional demand
redistribution under constant total demand.

Baseline arterial demand:

Eastbound = 120
Westbound = 120
Other = 480

Total demand = 720.

Stress levels:

AW2:
E = 84
W = 156
I_A = -0.30

AW1:
E = 102
W = 138
I_A = -0.15

A0:
E = 120
W = 120
I_A = 0.00

AE1:
E = 138
W = 102
I_A = +0.15

AE2:
E = 156
W = 84
I_A = +0.30

All scenarios preserve:

total demand = 720
arterial demand = 240
OTHER demand = 480
exact departure-time multiset
active route set

OTHER route composition remains exactly unchanged.

Within-direction route composition deviations remain small,
with maximum observed TVD approximately 0.031.

The corrected implementation uses proportional
route-preserving transfer and prevents elimination of
active donor routes.

Status:
ASYMMETRY STRESS STRUCTURAL VALIDATION PASSED.



D28 - GenStress TurningStressOperator validation

Turning Stress was implemented as movement redistribution
within each approach under constant total demand.

Baseline global movement distribution:

LEFT    = 108
THROUGH = 504
RIGHT   = 108

Total demand = 720.

Stress scenarios:

TL1:
LEFT    = 182
THROUGH = 430
RIGHT   = 108
Transferred = 74

TL2:
LEFT    = 254
THROUGH = 358
RIGHT   = 108
Transferred = 146

TR1:
LEFT    = 108
THROUGH = 430
RIGHT   = 182
Transferred = 74

TR2:
LEFT    = 108
THROUGH = 358
RIGHT   = 254
Transferred = 146

All scenarios preserve:

- total demand
- approach totals
- exact departure-time multiset
- active route set

TL and TR families are structurally symmetric.

Status:
TURNING STRESS STRUCTURAL VALIDATION PASSED.


D30 - GenStress CapacityStressOperator validation

Capacity Stress was implemented as a symmetric localized
speed restriction over the central bidirectional corridor
segment:

J3_J4
J4_J3

Affected lanes:

J3_J4_0
J3_J4_1
J4_J3_0
J4_J3_1

Baseline speed:

13.89 m/s
50.0 km/h

Stress window:

600 <= t < 1800 s

Capacity-stress levels:

C0:
factor = 1.00
speed = 50.0 km/h

C1:
factor = 0.85
speed = 42.5 km/h

C2:
factor = 0.70
speed = 35.0 km/h

C3:
factor = 0.55
speed = 27.5 km/h

C4:
factor = 0.40
speed = 20.0 km/h

The network topology, route set, and lane availability
remain unchanged.

The restriction is applied symmetrically in both
directions.

SUMO smoke validation:

All C0-C4 scenarios loaded successfully.
720/720 vehicles completed in every scenario.
No unfinished vehicles.
No teleports.
No collisions.
No SUMO warnings or errors were detected.

TraCI runtime validation confirmed:

- nominal speed before t=600
- expected stressed speed during the event
- nominal speed restored after t=1800

for all four target lanes and all five stress levels.

Status:
CAPACITY STRESS FULLY VALIDATED.




D31 - GenStress v1 Phase 7B deterministic stress operators freeze

Date: 2026-12-11

Decision
--------

GenStress v1 Phase 7B is considered structurally and operationally validated.

The deterministic stress model is defined as the five-dimensional vector:

    s = (D, A, T, C, P)

where:

    D = Demand Stress
    A = Asymmetry Stress
    T = Turning Stress
    C = Capacity Stress
    P = Pulse Stress

Each dimension has been implemented as an independent operator with a defined neutral level, controlled severity progression, explicit invariants, manifests, structural audits, regression tests, and SUMO operational smoke validation.


1. Demand Stress Operator
-------------------------

Purpose:

Modify total demand magnitude while preserving the baseline route structure as closely as defined by the operator.

Levels:

    D0 = 1.00 x baseline = 720 vehicles
    D1 = 1.15 x baseline = 828 vehicles
    D2 = 1.30 x baseline = 936 vehicles
    D3 = 1.45 x baseline = 1044 vehicles
    D4 = 1.60 x baseline = 1152 vehicles

Neutral level:

    D0

D0 reproduces the baseline demand.

Primary manipulated dimension:

    Total demand magnitude.


2. Asymmetry Stress Operator
----------------------------

Purpose:

Redistribute arterial demand between EASTBOUND and WESTBOUND directions while preserving total demand.

Levels:

    AW2:
        EASTBOUND = 84
        WESTBOUND = 156
        OTHER = 480
        asymmetry index = -0.30

    AW1:
        EASTBOUND = 102
        WESTBOUND = 138
        OTHER = 480
        asymmetry index = -0.15

    A0:
        EASTBOUND = 120
        WESTBOUND = 120
        OTHER = 480
        asymmetry index = 0.00

    AE1:
        EASTBOUND = 138
        WESTBOUND = 102
        OTHER = 480
        asymmetry index = +0.15

    AE2:
        EASTBOUND = 156
        WESTBOUND = 84
        OTHER = 480
        asymmetry index = +0.30

Preserved invariants:

    total demand = 720
    arterial demand = 240
    OTHER demand = 480
    exact departure-time multiset
    active route set

The implementation uses proportional route-preserving transfer and prevents the elimination of active donor routes.

Neutral level:

    A0

Primary manipulated dimension:

    Directional demand balance.


3. Turning Stress Operator
--------------------------

Purpose:

Redistribute movement composition within each approach while preserving total demand and approach totals.

Baseline global movement distribution:

    LEFT = 108
    THROUGH = 504
    RIGHT = 108

Levels:

    TL1:
        LEFT = 182
        THROUGH = 430
        RIGHT = 108
        transferred = 74

    TL2:
        LEFT = 254
        THROUGH = 358
        RIGHT = 108
        transferred = 146

    T0:
        LEFT = 108
        THROUGH = 504
        RIGHT = 108

    TR1:
        LEFT = 108
        THROUGH = 430
        RIGHT = 182
        transferred = 74

    TR2:
        LEFT = 108
        THROUGH = 358
        RIGHT = 254
        transferred = 146

Preserved invariants:

    total demand = 720
    approach totals
    exact departure-time multiset
    active route set

The TL and TR families are structurally symmetric.

Neutral level:

    T0

Primary manipulated dimension:

    LEFT / THROUGH / RIGHT composition.


4. Capacity Stress Operator
---------------------------

Purpose:

Apply a localized and symmetric operational capacity restriction without modifying the network topology, route set, or lane availability.

Mechanism:

    localized speed restriction using SUMO variableSpeedSign

Target segment:

    J3_J4
    J4_J3

Target lanes:

    J3_J4_0
    J3_J4_1
    J4_J3_0
    J4_J3_1

Baseline speed:

    13.89 m/s
    50.0 km/h

Stress window:

    600 <= t < 1800 s

Levels:

    C0:
        speed factor = 1.00
        speed = 50.0 km/h

    C1:
        speed factor = 0.85
        speed = 42.5 km/h

    C2:
        speed factor = 0.70
        speed = 35.0 km/h

    C3:
        speed factor = 0.55
        speed = 27.5 km/h

    C4:
        speed factor = 0.40
        speed = 20.0 km/h

Preserved invariants:

    N1.net.xml unchanged
    network topology unchanged
    lane availability unchanged
    route set unchanged
    bidirectional symmetry preserved

Runtime validation with TraCI confirmed:

    nominal speed before t = 600 s
    expected stressed speed during 600-1800 s
    nominal speed restored after t = 1800 s

Neutral level:

    C0

Primary manipulated dimension:

    Localized operational capacity.


5. Pulse Stress Operator
------------------------

Purpose:

Increase temporal concentration of demand without increasing total demand.

Mechanism:

Vehicles are redistributed from:

    source window = 900-1200 s

into:

    pulse window = 600-900 s

Total demand remains fixed at:

    720 vehicles

Baseline:

    pulse window = 180 vehicles
    source window = 180 vehicles

Levels:

    P0:
        moved = 0
        pulse = 180
        source = 180
        pulse factor = 1.00
        pulse share = 25.00%

    P1:
        moved = 27
        pulse = 207
        source = 153
        pulse factor = 1.15
        pulse share = 28.75%

    P2:
        moved = 54
        pulse = 234
        source = 126
        pulse factor = 1.30
        pulse share = 32.50%

    P3:
        moved = 81
        pulse = 261
        source = 99
        pulse factor = 1.45
        pulse share = 36.25%

    P4:
        moved = 108
        pulse = 288
        source = 72
        pulse factor = 1.60
        pulse share = 40.00%

Preserved invariants:

    total demand = 720
    vehicle IDs
    global route counts
    62 active route groups
    source-window route support

Neutral level:

    P0

Primary manipulated dimension:

    Temporal demand concentration.


6. Neutral baseline states
--------------------------

The neutral GenStress v1 state is defined by:

    D0
    A0
    T0
    C0
    P0

For demand-based operators where applicable, the neutral scenario reproduces OD0.

The global neutral stress vector is therefore:

    s0 = (D0, A0, T0, C0, P0)


7. Validation status
--------------------

The global Phase 7B audit reported:

    D Demand      : PASS
    A Asymmetry   : PASS
    T Turning     : PASS
    C Capacity    : PASS
    P Pulse       : PASS

    STRUCTURAL PHASE 7B PASS : True
    ALL SMOKE TESTS COMPLETE : True

Structural audits include checks for:

    expected level sets
    vehicle counts
    route groups
    departure invariants where applicable
    active route sets
    approach totals
    movement distributions
    directional symmetry
    target lane definitions
    event timing
    capacity restoration
    pulse concentration
    vehicle identity preservation
    source-window support

Operational SUMO smoke validation is complete for all five dimensions.

The regression suite at Phase 7B closure reports:

    112 passed
    0 failed


8. Global audit artifacts
-------------------------

The Phase 7B global audit produces:

    results/genstress_phase7b_global_audit.csv

    results/genstress_phase7b_global_audit.json

These artifacts provide machine-readable evidence of the validated state of all deterministic GenStress v1 operators.


9. Freeze policy
----------------

The semantics of the following operators are frozen at the Phase 7B boundary:

    DemandStressOperator
    AsymmetryStressOperator
    TurningStressOperator
    CapacityStressOperator
    PulseStressOperator

Future phases may compose these operators but should not silently modify:

    level definitions
    severity mappings
    target windows
    target infrastructure
    invariants
    neutral states
    operator semantics

Any semantic modification to these operators requires an explicit version change and a new validation cycle.


10. Version-control freeze
--------------------------

The validated Phase 7B state should be preserved with the annotated Git tag:

    genstress-v1-phase7b

Recommended meaning of the tag:

    GenStress v1 deterministic operators D/A/T/C/P
    structurally and operationally validated.

This tag constitutes the reproducible reference point for subsequent multidimensional GenStress experiments.


Status
------

PHASE 7B FULLY VALIDATED AND FROZEN.

GenStress v1 deterministic operator basis:

    s = (D, A, T, C, P)

is approved for use in subsequent multidimensional scenario composition and experimental phases.




## 2026-12-16 — Global Auditor Hardening and Regression Baseline Update

**Phase:** 7C-4E-1C
**Status:** Accepted in development mode.

### Decision

Strengthen the GenStress-SUMO global integrity auditor and establish a new minimum regression baseline of 302 automated tests.

### Implementation

- H01: Cross-validation of CSV, JSON and XML evidence.
- H02: Clean Git working tree requirement for certification mode.
- H03: Protection against recursive auditor execution.
- H04: Structural and semantic validation of JUnit reports.
- H05: Exact identification of fault-injection test cases.
- H06: Artifact preservation verification, including exceptional execution paths.
- Addition of 41 automated tests for the global auditor.
- SHA-256 verification of 21 mandatory evidence files.
- Increase of the minimum regression baseline from 261 to 302 tests.

### Validation results

| Indicator | Result |
|---|---|
| Global auditor tests | 41/41 PASS |
| Full regression suite | 302/302 PASS |
| Global acceptance criteria | 15/15 PASS |
| Regression failures | 0 |
| Regression errors | 0 |
| Skipped tests | 0 |
| Mandatory evidence files | 21 |
| Evidence hash consistency | PASS |
| Development acceptance | PASS |

### Scientific rationale

The strengthened validation framework improves experimental traceability, software reliability, evidence consistency and reproducibility. It provides additional safeguards against incomplete, inconsistent or modified validation artifacts.

### Certification status

Development acceptance has been completed. Final certification against a clean and unchanged Git working tree remains pending.