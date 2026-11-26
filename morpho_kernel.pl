:- module(morpho_kernel, [
    pack_port/3,
    unpack_port/3,
    is_active_pair/2,
    interact/4,
    rank_active_pairs/4,
    blackbox/4,
    update_lease/4,
    evict_expired_macros/1,
    can_rendezvous/3,
    macro_clone/3,
    verify_invariants/1,
    run_kernel_demo/0
]).

:- use_module(library(lists)).
:- use_module(library(clpfd)).

%% ============================================================================
%% 1. HVM FLAT PORT PACKING & MICRO INTERACTION COMBINATORS
%% ============================================================================

pack_port(NodeID, Slot, Packed) :-
    Slot in 0..2,
    Packed #= (NodeID << 2) \/ Slot.

unpack_port(Packed, NodeID, Slot) :-
    NodeID #= Packed >> 2,
    Slot #= Packed /\ 3.

is_active_pair(NodeA-PortA, NodeB-PortB) :-
    unpack_port(PortA, NodeB, 0),
    unpack_port(PortB, NodeA, 0),
    NodeA #< NodeB.

%% Micro-Combinator Rewrite Rules: interact(NodeA, NodeB, ResultGraph, EnergyOut)

% Rule 1: Annihilation (CON-CON of matching harmonic band) -> Direct wire bridge
interact(node(IdA, con(Band), EA), node(IdB, con(Band), EB),
         [wire(IdA-aux1, IdB-aux1), wire(IdA-aux2, IdB-aux2)],
         energy_out(ETotal)) :-
    ETotal is EA + EB.

% Rule 2: Lazy Polymorphic Fork (DUP-CON with TTL > 0)
interact(node(IdA, dup(TTL), EA), node(IdB, con(Band), EB),
         [node(child(IdB, 1), con(BandLow), EChild),
          node(child(IdB, 2), con(BandHigh), EChild),
          node(child(IdA, 1), dup(TTL1), ERem),
          node(child(IdA, 2), dup(TTL1), ERem)],
         energy_out(ETotal)) :-
    TTL #> 0,
    TTL1 #= TTL - 1,
    BandLow is max(1, Band - 1),
    BandHigh is Band + 1,
    ETotal is EA + EB,
    EChild is ETotal * 0.35,
    ERem is ETotal * 0.15.

% Rule 3: TTL Exhaustion -> DUP degrades safely into ERA
interact(node(IdA, dup(0), EA), node(IdB, con(_), EB),
         [node(IdA, era, ERem), node(child(IdB, 1), era, 0.0), node(child(IdB, 2), era, 0.0)],
         energy_out(ETotal)) :-
    ETotal is EA + EB,
    ERem is ETotal.

% Rule 4: Garbage Collection / Apoptosis (ERA-CON)
interact(node(_, era, EA), node(_, con(_), EB),
         [node(new_era1, era, 0.0), node(new_era2, era, 0.0)],
         energy_out(ETotal)) :-
    ETotal is EA + EB.

%% ============================================================================
%% 2. DUAL-MODE REWRITE SELECTION (LOW-HAMMING EDIT DISTANCE VS. STOCHASTIC)
%% ============================================================================

score_candidate(GammaExplore, pair(IdA, IdB, EditDist, RandU), scored(Score, IdA, IdB)) :-
    AlphaD = 0.5,
    ExploitTerm is exp(-AlphaD * EditDist),
    Score is (1.0 - GammaExplore) * ExploitTerm + GammaExplore * RandU.

rank_active_pairs(GammaExplore, Candidates, _TargetMacro, RankedPairs) :-
    maplist(score_candidate(GammaExplore), Candidates, Scored),
    sort(1, @>=, Scored, RankedPairs).

%% ============================================================================
%% 3. FALSIFIABLE, LEASED MACRO BLACK-BOX CONTRACTS
%% ============================================================================

:- dynamic blackbox/4.

blackbox(bandpass_45hz,
    ports(in([phasor_stream]), out([locked_pulse])),
    guarantees([
        latency_ms(12, 15),
        band_hz(42, 48),
        energy_tick(0.04),
        node_count(6),
        verified_on(freq_burst_suite_v1, tolerance(0.03))
    ]),
    lifecycle(lease(vitality(0.95), decay(0.05), min_prevalence(0.15)))).

