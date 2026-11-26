:- use_module(library(plunit)).
:- use_module(library(readutil)).
:- use_module(meta_inducer).
:- use_module(auditor).

% Tests read a FROZEN fixture, never the live telemetry_facts.pl that the smoke test overwrites.
fixture('telemetry_fixture.pl').

:- begin_tests(inducer).

test(undefined_equilibrium_is_no_information) :-
    assess_equilibrium_shift(undefined, undefined, S), S == no_information.

test(numeric_equilibrium_still_classified) :-
    assess_equilibrium_shift(0.45, 0.45, S), S = stable_equilibrium(_).

test(anchors_never_targets) :-
    fixture(F), once(ingest_telemetry(F)), once(extract_grounded_motifs(Ms)),
    forall(member(motif(T, _, _), Ms), \+ auditor:sensory_anchor(T)).

test(one_motif_per_target) :-
    fixture(F), once(ingest_telemetry(F)), once(extract_grounded_motifs(Ms)),
    length(Ms, N),
    findall(T, member(motif(T, _, _), Ms), Ts), sort(Ts, Unique), length(Unique, N).

test(shortest_path_chosen) :-
    fixture(F), once(ingest_telemetry(F)), once(extract_grounded_motifs(Ms)),
    once(member(motif(17, Path, _), Ms)),
    length(Path, 2).          % 17 is reached directly from anchor 0 in the fixture

test(unknown_onset_terms_are_ignored) :-
    fixture(F), once(ingest_telemetry(F)),
    aggregate_all(count, meta_inducer:traj_report(_, _), N0),
    tmp_file(tel, Tmp), read_file_to_string(F, S, []),
    string_concat(S, "onset_mode(zgate).\nonset_report(3, confirmed, 7.5).\n", S2),
    setup_call_cleanup(open(Tmp, write, O), write(O, S2), close(O)),
    once(ingest_telemetry(Tmp)),
    aggregate_all(count, meta_inducer:traj_report(_, _), N1),
    N0 == N1.

:- end_tests(inducer).
