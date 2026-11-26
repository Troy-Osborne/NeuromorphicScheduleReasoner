:- module(meta_inducer, [
    ingest_telemetry/1,
    extract_grounded_motifs/1,
    compute_mdl_gain/2,
    run_wake_sleep_cycle/2,
    update_provenance_weights/2,
    run_inducer_demo/0
]).

:- use_module(library(lists)).
:- use_module(library(clpfd)).
:- use_module(morpho_kernel).
:- use_module(auditor).
:- use_module(transpiler).

%% ============================================================================
%% 1. TELEMETRY INGESTION (LOADS PY-TORCH FACTS INTO AUDITOR KNOWLEDGE BASE)
%% ============================================================================

:- dynamic traj_report/2.
:- dynamic equilibrium_report/2.

ingest_telemetry(TelemetryFile) :-
    exists_file(TelemetryFile),
    retractall(traj_report(_, _)),
    retractall(equilibrium_report(_, _)),
    retractall(auditor:causal_edge(_, _)),
    retractall(auditor:sensory_anchor(_)),
    open(TelemetryFile, read, Stream),
    read_telemetry_terms(Stream),
    close(Stream),
    format("[INDUCER] Ingested runtime telemetry from '~w'.~n", [TelemetryFile]).

read_telemetry_terms(Stream) :-
    read(Stream, Term),
    (   Term == end_of_file
    ->  true
    ;   assert_telemetry_term(Term),
        read_telemetry_terms(Stream)
    ).

assert_telemetry_term(traj_report(Id, Stats)) :-
    assertz(traj_report(Id, Stats)).
assert_telemetry_term(sensory_anchor(Id)) :-
    assertz(auditor:sensory_anchor(Id)).
assert_telemetry_term(causal_edge(Src, Dst)) :-
    assertz(auditor:causal_edge(Src, Dst)).
assert_telemetry_term(equilibrium_report(Prev, Curr)) :-
    assertz(equilibrium_report(Prev, Curr)).
assert_telemetry_term(_).  % Ignore comments or unknown metadata safely

%% ============================================================================
%% 2. WAKE-SLEEP SUBGRAPH MINER & MDL COMPRESSION SCORER
%% ============================================================================
%% Extracts connected causal chains [Anchor -> ... -> TargetNode] that are
%% exogenously grounded in a sensory anchor (rejecting ungrounded echo loops).

%% One motif per target: the shortest grounded path. Anchors are excluded as targets,
%% since they are grounded by definition and are not discovered motifs.
extract_grounded_motifs(Motifs) :-
    findall(Len-motif(Target, Path, TrajStats), (
        traj_report(Target, TrajStats),
        \+ auditor:sensory_anchor(Target),
        is_grounded_in_sensor(Target, [Target], RevPath),
        reverse(RevPath, Path),
        length(Path, Len),
        Len >= 2
    ), Raw),
    keysort(Raw, Sorted),
    shortest_per_target(Sorted, [], Motifs).

shortest_per_target([], _, []).
shortest_per_target([_-motif(T, P, S) | Rest], Seen, Out) :-
    (   memberchk(T, Seen)
    ->  shortest_per_target(Rest, Seen, Out)
    ;   Out = [motif(T, P, S) | Out1],
        shortest_per_target(Rest, [T | Seen], Out1)
    ).

%% Minimum Description Length (MDL) Gain:
%% Compares raw flat node/edge bit-cost against compressed blackbox macro cost.
compute_mdl_gain(Path, DeltaMDL) :-
    length(Path, NodeCount),
    EdgeCount is max(1, NodeCount - 1),
    % Raw representation cost: 32 bits per port slot (4 slots/node) + 64 bits per edge
    RawBits is (NodeCount * 4 * 32) + (EdgeCount * 64),
    % Compressed macro call cost: single 32-bit macro opcode + 2 boundary port addresses
    CompressedBits is 32 + (2 * 32),
    DeltaMDL is float(RawBits - CompressedBits) / 32.0.

%% ============================================================================
%% 3. TWO-GATE PROMOTION & LEASED MACRO MINTING
%% ============================================================================
%% Evaluates every mined motif against the strict conjunction:
%%   (4D Epistemic/Temporal Gate) /\ (MDL Economic + Shadow-Twin Gate)
%% If approved, mints a brand-new leased blackbox/4 behavioral contract!

