:- module(evidence_obligations,[obligations/2,cli/0]).
:- use_module(library(http/json)).
:- use_module(library(lists)).
% Candidate observations are data only. No invocation of supplied predicates.
% Each cell is artifact-scoped: repeated artifacts are not independent trials.
obligation(C, O) :-
    memberchk(C.status,["observed_one","observed_zero","mixed"]),
    C.review_status == "unreviewed",
    C.physical_status == "unknown",
    ( C.status == "mixed" ->
        Kind="discriminate_seed_dependent_response",
        Reason="Observed both decoded values within this exact context; retain all witnesses"
    ; Kind="independent_confirmation",
      Reason="Agreeing recorded trials do not establish a physical contract"
    ),
    O=_{artifact_sha256:C.artifact_sha256,cell_id:C.cell_id,
        candidate:C.scope.candidate,amplitude:C.scope.amplitude,arm:C.scope.arm,
        input:C.scope.input,kind:Kind,reason:Reason,execution_authority:"none"}.
obligations(S,R) :-
    is_dict(S), S.schema == "nsr.candidate_evidence_ledger/1",
    S.review_status == "unreviewed", S.physical_status == "unknown",
    is_list(S.cells), length(S.cells,N), N =< 4096,
    maplist(obligation,S.cells,Items),
    partition(mixed,Items,Priority,Other),append(Priority,Other,Ordered),
    R=_{schema:"nsr.evidence_obligations/1",obligations:Ordered,
        physical_status:"unknown",execution_authority:"none"}.
mixed(O) :- O.kind == "discriminate_seed_dependent_response".
cli :- json_read_dict(current_input,S),
       (obligations(S,R) -> json_write_dict(current_output,R),nl ; halt(2)).
