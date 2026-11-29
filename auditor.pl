 :- module(auditor, [
     passes_4d_epistemic_gate/1,
     passes_4d_epistemic_gate/2,
     passes_economic_gate/1,
     approve_macro_promotion/3,
     is_grounded_in_sensor/3,
     record_payoff_event/4,
     planner_bias/1,
     assess_equilibrium_shift/3,
     run_auditor_demo/0
 ]).

:- use_module(library(lists)).
:- use_module(morpho_kernel).

%% Telemetry facts are populated by meta_inducer:ingest_telemetry/1.
:- dynamic onset_mode/1.
:- dynamic onset_report/3.
:- dynamic causal_edge/2.
:- dynamic sensory_anchor/1.
:- dynamic axonal_delay/2.   % Node (source axon), delay in ms; telemetry only, not yet gating.
:- dynamic payoff_ledger/4.
:- dynamic planner_bias/1.

%% TrajectoryStats = traj(SlopeBeta1, LinearityR2, AccelDDot, HarmonicSNR,
%%                        SensoryPLV, Prevalence, ConfTrend)
%% For OLS (or absent onset telemetry), retain the original shape gate.
passes_4d_epistemic_gate(traj(Beta1, R2, Accel, SNR, SensoryPLV, Prev, ConfTrend)) :-
    Beta1 > 0.01,
    R2 > 0.80,
    Accel > 0.0,
    SNR > 3.0,
    SensoryPLV > 0.65,
    Prev > 0.15,
    ConfTrend >= 0.0.

%% Node-aware gate: zgate/cusum confirmation replaces only the OLS shape
%% conjunct; independent SNR, sensory grounding, prevalence, and confidence
%% requirements remain mandatory.
passes_4d_epistemic_gate(Target,
        traj(_, _, _, SNR, SensoryPLV, Prev, ConfTrend)) :-
    onset_mode(Mode),
    memberchk(Mode, [zgate, cusum]), !,
    onset_report(Target, confirmed, _),
    SNR > 3.0,
    SensoryPLV > 0.65,
    Prev > 0.15,
    ConfTrend >= 0.0.
passes_4d_epistemic_gate(_, Stats) :-
    passes_4d_epistemic_gate(Stats).

passes_economic_gate(econ(DeltaMDL, AccLive, AccTwin)) :-
    DeltaMDL > 0.0,
    Margin is AccLive - AccTwin,
    Margin > 0.15.

approve_macro_promotion(MotifID, TrajStats, EconStats) :-
    passes_4d_epistemic_gate(MotifID, TrajStats),
    passes_economic_gate(EconStats),
    format("[AUDITOR] Motif '~w': Passed 4D Epistemic Gate /\\ MDL+Twin Gate.~n", [MotifID]).

%% The telemetry edges record structural connectivity. Validate the path
%% separately from any claim that cutting an edge changes an outcome.
is_grounded_in_sensor(Node, Visited, [Node, Anchor]) :-
    causal_edge(Anchor, Node),
    sensory_anchor(Anchor),
    \+ member(Anchor, Visited).

is_grounded_in_sensor(Node, Visited, [Node | RestPath]) :-
    causal_edge(Prev, Node),
    \+ member(Prev, Visited),
    is_grounded_in_sensor(Prev, [Prev | Visited], RestPath).

planner_bias(0.0).

record_payoff_event(EventID, Predicted, Deficit, Realized) :-
    assertz(payoff_ledger(EventID, Predicted, Deficit, Realized)),
    retract(planner_bias(OldBias)),
    Error is Predicted - Realized,
    Mu = 0.25,
    NewBias is (1.0 - Mu) * OldBias + Mu * Error,
    assertz(planner_bias(NewBias)).

assess_equilibrium_shift(Prev, Curr, no_information) :-
    \+ (number(Prev), number(Curr)), !.
assess_equilibrium_shift(PrevEqRatio, CurrEqRatio, Status) :-
    Delta is CurrEqRatio - PrevEqRatio,
    AbsDelta is abs(Delta),
    (   AbsDelta < 0.02
    ->  Status = stable_equilibrium(CurrEqRatio)
    ;   Delta > 0.0
    ->  Status = efficiency_degrading_phase_shift(Delta)
    ;   Status = efficiency_improving_compression(Delta)
    ).

run_auditor_demo :-
    Traj = traj(0.08, 0.89, 0.02, 5.4, 0.78, 0.25, 0.03),
    Econ = econ(14.5, 0.91, 0.42),
    approve_macro_promotion(emergent_delay_filter, Traj, Econ),
    retractall(causal_edge(_, _)), retractall(sensory_anchor(_)),
    assertz(sensory_anchor(port_in_0)),
    assertz(causal_edge(port_in_0, node_4)),
    assertz(causal_edge(node_4, node_9)),
    assertz(causal_edge(node_12, node_13)),
    assertz(causal_edge(node_13, node_12)),
    is_grounded_in_sensor(node_9, [node_9], Path),
    format("[AUDITOR] Grounded Justification Path for node_9: ~w~n", [Path]),
    (   \+ is_grounded_in_sensor(node_13, [node_13], _)
    ->  writeln("[AUDITOR] Rejected node_13: Un-grounded endogenous simulacrum detected.")
    ),
    record_payoff_event(rendezvous_01, 1.20, 0.30, 0.80),
    planner_bias(Bias),
    format("[AUDITOR] Calibrated Planner Optimism Bias: ~3f~n", [Bias]),
    assess_equilibrium_shift(0.45, 0.31, EqStatus),
    format("[AUDITOR] Equilibrium Status: ~w~n", [EqStatus]).