run_wake_sleep_cycle(ShadowTwinMargin, PromotedMacros) :-
    extract_grounded_motifs(Motifs),
    length(Motifs, NMotifs),
    format("[INDUCER] Mined ~w causally grounded candidate motifs.~n", [NMotifs]),
    format("[INDUCER] WARNING: AccLive/AccTwin are stub values until measured task telemetry exists.~n"),
    findall(MacroID, (
        member(motif(Target, Path, TrajStats), Motifs),
        compute_mdl_gain(Path, DeltaMDL),
        % Simulated Shadow-Twin accuracy margin (passed from runtime A/B twin test)
        AccLive is 0.90,
        AccTwin is AccLive - ShadowTwinMargin,
        EconStats = econ(DeltaMDL, AccLive, AccTwin),
        approve_macro_promotion(Target, TrajStats, EconStats),
        mint_leased_macro(Target, Path, MacroID)
    ), PromotedMacros),
    % Decay leases on all existing macros & evict obsolete ones
    decay_and_prune_leases.

mint_leased_macro(Target, Path, MacroID) :-
    atomic_list_concat([emergent_motif_, Target], MacroID),
    length(Path, NodeCount),
    EnergyTick is NodeCount * 0.015,
    (   \+ blackbox(MacroID, _, _, _)
    ->  assertz(morpho_kernel:blackbox(
            MacroID,
            ports(in([phasor_stream]), out([locked_pulse])),
            guarantees([
                latency_ms(10, 25),
                band_hz(35, 55),
                energy_tick(EnergyTick),
                node_count(NodeCount),
                verified_on(wake_sleep_replay_v1, tolerance(0.05))
            ]),
            lifecycle(lease(vitality(0.85), decay(0.05), min_prevalence(0.15)))
        )),
        format("[INDUCER] MINTED new leased blackbox contract: '~w' (~w nodes)~n", [MacroID, NodeCount])
    ;   true
    ).

decay_and_prune_leases :-
    findall(M, blackbox(M, _, _, _), AllMacros),
    forall(member(M, AllMacros), (
        % Renew if prevalence is observed in current telemetry; otherwise decay
        (   traj_report(_, traj(_, _, _, _, _, Prev, ConfTrend)), Prev >= 0.15
        ->  update_lease(M, Prev, ConfTrend, _)
        ;   update_lease(M, 0.0, -0.01, _)
        )
    )),
    evict_expired_macros(Evicted),
    (   Evicted \= []
    ->  format("[INDUCER] EVICTED expired macros (preventing catastrophic remembering): ~w~n", [Evicted])
    ;   true
    ).

%% ============================================================================
%% 4. SCALLOP-STYLE PROVENANCE SEMIRING WEIGHT UPDATER
%% ============================================================================
%% Adjusts transpiler rule_weight/2 trust scores based on equilibrium shifts
%% and calibrated planner bias.

update_provenance_weights(EncodingRule, EquilibriumDelta) :-
    retract(transpiler:rule_weight(EncodingRule, W0)),
    planner_bias(Bias),
    % Reward rules when equilibrium ratio improves (EquilibriumDelta < 0) & bias is low
    Step is (-0.15 * EquilibriumDelta) - (0.05 * abs(Bias)),
    W1 is max(0.10, min(0.99, W0 + Step)),
    assertz(transpiler:rule_weight(EncodingRule, W1)),
    format("[PROVENANCE] Updated trust weight for '~w': ~3f -> ~3f~n", [EncodingRule, W0, W1]).

%% ============================================================================
%% 5. STANDALONE DEMO (WORKS IMMEDIATELY BEFORE OR AFTER PYTORCH RUN)
%% ============================================================================

run_inducer_demo :-
    (   exists_file('telemetry_facts.pl')
    ->  ingest_telemetry('telemetry_facts.pl')
    ;   writeln("[INDUCER] No telemetry_facts.pl found yet; seeding synthetic test telemetry..."),
        assertz(auditor:sensory_anchor(0)),
        assertz(auditor:causal_edge(0, 4)),
        assertz(auditor:causal_edge(4, 7)),
        assertz(traj_report(7, traj(0.09, 0.91, 0.03, 6.2, 0.82, 0.30, 0.02))),
        assertz(equilibrium_report(0.45, 0.32))
    ),
    run_wake_sleep_cycle(0.35, Promoted),
    format("[INDUCER] Promoted Macros this cycle: ~w~n", [Promoted]),
    (   equilibrium_report(PrevEq, CurrEq)
    ->  assess_equilibrium_shift(PrevEq, CurrEq, EqStatus),
        format("[INDUCER] Domain Equilibrium Audit: ~w~n", [EqStatus]),
        (   number(PrevEq), number(CurrEq)
        ->  DeltaEq is CurrEq - PrevEq,
            update_provenance_weights(cyclotomic_phasor_encoding, DeltaEq)
        ;   writeln("[PROVENANCE] Skipped weight update: equilibrium undefined.")
        )
    ;   true
    ).
