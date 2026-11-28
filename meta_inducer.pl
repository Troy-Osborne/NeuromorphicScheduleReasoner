 :- module(meta_inducer, [
     ingest_telemetry/1,
     extract_grounded_motifs/1,
     compute_mdl_gain/3,
     run_wake_sleep_cycle/3,
     update_provenance_weights/2,
     run_inducer_demo/0
 ]).

:- use_module(library(lists)).
:- use_module(library(error)).
:- use_module(library(clpfd)).
:- use_module(morpho_kernel).
:- use_module(auditor).
:- use_module(transpiler).

:- dynamic traj_report/2.
:- dynamic equilibrium_report/2.
:- dynamic active_band_report/4. % Target, observed Hz, prevalence, confidence trend

ingest_telemetry(TelemetryFile) :-
    exists_file(TelemetryFile),
    with_mutex(meta_inducer_telemetry_ingest, transaction(replace_telemetry(TelemetryFile))),
    format("[INDUCER] Ingested runtime telemetry from '~w'.~n", [TelemetryFile]).

% Commit the new snapshot only after the entire file has been read.
replace_telemetry(TelemetryFile) :-
    retractall(traj_report(_, _)),
    retractall(equilibrium_report(_, _)),
    retractall(active_band_report(_, _, _, _)),
    retractall(auditor:onset_mode(_)),
    retractall(auditor:onset_report(_, _, _)),
    retractall(auditor:causal_edge(_, _)),
    retractall(auditor:sensory_anchor(_)),
    retractall(auditor:axonal_delay(_, _)),
    setup_call_cleanup(open(TelemetryFile, read, Stream), read_telemetry_terms(Stream), close(Stream)).

read_telemetry_terms(Stream) :-
    read(Stream, Term),
    (   Term == end_of_file
    ->  true
    ;   must_be(ground, Term),
        assert_telemetry_term(Term),
        read_telemetry_terms(Stream)
    ).

assert_telemetry_term(traj_report(Id, Stats)) :- assertz(traj_report(Id, Stats)).
assert_telemetry_term(sensory_anchor(Id)) :- assertz(auditor:sensory_anchor(Id)).
assert_telemetry_term(causal_edge(Src, Dst)) :- assertz(auditor:causal_edge(Src, Dst)).
assert_telemetry_term(equilibrium_report(Prev, Curr)) :- assertz(equilibrium_report(Prev, Curr)).
assert_telemetry_term(onset_mode(Mode)) :-
    memberchk(Mode, [ols, zgate, cusum]), assertz(auditor:onset_mode(Mode)).
assert_telemetry_term(onset_report(Target, Status, Z)) :-
    memberchk(Status, [confirmed, onset, none]), number(Z),
    assertz(auditor:onset_report(Target, Status, Z)).
assert_telemetry_term(axonal_delay(Node, Ms)) :-
    integer(Node), integer(Ms), Ms >= 0,
    assertz(auditor:axonal_delay(Node, Ms)).
assert_telemetry_term(active_band_report(Target, Hz, Prev, Trend)) :-
    number(Hz), number(Prev), number(Trend),
    assertz(active_band_report(Target, Hz, Prev, Trend)).
assert_telemetry_term(_).

%% One motif per target: shortest grounded path; sensory anchors are not targets.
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

%% Description-length gain of replacing a path by a shared macro, in bits (standard macro-compression criterion).
%% Raw cost: every occurrence spells out the path. Macro cost: the path body is stored once, and each occurrence
%% stores a reference. Gain is positive only when the motif repeats: a single occurrence costs the reference bits
%% and gains nothing. Replaces the earlier length-only score, which was positive for every path.
symbol_bits(3).      % 8 symbols (phase/caste states)
macro_ref_bits(6).   % library of up to 64 macros

compute_mdl_gain(Path, Occurrences, GainBits) :-
    must_be(list, Path),
    must_be(positive_integer, Occurrences),
    length(Path, N),
    symbol_bits(S),
    macro_ref_bits(R),
    Raw is Occurrences * N * S,
    Encoded is N * S + Occurrences * R,
    GainBits is float(Raw - Encoded).

%% Occurrence count proxy: the number of extracted motifs sharing this path (across targets).
occurrences_of(Path, Motifs, Count) :-
    findall(x, member(motif(_, Path, _), Motifs), Xs),
    length(Xs, Count0),
    Count is max(1, Count0).

