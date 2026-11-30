:- module(reduction_patterns, [reduction_summary/2, reduction_graph/2, reduction_probe/2]).
:- use_module(library(lists)).
:- use_module(library(apply)).
:- use_module(library(assoc)).

% Bottom-up regular reduction trees. Each leaf represents an externally driven
% relay; each internal module has separate scalar input ports. Unit-delay links
% and zero internal latency are abstract assumptions, not measured contracts.
reduction_summary(D, M) :-
    ( is_dict(D), D.kind == "reduction", is_list(D.levels),
      length(D.levels,H), between(1,16,H), maplist(valid_level,D.levels),
      reverse(D.levels,TopDown), foldl(count_level,TopDown,1-1,N-S),
      S =< 1000000000000
    -> E is S-1,
       M = _{nodes:S,instances:S,links:E,input:"spike",output:"spike",
             in_ports:N,out_ports:1,depth:H,scope:"abstract_reduction_only",physical:"unknown"}
    ; throw(error(domain_error(bounded_reduction,D),_)) ).
valid_level(L) :-
    is_dict(L), get_dict(op,L,Op), memberchk(Op,["and","or","majority"]),
    get_dict(fanin,L,F), integer(F), between(2,8,F).
count_level(L,N0-S0,N-S) :- N is N0*L.fanin, S is S0+N.

% Avoid expanding the million-module case. The summary remains cheap.
reduction_graph(D,G) :-
    require_reduction(D),
    reduction_summary(D,M),
    ( M.instances =< 4096 -> true
    ; throw(error(resource_error(reduction_expansion_limit),_)) ),
    N=M.in_ports, N1 is N-1,
    findall(_{id:Id,op:"relay",fanin:1},
            (between(0,N1,I), node_id(0,I,Id)), Leaves),
    findall(Id,(member(Leaf,Leaves),Id=Leaf.id),Inputs),
    graph_levels(D.levels,1,N,Groups,EdgeGroups),
    append([Leaves|Groups],Modules), append(EdgeGroups,Edges),
    node_id(M.depth,0,Output),
    G = _{schema:"nsr.reduction_graph/1",scope:"symbolic_candidate",physical:"unknown",
          design:D,summary:M,modules:Modules,edges:Edges,inputs:Inputs,output:Output}.
node_id(Level,I,Id) :- format(string(Id),'l~d_~d',[Level,I]).
graph_levels([],_,1,[],[]).
graph_levels([L|Ls],Level,N,[Modules|Ms],[Edges|Es]) :-
    F=L.fanin, K is N//F, K1 is K-1, F1 is F-1, Prev is Level-1,
    findall(_{id:Id,op:Op,fanin:F},
            (between(0,K1,I),node_id(Level,I,Id),Op=L.op),Modules),
    findall(_{src:Src,dst:Dst,port:P,delay:1},
            (between(0,K1,I),between(0,F1,P),J is I*F+P,
             node_id(Prev,J,Src),node_id(Level,I,Dst)),Edges),
    Next is Level+1, graph_levels(Ls,Next,K,Ms,Es).

% Exact steady Boolean reference, not a dynamical or spiking trial. Independent
% hierarchical prediction is compared with evaluation of the expanded graph.
% Exhaustive <=8 external bits; otherwise a small explicitly sampled suite.
reduction_probe(D,R) :-
    reduction_graph(D,G), N=G.summary.in_ports,
    ( N =< 8 -> Coverage="exhaustive", findall(B,(length(B,N),maplist(bit,B)),Cases)
    ; Coverage="structured_sample", sample_cases(N,Sample), last(D.levels,Root),
      root_witness(N,Root,Witness), list_to_set([Witness|Sample],Cases) ),
    % First root port: deterministic matched cut across all rows.
    member(Cut,G.edges), Cut.dst == G.output, Cut.port =:= 0, !,
    edge_index(G.edges,Index),
    findall(Row,(member(Bits,Cases),member(Arm,["live","cut"]),
                 reference(D.levels,Bits,Arm,Expected),
                 evaluate(G,Index,Bits,Arm,Cut,Observed),
                 ( Expected =:= Observed -> Pass=true ; Pass=false ),
                 Row=_{inputs:Bits,arm:Arm,expected:Expected,observed:Observed,passed:Pass}),Rows),
    length(Rows,Count), include(passed,Rows,Passes),length(Passes,Good),
    findall(Bits,(member(Bits,Cases),reference(D.levels,Bits,"live",L),
                  reference(D.levels,Bits,"cut",C), L =\= C),Sensitive),
    length(Sensitive,Contrast),
    (Good =:= Count, Contrast > 0 -> Verified=true ; Verified=false),
    R=_{cut_sensitive_inputs:Contrast,verified:Verified,schema:"nsr.reduction_probe/1",scope:"exact_symbolic_only",physical:"unknown",
        design:D,summary:G.summary,coverage:Coverage,cut:Cut,rows:Rows,
        matched:Good,total:Count}.
