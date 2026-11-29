:- module(check_boolean_composites, [verify_library/1]).
:- use_module(capability_registry).
:- use_module(library(http/json)).
:- use_module(library(apply)).
:- use_module(library(lists)).

% Re-evaluate each Python artifact row using the independent Prolog evaluator.
verify_library(Path) :-
    setup_call_cleanup(open(Path, read, Stream, [encoding(utf8)]),
        json_read_dict(Stream, Artifact, [value_string_as(atom)]), close(Stream)),
    Artifact.schema == 'nsr.boolean_composites/1',
    Artifact.physical_status == unknown,
    Artifact.component_checks = [_|_], Artifact.substitutions = [_,_,_],
    maplist(verify_component, Artifact.component_checks),
    maplist(verify_case, Artifact.substitutions),
    findall(N, (member(R, Artifact.substitutions), length(R.mismatch_indices, N)), [0,0,16]).

verify_component(Report) :-
    Report.prediction_matches == true,
    verify_case(Report).

verify_case(Report) :-
    C = Report.request,
    C.schema == 'nsr.composite_contract/1',
    maplist(registry_entry, C.registry, Registry),
    maplist(component_instance, C.nodes, Nodes),
    wire(C.output, Output),
    predict_composite(Registry, Nodes, Output, Observed, symbolic_exact),
    Observed == Report.observed_table,
    length(C.expected_table, 16),
    findall(I, (nth0(I, Observed, V), nth0(I, C.expected_table, E), V \== E), Mismatches),
    Mismatches == Report.mismatch_indices,
    (Mismatches == [] -> Report.prediction_matches == true ; Report.prediction_matches == false).

registry_entry(D, entry(D.key, D.arity, D.table)).
component_instance(D, instance(D.id, D.key, Args)) :- maplist(wire, D.args, Args).
wire(D, W) :-
    dict_pairs(D, _, [K-V]),
    ( K == input -> W = input(V)
    ; K == out -> W = out(V)
    ; K == const -> W = const(V)
    ).
