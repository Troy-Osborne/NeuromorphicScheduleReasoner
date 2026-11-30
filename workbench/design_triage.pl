:- module(design_triage, [triage_route/3]).
:- use_module(library(apply)).
:- use_module(library(lists)).

% Compute before unifying the verdict. A bound query cannot turn an absent
% measurement into a pass. The scope is exact Boolean reference behaviour.
triage_route(Target, World, Reviewed) :-
    ( World.evidence == null -> Decision = awaiting_test, Rows = []
    ; get_dict(evidence_status,World,Status), Status \== "verified" ->
        Decision = incomplete_evidence, Rows = []
    ; get_dict(result,World.evidence,Result), get_dict(observed_table,Result,Observed),
      is_list(Observed), length(Observed,16), maplist(bit_value,Observed),
      findall(I,(nth0(I,Target,A),nth0(I,Observed,B),A =\= B),Differences),
      get_dict(mismatch_indices,Result,Recorded), Recorded == Differences ->
        Rows = Differences,
        ( Rows == [] -> Decision = meets_symbolic_target ; Decision = counterexample )
    ; Decision = incomplete_evidence, Rows = [] ),
    Reviewed = World.put(triage, _{verdict:Decision, witness_rows:Rows, scope:exact_boolean_reference_only}).

bit_value(X) :- memberchk(X,[0,1]).
