:- use_module(library(plunit)).
:- use_module(meta_inducer).
:- use_module(auditor).

:- begin_tests(inducer_fixes).

test(undefined_equilibrium_is_no_information) :-
    assess_equilibrium_shift(undefined, undefined, S), S == no_information.

test(numeric_equilibrium_still_classified) :-
    assess_equilibrium_shift(0.45, 0.45, S), S = stable_equilibrium(_).

test(anchors_never_targets) :-
    once(ingest_telemetry('telemetry_facts.pl')),
    once(extract_grounded_motifs(Ms)),
    forall(member(motif(T, _, _), Ms), \+ auditor:sensory_anchor(T)).

test(one_motif_per_target) :-
    once(ingest_telemetry('telemetry_facts.pl')),
    once(extract_grounded_motifs(Ms)),
    length(Ms, N),
    findall(T, member(motif(T, _, _), Ms), Ts),
    sort(Ts, Unique), length(Unique, N).

test(shortest_path_chosen) :-
    once(ingest_telemetry('telemetry_facts.pl')),
    once(extract_grounded_motifs(Ms)),
    once(member(motif(17, Path, _), Ms)),
    length(Path, 2).          % 17 is reached directly from anchor 0

:- end_tests(inducer_fixes).

:- initialization((run_tests, halt)).
