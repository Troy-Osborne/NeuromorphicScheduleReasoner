:- module(auditor, [
    passes_4d_epistemic_gate/1,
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

%% ============================================================================
%% 1. TWO-GATE PROMOTION CONJUNCTION (4D EPISTEMIC GATE /\ MDL ECONOMIC GATE)
%% ============================================================================
%% TrajectoryStats = traj(SlopeBeta1, LinearityR2, AccelDDot, HarmonicSNR, SensoryPLV, Prevalence, ConfTrend)
%% EconomicStats   = econ(DeltaMDL, AccLive, AccScrambledTwin)

passes_4d_epistemic_gate(traj(Beta1, R2, Accel, SNR, SensoryPLV, Prev, ConfTrend)) :-
    Beta1 > 0.01,          % Positive subthreshold error ramp
    R2 > 0.80,             % Monotonic trajectory (rejects jagged random walks)
    Accel > 0.0,           % Positive error acceleration
    SNR > 3.0,             % Structured in-band harmonic power vs. broadband noise
    SensoryPLV > 0.65,     % Exogenously phase-locked to sensory anchor ports
    Prev > 0.15,           % Sustained temporal prevalence
    ConfTrend >= 0.0.      % Non-negative confidence trajectory

passes_economic_gate(econ(DeltaMDL, AccLive, AccTwin)) :-
    DeltaMDL > 0.0,                        % Net Minimum Description Length compression
    Margin is AccLive - AccTwin,
    Margin > 0.15.                         % Shadow-Twin ablation superiority (anti-simulacrum)

%% Strict Conjunction Rule: BOTH gates must pass simultaneously
approve_macro_promotion(MotifID, TrajStats, EconStats) :-
    passes_4d_epistemic_gate(TrajStats),
    passes_economic_gate(EconStats),
    format("[AUDITOR] PROMOTED Motif '~w': Passed 4D Epistemic Gate /\\ MDL+Twin Gate.~n", [MotifID]).

%% ============================================================================
%% 2. CAUSAL LINE OF JUSTIFICATION (ANTI-ECHO-CHAMBER PROOF TREE)
%% ============================================================================
%% Verifies that a sub-network's causal chain terminates at an immutable sensory anchor
%% rather than a closed endogenous loop.

:- dynamic causal_edge/2.
:- dynamic sensory_anchor/1.

is_grounded_in_sensor(Node, Visited, [Node, Anchor]) :-
    causal_edge(Anchor, Node),
    sensory_anchor(Anchor),
    \+ member(Anchor, Visited).

is_grounded_in_sensor(Node, Visited, [Node | RestPath]) :-
    causal_edge(Prev, Node),
    \+ member(Prev, Visited),
    is_grounded_in_sensor(Prev, [Prev | Visited], RestPath).

%% ============================================================================
%% 3. PAYOFF-DEFICIT CALIBRATION LEDGER (EXPERIMENTER / PLANNER BIAS)
%% ============================================================================

:- dynamic payoff_ledger/4.   % payoff_ledger(EventID, PredictedPayoff, Deficit, RealizedPayoff)
:- dynamic planner_bias/1.    % Running bias estimate: mean(Predicted - Realized)

planner_bias(0.0).

record_payoff_event(EventID, Predicted, Deficit, Realized) :-
    assertz(payoff_ledger(EventID, Predicted, Deficit, Realized)),
    retract(planner_bias(OldBias)),
    Error is Predicted - Realized,
    Mu = 0.25,
    NewBias is (1.0 - Mu) * OldBias + Mu * Error,
    assertz(planner_bias(NewBias)).

%% ============================================================================
%% 4. DOMAIN-RELATIVE EQUILIBRIUM TRACKING
%% ============================================================================
%% Tracks d/dt(EnergyPerSolvedPattern / EffectiveExpressivityRank)

%% Undefined ratios (written as the atom 'undefined' by the substrate when no
%% patterns have been solved) carry no information. They must never be read as stable.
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
    % 1. Test Two-Gate Promotion
    Traj = traj(0.08, 0.89, 0.02, 5.4, 0.78, 0.25, 0.03),
    Econ = econ(14.5, 0.91, 0.42),
    approve_macro_promotion(emergent_delay_filter, Traj, Econ),
    % 2. Test Causal Grounding vs. Simulacrum Loop
    retractall(causal_edge(_, _)), retractall(sensory_anchor(_)),
    assertz(sensory_anchor(port_in_0)),
    assertz(causal_edge(port_in_0, node_4)),
    assertz(causal_edge(node_4, node_9)),
    assertz(causal_edge(node_12, node_13)),
    assertz(causal_edge(node_13, node_12)),  % Endogenous echo loop!
    is_grounded_in_sensor(node_9, [node_9], Path),
    format("[AUDITOR] Grounded Justification Path for node_9: ~w~n", [Path]),
    (   \+ is_grounded_in_sensor(node_13, [node_13], _)
    ->  writeln("[AUDITOR] Rejected node_13: Un-grounded endogenous simulacrum detected.")
    ),
    % 3. Test Payoff-Deficit Calibration & Equilibrium Shift
    record_payoff_event(rendezvous_01, 1.20, 0.30, 0.80),
    planner_bias(Bias),
    format("[AUDITOR] Calibrated Planner Optimism Bias: ~3f~n", [Bias]),
    assess_equilibrium_shift(0.45, 0.31, EqStatus),
    format("[AUDITOR] Equilibrium Status: ~w~n", [EqStatus]).
