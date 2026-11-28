:- module(modal_logic,[valid_model/1, evaluate/4]).
:- use_module(library(lists)).

% model(WorldIDs, Edges, ClosedRelations, Facts)
% edge(From,Action,To), closed(From,Action), fact(World,Proposition,true|false).
% Missing facts are unknown; missing edges are unknown unless the relation is
% explicitly closed for that source. This is a partial three-valued extension
% of ordinary Kripke semantics, not a claim that Kripke's logic is three-valued.
unique(L) :- sort(L,S), same_length(L,S).
valid_model(M) :-
    ground(M), M=model(W,E,C,F), maplist(is_list,[W,E,C,F]),
    W=[_|_], maplist(unique,[W,E,C,F]),
    forall(member(X,E),(X=edge(A,R,B),ground(R),memberchk(A,W),memberchk(B,W))),
    forall(member(X,C),(X=closed(A,_),memberchk(A,W))),
    forall(member(X,F),(X=fact(A,P,V),memberchk(A,W),memberchk(V,[true,false]),
        \+ (member(fact(A,P,U),F), U\==V))).

formula(top). formula(bottom).
formula(atom(_)).
formula(not(F)) :- formula(F).
formula(and(A,B)) :- formula(A),formula(B).
formula(or(A,B)) :- formula(A),formula(B).
formula(diamond(_,F)) :- formula(F).
formula(box(_,F)) :- formula(F).
formula(executable_box(_,F)) :- formula(F).

% Compute the truth value before matching a caller's expected result.
evaluate(M,W,F,V) :- valid_model(M),M=model(Ws,_,_,_), memberchk(W,Ws),
    ground(F),formula(F),eval(M,W,F,Value), !, V=Value.
neg(true,false). neg(false,true). neg(unknown,unknown).
conj(false,_,false) :- !.
conj(_,false,false) :- !.
conj(true,true,true) :- !.
conj(_,_,unknown).
disj(true,_,true) :- !.
disj(_,true,true) :- !.
disj(false,false,false) :- !.
disj(_,_,unknown).
eval(_,_,top,true).
eval(_,_,bottom,false).
eval(model(_,_,_,Facts),W,atom(P),V) :- (memberchk(fact(W,P,X),Facts)->V=X;V=unknown).
eval(M,W,not(F),V) :- eval(M,W,F,U),neg(U,V).
eval(M,W,and(A,B),V) :- eval(M,W,A,X),eval(M,W,B,Y),conj(X,Y,V).
eval(M,W,or(A,B),V) :- eval(M,W,A,X),eval(M,W,B,Y),disj(X,Y,V).
eval(M,W,diamond(R,F),V) :-
    M=model(_,Edges,Closed,_),findall(X,(member(edge(W,R,T),Edges),eval(M,T,F,X)),Xs),
    (memberchk(true,Xs)->V=true;
     memberchk(closed(W,R),Closed),\+memberchk(unknown,Xs)->V=false; V=unknown).
eval(M,W,box(R,F),V) :- eval(M,W,diamond(R,not(F)),U),neg(U,V).
% Ordinary box is vacuously true for a known empty relation. Planning must
% separately require an executable outcome, avoiding vacuous success.
eval(M,W,executable_box(R,F),V) :- eval(M,W,diamond(R,top),A),eval(M,W,box(R,F),B),conj(A,B,V).
