:- module(composite_synthesis, [synthesis_request/7, write_synthesis_request/7,
    read_synthesis_witness/4, verify_synthesis_witness/4]).
:- use_module(capability_registry).
:- use_module(library(http/json)).
:- use_module(library(lists)).

port(a). port(b). port(n). port(e).
bit(0). bit(1).
bool(true). bool(false).
key_atom(K,A) :- term_string(K,S,[quoted(true),numbervars(true)]),atom_string(A,S).
entry_json(entry(K,A,T),_{key:S,arity:A,table:T}) :- key_atom(K,S).
registry_json(R,Entries) :- registry_valid(R),maplist(entry_json,R,Entries),
    findall(K,(member(E,Entries),K=E.key),Keys),sort(Keys,Unique),same_length(Keys,Unique).

% Request is pure data. Limits are deliberately smaller than the general
% registry evaluator; the search is exact only within its declared grammar.
synthesis_request(R,Id,T,Inputs,limits(Constants,Nodes,Budget),Context,Q) :-
    ground([R,Id,T,Inputs,Constants,Nodes,Budget,Context]),atom(Id),Id\=='',
    registry_json(R,Entries),is_list(T),length(T,16),maplist(bit,T),
    is_list(Inputs),maplist(port,Inputs),sort(Inputs,U),same_length(Inputs,U),
    bool(Constants),integer(Nodes),between(0,6,Nodes),
    integer(Budget),between(1,50000,Budget),key_atom(Context,C),
    Q=_{schema:'nsr.composite_synthesis/1',id:Id,registry:Entries,target:T,
        inputs:Inputs,allow_constants:Constants,max_nodes:Nodes,max_evaluations:Budget,context:C}.

write_synthesis_request(Path,Id,R,T,Inputs,Limits,Context) :-
    atom(Path),synthesis_request(R,Id,T,Inputs,Limits,Context,Q),\+exists_file(Path),
    setup_call_cleanup(open(Path,write,S,[encoding(utf8)]),json_write_dict(S,Q),close(S)).

% The result is untrusted data. Never read opaque contract keys as Prolog
% terms; resolve them through the supplied registry. Recheck a witness under
% the exact request and input policy, not a proof of minimality or absence.
read_synthesis_witness(R,Q,Path,Witness) :-
    setup_call_cleanup(open(Path,read,S,[encoding(utf8)]),
        json_read_dict(S,Result,[value_string_as(atom)]),close(S)),
    verify_synthesis_witness(R,Q,Result,Witness).

wire(Q,D,W) :- is_dict(D),dict_pairs(D,_,[K-V]),
    ( K==input -> memberchk(V,Q.inputs), W=input(V)
    ; K==const -> Q.allow_constants==true,bit(V),W=const(V)
    ; K==out -> atom(V),W=out(V)).
node(R,Q,D,instance(Id,K,Args)) :- is_dict(D),atom(D.id),Id=D.id,
    member(entry(K,_,_),R),key_atom(K,D.key),!,
    is_list(D.args),maplist(wire(Q),D.args,Args).

verify_synthesis_witness(R,Q,Result,witness(Nodes,Out,Obligations)) :-
    is_dict(Q),is_dict(Result),registry_json(R,Entries),Q.registry =@= Entries,
    Q.schema=='nsr.composite_synthesis/1',ground([Q.id,Q.target,Q.inputs,Q.allow_constants,Q.max_nodes,Q.max_evaluations,Q.context]),
    atom(Q.id),atom(Q.context),is_list(Q.target),length(Q.target,16),maplist(bit,Q.target),
    is_list(Q.inputs),maplist(port,Q.inputs),sort(Q.inputs,U),same_length(Q.inputs,U),
    bool(Q.allow_constants),integer(Q.max_nodes),between(0,6,Q.max_nodes),
    integer(Q.max_evaluations),between(1,50000,Q.max_evaluations),
    Result.schema=='nsr.composite_synthesis_result/1',Result.request =@= Q,
    Result.status==found,Result.physical_status==unknown,
    C=Result.candidate,is_dict(C),C.schema=='nsr.composite_contract/1',
    C.id==Q.id,C.registry =@= Entries,C.context==Q.context,C.expected_table==Q.target,
    is_list(C.nodes),length(C.nodes,N),N=<Q.max_nodes,Result.node_count==N,
    maplist(node(R,Q),C.nodes,Nodes),wire(Q,C.output,Out),
    predict_composite(R,Nodes,Out,T,symbolic_exact),T==Q.target,
    physical_obligations(R,Nodes,Out,Q.context,Obligations).
