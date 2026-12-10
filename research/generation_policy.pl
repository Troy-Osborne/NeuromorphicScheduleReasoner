:- module(generation_policy,[choose/2,cli/0]).
:- use_module(library(http/json)).
:- use_module(library(lists)).

% Typed, finite policy selection. No source generation or execution authority.
% The first three generations explore each method. Subsequent choices use a
% smoothed success rate with deterministic rotating exploration every fourth
% generation. Only past acceptance receipts are available to the selector.
method("local").
method("axis").
method("wide").
score(H,M,Key) :-
    include(for_method(M),H,Rows),length(Rows,N),
    include(accepted,Rows,Good),length(Good,K),
    Rate is -(K+1)/(N+2),
    Key=Rate-N-M.
for_method(M,R) :- R.method==M.
accepted(R) :- R.accepted==true.
choose(Q,R) :-
    G=Q.generation,integer(G),G>=0,G<64,
    H=Q.history,is_list(H),length(H,G),
    findall(M,method(M),Methods),
    ( G<3 -> nth0(G,Methods,M),Reason="initial_exploration"
    ; 0 is G mod 4 -> I is (G//4) mod 3,nth0(I,Methods,M),Reason="scheduled_exploration"
    ; findall(Key-X,(member(X,Methods),score(H,X,Key)),Pairs),
      keysort(Pairs,[_-M|_]),Reason="past_verified_acceptance"
    ),
    R=_{method:M,reason:Reason,execution_authority:"none"}.
cli :- json_read_dict(current_input,Q),choose(Q,R),json_write_dict(current_output,R),nl.