% Uniform subtrees feed each root port a known bit, for every supported gate.
root_witness(N,Root,Bits) :-
    F=Root.fanin, Width is N//F,
    (Root.op=="and" -> Ones=F ; Root.op=="or" -> Ones=1 ; Ones is F//2+1),
    High is Ones*Width,
    findall(B,(between(1,N,I),(I=<High -> B=1 ; B=0)),Bits).
bit(0).
bit(1).
passed(R) :- R.passed == true.
sample_cases(N,[Zero,One,Alternating,First,Last]) :-
    length(Zero,N),maplist(=(0),Zero),length(One,N),maplist(=(1),One),
    N1 is N-1,findall(B,(between(0,N1,I),B is I mod 2),Alternating),
    Zero=[_|Tail],First=[1|Tail],append(Prefix,[_],Zero),append(Prefix,[1],Last).

reference([L],Bits,Arm,Y) :- !,
    (Arm=="cut" -> Bits=[_|Tail], V=[0|Tail] ; V=Bits), gate(L.op,V,Y).
reference([L|Ls],Bits,Arm,Y) :-
    groups(Bits,L.fanin,L.op,Next),reference(Ls,Next,Arm,Y).
groups([],_,_,[]).
groups(Bits,F,Op,[Y|Ys]) :-
    Bits=[_|_],length(Block,F),append(Block,Rest,Bits),gate(Op,Block,Y),
    groups(Rest,F,Op,Ys).
gate("relay",[X],X).
gate("and",B,Y) :- sum_list(B,S),length(B,N),(S=:=N -> Y=1 ; Y=0).
gate("or",B,Y) :- sum_list(B,S),(S>0 -> Y=1 ; Y=0).
gate("majority",B,Y) :- sum_list(B,S),length(B,N),(2*S>N -> Y=1 ; Y=0).

edge_index(Edges,Index) :- empty_assoc(A),foldl(add_edge,Edges,A,Index).
add_edge(E,A,B) :-
    (get_assoc(E.dst,A,Old) -> true ; Old=[]),
    put_assoc(E.dst,A,[E|Old],B).
evaluate(G,Index,Bits,Arm,Cut,Y) :-
    empty_assoc(A),foldl(set_value,G.inputs,Bits,A,B),
    foldl(eval_module(Index,Arm,Cut),G.modules,B,Values),
    get_assoc(G.output,Values,Y).
set_value(Id,V,A,B) :- put_assoc(Id,A,V,B).
eval_module(Index,Arm,Cut,M,A,B) :-
    ( M.op=="relay" -> B=A
    ; get_assoc(M.id,Index,Edges),
      maplist(edge_value(A,Arm,Cut),Edges,Bits),
      gate(M.op,Bits,V),put_assoc(M.id,A,V,B) ).
edge_value(A,Arm,Cut,E,V) :-
    ( Arm=="cut", E.src==Cut.src, E.dst==Cut.dst, E.port=:=Cut.port -> V=0
    ; get_assoc(E.src,A,V) ).

% Reject incorrect input kinds at the graph/probe boundary.
require_reduction(D) :-
    ( is_dict(D), get_dict(kind,D,"reduction") -> true
    ; throw(error(domain_error(reduction_design,D),_)) ).