blackbox(delay_integrator_50ms,
    ports(in([locked_pulse]), out([state_phasor])),
    guarantees([
        latency_ms(48, 52),
        band_hz(10, 60),
        energy_tick(0.06),
        node_count(8),
        verified_on(temporal_hold_suite_v1, tolerance(0.05))
    ]),
    lifecycle(lease(vitality(0.90), decay(0.05), min_prevalence(0.15)))).

blackbox(grammar_automaton_ac,
    ports(in([state_phasor]), out([symbol_match])),
    guarantees([
        latency_ms(15, 20),
        band_hz(35, 55),
        energy_tick(0.05),
        node_count(10),
        verified_on(symbolic_seq_suite_v1, tolerance(0.02))
    ]),
    lifecycle(lease(vitality(0.92), decay(0.05), min_prevalence(0.15)))).

update_lease(MacroID, ObservedPrevalence, ConfidenceTrend, NewVitality) :-
    retract(blackbox(MacroID, Ports, Guarantees,
            lifecycle(lease(vitality(V0), decay(Dec), min_prevalence(MinP))))),
    (   (ObservedPrevalence >= MinP, ConfidenceTrend >= 0.0)
    ->  Renew = 0.10
    ;   Renew = 0.0
    ),
    V1 is max(0.0, min(1.0, V0 - Dec + Renew)),
    NewVitality = V1,
    assertz(blackbox(MacroID, Ports, Guarantees,
            lifecycle(lease(vitality(V1), decay(Dec), min_prevalence(MinP))))).

evict_expired_macros(EvictedList) :-
    findall(MacroID, (
        blackbox(MacroID, _, _, lifecycle(lease(vitality(V), _, _))),
        V =< 0.001
    ), EvictedList),
    forall(member(M, EvictedList), retractall(blackbox(M, _, _, _))).
	
macro_clone(MacroID, K, clone_manifest(MacroID, K, TotalNodes, TotalEnergy, TestSet, Tol)) :-
    K #> 0,
    blackbox(MacroID, _, guarantees(Guarantees), lifecycle(lease(vitality(V), _, _))),
    V > 0.20,
    member(node_count(N), Guarantees),
    member(energy_tick(E), Guarantees),
    member(verified_on(TestSet, tolerance(Tol)), Guarantees),
    TotalNodes #= K * N,
    TotalEnergy is K * E.

can_rendezvous(MacroAlpha, MacroBeta, bridge_spec(LatTotal, OverlapLow, OverlapHigh)) :-
    blackbox(MacroAlpha, _, guarantees(GAlpha), lifecycle(lease(vitality(VA), _, _))),
    blackbox(MacroBeta, _, guarantees(GBeta), lifecycle(lease(vitality(VB), _, _))),
    VA > 0.20,
    VB > 0.20,
    member(band_hz(ALow, AHigh), GAlpha),
    member(band_hz(BLow, BHigh), GBeta),
    member(latency_ms(_, ALatMax), GAlpha),
    member(latency_ms(_, BLatMax), GBeta),
    OverlapLow #= max(ALow, BLow),
    OverlapHigh #= min(AHigh, BHigh),
    OverlapLow #=< OverlapHigh,
    LatTotal #= ALatMax + BLatMax,
    LatTotal #=< 100.


%% ============================================================================
%% 4. SYMBOLIC INVARIANT VERIFIER
%% ============================================================================

verify_invariants(ok) :-
    pack_port(1, 0, P1), pack_port(2, 0, P2),
    is_active_pair(1-P2, 2-P1),
    \+ is_active_pair(2-P1, 1-P2),
    interact(node(1, dup(3), 1.0), node(2, con(5), 1.0), Children, energy_out(ETotal)),
    findall(E, member(node(_, _, E), Children), ChildEnergies),
    sum_list(ChildEnergies, SumChild),
    abs(ETotal - SumChild) < 1e-6,
    interact(node(1, dup(0), 0.5), node(2, con(5), 0.5), TermNodes, _),
    forall(member(node(_, Caste, _), TermNodes), Caste == era).

run_kernel_demo :-
    verify_invariants(ok),
    writeln("[PASS] V2.5 Symbolic Invariants Verified."),
    can_rendezvous(bandpass_45hz, grammar_automaton_ac, Bridge),
    format("[PASS] Pre-Rendezvous Proof: ~w~n", [Bridge]),
    rank_active_pairs(0.2, [pair(1,2,4.0,0.9), pair(3,4,0.5,0.2)], bandpass_45hz, Ranked),
    format("[PASS] Low-Hamming Ranked Active Pairs: ~w~n", [Ranked]).
