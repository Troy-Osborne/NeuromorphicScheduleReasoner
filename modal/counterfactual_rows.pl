:- module(counterfactual_rows,[row_coverage/4, verify_counterfactual_rows/2]).
:- use_module(capability_registry).
:- use_module(library(http/json)).
:- use_module(library(lists)).

bit(0). bit(1).
row_index(I) :- integer(I),between(0,15,I).
valid_hypothesis(h(Id,T)) :- integer(Id),Id>=0,is_list(T),length(T,16),maplist(bit,T).
unique(L) :- sort(L,U),same_length(L,U).

% Counts only output-separable pairs. An equal table is not an equal world.
row_coverage(H,Rows,Distinguishable,Remaining) :-
    ground([H,Rows]),is_list(H),H=[_|_],length(H,N),N=<128,
    maplist(valid_hypothesis,H),findall(Id,member(h(Id,_),H),Ids),unique(Ids),
    is_list(Rows),maplist(row_index,Rows),unique(Rows),
    findall(pair(A,B),(nth0(I,H,h(A,T)),nth0(J,H,h(B,U)),I<J,T\==U),Pairs),
    length(Pairs,Distinguishable),
    include(not_separated(H,Rows),Pairs,Unresolved),length(Unresolved,Remaining).
not_separated(H,Rows,pair(A,B)) :-
    memberchk(h(A,T),H),memberchk(h(B,U),H),
    forall(member(I,Rows),(nth0(I,T,V),nth0(I,U,V))).

json_entry(D,entry(D.key,D.arity,D.table)).
json_wire(D,W) :- is_dict(D),dict_pairs(D,_,[K-V]),
    (K==input -> W=input(V);K==const -> W=const(V);K==out -> W=out(V)).
json_node(D,instance(D.id,D.key,Args)) :- maplist(json_wire,D.args,Args).
checked_graph(R,Context,G,Table) :-
    G.schema=='nsr.composite_contract/1', G.context==Context,
    maplist(json_entry,G.registry,R),maplist(json_node,G.nodes,Nodes),
    json_wire(G.output,Out),predict_composite(R,Nodes,Out,Table,symbolic_exact),
    Table==G.expected_table.
checked_variant(R,Context,D,h(D.id,T)) :-
    D.physical_status==unknown,checked_graph(R,Context,D.graph,T),T==D.table.
row_prediction(I,h(_,T),B) :- nth0(I,T,B).
check_steps(_,[],_,_,[]).
check_steps(H,[Step|Steps],Prior,Old,[I|Rows]) :-
    I=Step.row,row_index(I),\+memberchk(I,Prior),
    maplist(row_prediction(I),H,Pred),Pred==Step.predictions,
    A is (I>>3) /\ 1,B is (I>>2) /\ 1,N is (I>>1) /\ 1,E is I /\ 1,
    X=Step.inputs,X.a==A,X.b==B,X.n==N,X.e==E,
    row_coverage(H,[I|Prior],_,New),Delta is Old-New,
    Delta>0,Delta==Step.newly_distinguished_pairs,
    check_steps(H,Steps,[I|Prior],New,Rows).

% Independent check of graph tables and selected row coverage, not of the
% physical semantics, action labels, variant enumeration or search optimality.
verify_counterfactual_rows(Path,coverage(N,Distinct,Remaining)) :-
    setup_call_cleanup(open(Path,read,S,[encoding(utf8)]),
        json_read_dict(S,D,[value_string_as(atom)]),close(S)),
    D.schema=='nsr.counterfactual_plan/1',D.physical_status==unknown,
    B=D.baseline,maplist(json_entry,B.registry,R),registry_valid(R),
    checked_graph(R,B.context,B,T),
    is_list(D.variants),length(D.variants,N),N==D.variant_count,N=<128,
    maplist(checked_variant(R,B.context),D.variants,H),H=[h(0,T)|_],
    findall(Id,member(h(Id,_),H),Ids),N1 is N-1,numlist(0,N1,Ids),
    row_coverage(H,[],Distinct,Distinct),Distinct==D.distinguishable_pairs,
    check_steps(H,D.row_plan,[],Distinct,Rows),
    row_coverage(H,Rows,Distinct,Remaining),Remaining==D.remaining_distinguishable_pairs,
    (Remaining=:=0 -> D.row_status==complete ; D.row_status==row_budget_exhausted).
