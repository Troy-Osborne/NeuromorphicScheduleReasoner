 :- use_module(library(plunit)).
:- use_module(library(readutil)).
:- use_module(meta_inducer).
:- use_module(auditor).
:- use_module(morpho_kernel).
:- use_module(transpiler).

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
    length(Ms, N), findall(T, member(motif(T, _, _), Ms), Ts), sort(Ts, Unique), length(Unique, N).

test(shortest_path_chosen) :-
    fixture(F), once(ingest_telemetry(F)), once(extract_grounded_motifs(Ms)),
    once(member(motif(17, Path, _), Ms)), length(Path, 2).

test(onset_telemetry_is_ingested) :-
    tmp_file(tel, Tmp),
    setup_call_cleanup(open(Tmp, write, O),
        (write(O, 'onset_mode(zgate).\nonset_report(7, confirmed, 7.5).\n'), close(O)),
        (catch(close(O), _, true))),
    once(ingest_telemetry(Tmp)),
    auditor:onset_mode(zgate), auditor:onset_report(7, confirmed, 7.5).

test(zgate_confirmation_replaces_only_ols_shape_gate) :-
    retractall(auditor:onset_mode(_)), retractall(auditor:onset_report(_, _, _)),
    assertz(auditor:onset_mode(zgate)), assertz(auditor:onset_report(7, confirmed, 7.5)),
    Stats = traj(0.0, 0.0, 0.0, 8.0, 0.9, 0.3, 0.01),
    passes_4d_epistemic_gate(7, Stats),
    \+ passes_4d_epistemic_gate(8, Stats),
    retractall(auditor:onset_mode(_)), retractall(auditor:onset_report(_, _, _)).

test(emergent_lease_renewal_is_target_scoped) :-
    setup_call_cleanup(
        (assertz(morpho_kernel:blackbox(emergent_motif_7, ports(in([]), out([])),
              guarantees([band_hz(42, 48)]), lifecycle(lease(vitality(0.50), decay(0.05), min_prevalence(0.15))))),
         assertz(meta_inducer:traj_report(8, traj(0,0,0,0,0,0.3,0.1)))),
        (meta_inducer:decay_and_prune_leases,
         morpho_kernel:blackbox(emergent_motif_7, _, _, lifecycle(lease(vitality(V), _, _))),
         assertion(abs(V - 0.45) < 0.00001)),
        (retractall(morpho_kernel:blackbox(emergent_motif_7, _, _, _)),
         retractall(meta_inducer:traj_report(8, _)))).

test(builtin_macro_without_band_activity_decays) :-
    setup_call_cleanup(
        retractall(meta_inducer:active_band_report(_, _, _, _)),
        (meta_inducer:decay_and_prune_leases,
         morpho_kernel:blackbox(bandpass_45hz, _, _, lifecycle(lease(vitality(V), _, _))),
         assertion(V < 0.95)),
        true).

test(axonal_delay_telemetry_is_ingested_and_typed) :-
    tmp_file(tel, Tmp),
    setup_call_cleanup(open(Tmp, write, O),
        (write(O, 'axonal_delay(3, 6).\naxonal_delay(4, 0).\naxonal_delay(bad, x).\naxonal_delay(5, -2).\n'), close(O)),
        (catch(close(O), _, true))),
    once(ingest_telemetry(Tmp)),
    auditor:axonal_delay(3, 6), auditor:axonal_delay(4, 0),
    \+ auditor:axonal_delay(bad, _), \+ auditor:axonal_delay(5, _).

test(axonal_delay_facts_do_not_survive_reingest) :-
    fixture(F), once(ingest_telemetry(F)),
    \+ auditor:axonal_delay(_, _).

test(truncated_telemetry_preserves_previous_snapshot) :-
    rejected_snapshot("sensory_anchor(99).\ncausal_edge(99,\n", syntax_error(_)).

test(nonground_telemetry_preserves_previous_snapshot) :-
    rejected_snapshot("sensory_anchor(99).\ncausal_edge(99, _).\n", instantiation_error).

rejected_snapshot(Text, Error) :-
    fixture(F), once(ingest_telemetry(F)),
    tmp_file(tel, Tmp),
    setup_call_cleanup(
        setup_call_cleanup(open(Tmp, write, Stream), format(Stream, '~s', [Text]), close(Stream)),
        (catch(ingest_telemetry(Tmp), error(Error, _), Rejected = true),
         assertion(Rejected == true),
         findall(Anchor, auditor:sensory_anchor(Anchor), Anchors),
         assertion(Anchors == [0, 1, 2]),
         assertion(auditor:causal_edge(0, 17))),
        delete_file(Tmp)).

test(mdl_gain_negative_for_single_occurrence) :-
    compute_mdl_gain([a,b,c], 1, G), G < 0.

test(mdl_gain_positive_for_repeated_motif) :-
    compute_mdl_gain([a,b,c], 10, G), G > 0.

test(mdl_gain_grows_with_occurrences) :-
    compute_mdl_gain([a,b,c], 2, G2), compute_mdl_gain([a,b,c], 10, G10), G10 > G2.

test(wake_sleep_refuses_without_measured_accuracy) :-
    fixture(F), once(ingest_telemetry(F)),
    once(run_wake_sleep_cycle(0.35, undecided, P)), P == [].

test(measured_accuracy_alone_does_not_promote_single_occurrence) :-
    fixture(F), once(ingest_telemetry(F)),
    once(run_wake_sleep_cycle(0.35, 0.99, P)), P == [].

test(repeated_typed_paths_keep_distinct_instances_and_refuse_unpaired_accuracy) :-
    setup_call_cleanup(
        tmp_file_stream(text, Path, Stream),
        (format(Stream,
            'sensory_anchor(31).~nsensory_anchor(41).~ncausal_edge(31,32).~ncausal_edge(32,33).~ncausal_edge(33,34).~ncausal_edge(41,42).~ncausal_edge(42,43).~ncausal_edge(43,44).~ntraj_report(34,traj(1,1,1,9,1,1,1)).~ntraj_report(44,traj(1,1,1,9,1,1,1)).~n', []),
         close(Stream),
         once(ingest_telemetry(Path)),
         repeated_motif_types([motif_type(Type, Instances, Gain)]),
         assertion(Type == [sensor,delay(unknown),internal,delay(unknown),internal,delay(unknown),target]),
         assertion(Instances = [motif(34,[31,32,33,34],_),motif(44,[41,42,43,44],_)]),
         assertion(Gain =:= 0),
         run_wake_sleep_cycle(0.8, 1.0, Promoted),
         assertion(Promoted == []),
         assertion(\+ morpho_kernel:blackbox(emergent_motif_34, _, _, _))),
        (close(Stream, [force(true)]), delete_file(Path))).

test(transpiler_emits_v25_runtime_defaults) :-
    tmp_file(py, Tmp),
    setup_call_cleanup(
        (compile_to_pytorch(Tmp, lazy_provenance), read_file_to_string(Tmp, Source, [])),
        (sub_string(Source, _, _, _, "'snr_mode': 'input'"),
         sub_string(Source, _, _, _, "'onset_mode': 'zgate'"),
         sub_string(Source, _, _, _, "'input_routing': 'anchors'"),
         sub_string(Source, _, _, _, "'anchor_layout': 'per_clone'")),
        catch(delete_file(Tmp), _, true)).

:- end_tests(inducer).