%% The promotion decision needs a MEASURED live accuracy. Without one (any non-number, e.g. undecided) nothing is
%% promoted. There is no default accuracy.
run_wake_sleep_cycle(ShadowTwinMargin, MeasuredAccLive, PromotedMacros) :-
    extract_grounded_motifs(Motifs),
    length(Motifs, NMotifs),
    format("[INDUCER] Mined ~w causally grounded candidate motifs.~n", [NMotifs]),
    (   number(MeasuredAccLive)
    ->  AccLive = MeasuredAccLive,
        AccTwin is AccLive - ShadowTwinMargin,
        findall(MacroID, (
            member(motif(Target, Path, TrajStats), Motifs),
            occurrences_of(Path, Motifs, Occ),
            compute_mdl_gain(Path, Occ, DeltaMDL),
            EconStats = econ(DeltaMDL, AccLive, AccTwin),
            approve_macro_promotion(Target, TrajStats, EconStats),
            mint_leased_macro(Target, Path, MacroID)
        ), PromotedMacros)
    ;   format("[INDUCER] UNDECIDED: no measured live accuracy supplied; no macros promoted.~n"),
        PromotedMacros = []
    ),
    decay_and_prune_leases.

mint_leased_macro(Target, Path, MacroID) :-
    atomic_list_concat([emergent_motif_, Target], MacroID),
    length(Path, NodeCount),
    EnergyTick is NodeCount * 0.015,
    (   \+ blackbox(MacroID, _, _, _)
    ->  assertz(morpho_kernel:blackbox(
            MacroID,
            ports(in([phasor_stream]), out([locked_pulse])),
            guarantees([latency_ms(10, 25), band_hz(35, 55), energy_tick(EnergyTick),
                        node_count(NodeCount), verified_on(wake_sleep_replay_v1, tolerance(0.05))]),
            lifecycle(lease(vitality(0.85), decay(0.05), min_prevalence(0.15))))),
        format("[INDUCER] MINTED new leased blackbox contract: '~w' (~w nodes)~n", [MacroID, NodeCount])
    ;   true
    ).

%% Renewal evidence is contract-scoped. Emergent motifs use only their own
%% target's trajectory. Built-ins require an explicit observed frequency report
%% within their declared band; no such evidence means decay, never global renewal.
lease_renewal_evidence(MacroID, Prev, Trend) :-
    atom(MacroID),
    atom_concat(emergent_motif_, TargetAtom, MacroID),
    atom_number(TargetAtom, Target),
    traj_report(Target, traj(_, _, _, _, _, Prev, Trend)),
    Prev >= 0.15, !.
lease_renewal_evidence(MacroID, Prev, Trend) :-
    atom(MacroID),
    \+ atom_concat(emergent_motif_, _, MacroID),
    blackbox(MacroID, _, guarantees(Guarantees), _),
    member(band_hz(Low, High), Guarantees),
    active_band_report(_, Hz, Prev, Trend),
    Hz >= Low, Hz =< High,
    Prev >= 0.15, !.

 decay_and_prune_leases :-
    findall(M, blackbox(M, _, _, _), AllMacros),
    forall(member(M, AllMacros), (
        (   lease_renewal_evidence(M, Prev, Trend)
        ->  update_lease(M, Prev, Trend, _)
        ;   update_lease(M, 0.0, -0.01, _)
        )
    )),
    evict_expired_macros(Evicted),
    (   Evicted \= []
    ->  format("[INDUCER] EVICTED expired macros (preventing catastrophic remembering): ~w~n", [Evicted])
    ;   true
    ).

update_provenance_weights(EncodingRule, EquilibriumDelta) :-
    retract(transpiler:rule_weight(EncodingRule, W0)),
    planner_bias(Bias),
    Step is (-0.15 * EquilibriumDelta) - (0.05 * abs(Bias)),
    W1 is max(0.10, min(0.99, W0 + Step)),
    assertz(transpiler:rule_weight(EncodingRule, W1)),
    format("[PROVENANCE] Updated trust weight for '~w': ~3f -> ~3f~n", [EncodingRule, W0, W1]).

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
    run_wake_sleep_cycle(0.35, undecided, Promoted),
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
