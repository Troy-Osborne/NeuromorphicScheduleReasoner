:- module(functional_discovery, [
    hypothesis/2, consistent_hypotheses/2, next_experiment/3,
    classify_rows/2, read_pilot/2, report_pilot/1
]).
:- use_module(library(lists)).
:- use_module(library(http/json)).
:- use_module(library(error)).
:- use_module(library(process)).

% Boolean interface, row order 00,01,10,11. No assumption about internals.
bit(0).
bit(1).
input(A,B) :- bit(A), bit(B).
hypothesis(table(Y00,Y01,Y10,Y11), [Y00,Y01,Y10,Y11]) :-
    bit(Y00), bit(Y01), bit(Y10), bit(Y11).

prediction(Table,A,B,Y) :-
    hypothesis(Table, Values),
    Index is 2*A+B,
    nth0(Index, Values,Y).

valid_row(row(A,B,Y)) :- integer(A), integer(B), integer(Y),
    bit(A), bit(B), bit(Y).
validate_rows(Rows) :-
    must_be(list, Rows),
    ( maplist(valid_row, Rows) -> true ; domain_error(boolean_rows, Rows) ).

consistent_hypotheses(Rows, Candidates) :-
    validate_rows(Rows),
    findall(H, (hypothesis(H,_),
        forall(member(row(A,B,Y),Rows), prediction(H,A,B,Y))), Candidates).

% Maximum balance of the partition, equivalent to maximum entropy for
% deterministic binary observations with uniform hypothesis priors.
% Ties are deterministic. No claim that priors are learned.
next_experiment(Rows, Input, Partition) :-
    consistent_hypotheses(Rows, Candidates),
    length(Candidates,N), N > 1,
    findall(key(NegScore,A,B)-test(A,B,Z,O),
        (input(A,B), \+ member(row(A,B,_),Rows),
         include(predicts(A,B,0),Candidates,Zeros),
         length(Zeros,Z), O is N-Z, Z>0, O>0,
         NegScore is -min(Z,O)), Ranked),
    keysort(Ranked, [_-test(A,B,Z,O)|_]),
    Input = input(A,B), Partition = partition(Z,O).

predicts(A,B,Y,H) :- prediction(H,A,B,Y).

classify_rows(Rows, Result) :-
    consistent_hypotheses(Rows,Candidates),
    ( Candidates = [] -> Result = inconsistent
    ; Candidates = [Table] -> Result = identified(Table)
    ; Result = unresolved(Candidates)
    ).

% Import only observations derived from raw trials by the data-only verifier.
% The Python standard library suffices to verify a completed artifact.
read_pilot(Path, Reports) :-
    source_file(functional_discovery:read_pilot(_, _), Source),
    file_directory_name(Source, Root),
    directory_file_path(Root, 'experiments/functional_discovery_evidence.py', Verifier),
    setup_call_cleanup(
        process_create(path(python), [Verifier, '--', Path], [stdout(pipe(Stream)), process(Pid)]),
        read_string(Stream, _, Json),
        (close(Stream), process_wait(Pid, Status))),
    Status == exit(0),
    atom_json_dict(Json, Validated, []),
    maplist(pilot_report, Validated.candidates, Reports).

pilot_report(C, report(C.id, Status, Rows, InterventionChanges, Next)) :-
    maplist(json_row,C.stable_rows,Rows),
    classify_rows(Rows, Status),
    InterventionChanges = C.intervention_changes,
    ( next_experiment(Rows,Input,Partition) -> Next = next(Input,Partition)
    ; Next = none ).
json_row(D,row(A,B,Y)) :- A=D.a,B=D.b,Y=D.y.

report_pilot(Path) :-
    read_pilot(Path, Reports),
    forall(member(R,Reports), (write_term(R,[quoted(true)]), nl)).
