:- module(offline_frontier,[choose/2, cli/0]).
:- use_module(library(http/json)).
:- use_module(library(lists)).
:- use_module(library(pairs)).

% Evidence is a bounded synthetic development summary. Scores are decision
% utilities in configured units, not confidence or calibrated probabilities.
policies(["targeted","random","lexicographic"]).
valid_history(Size,H) :-
    is_dict(H), H.size == Size, policies(P), memberchk(H.policy,P),
    integer(H.probes), between(0,5,H.probes),
    memberchk(H.terminal,["unknown","entailed","contradicted"]),
    number(H.cpu_seconds), H.cpu_seconds >= 0.

cost(C,H,Cost) :-
    ( H.terminal == "unknown" -> Loss=C.unresolved_cost ; Loss=0 ),
    Cost is Loss + C.probe_cost*H.probes + C.cpu_cost*H.cpu_seconds.
score(C,Rows,P,Score,N) :-
    include(has_policy(P),Rows,Own), length(Own,N),
    maplist(cost(C),Own,Costs), sum_list(Costs,Total),
    Score is Total/N.
has_policy(P,H) :- H.policy == P.

choose(C,A) :-
    is_dict(C), memberchk(C.size,[6,16,32]),
    number(C.probe_cost), C.probe_cost >= 0,
    number(C.cpu_cost), C.cpu_cost >= 0,
    number(C.unresolved_cost), C.unresolved_cost > 0,
    is_list(C.history), length(C.history,L), L =< 64,
    maplist(valid_history(C.size),C.history),
    policies(Policies),
    ( once((member(P,Policies), \+ (member(H,C.history),has_policy(P,H)))) ->
        A=_{policy:P,reason:"measure previously untried policy in this size stratum",scores:[]}
    ; findall(S-P-_{policy:P,mean_cost:S,samples:N},
          (member(P,Policies),score(C,C.history,P,S,N)),Pairs),
      findall((S0-P0)-Row,member(S0-P0-Row,Pairs),Keyed),
      keysort(Keyed,Sorted),
      Sorted=[(_-Winner)-_|_],
      pairs_values(Sorted,Scores),
      A=_{policy:Winner,reason:"minimize observed mean configured loss within size stratum",scores:Scores}
    ).
cli :-
    json_read_dict(current_input,C),
    (choose(C,A) -> json_write_dict(current_output,A),nl ; halt(2)).
