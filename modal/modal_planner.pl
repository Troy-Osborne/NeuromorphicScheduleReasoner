:- module(modal_planner,[plan/6, immediate_model/4, write_request/3]).
:- use_module(rigid_worlds).
:- use_module(library(http/json)).
:- use_module(library(lists)).

% Bounded breadth-first symbolic search over caller-declared actions.
% Minimal length within this catalogue, not physical feasibility or global optimality.
% Budget counts visited worlds; no state equivalence quotient (identity matters).
plan(Start,Actions,Goal,MaxDepth,Budget,Result) :-
    world_valid(Start), ground(Actions),is_list(Actions),length(Actions,N),N=<64,
    sort(Actions,Unique),same_length(Actions,Unique),
    integer(MaxDepth),between(0,8,MaxDepth),integer(Budget),between(1,10000,Budget),
    ground(Goal),Goal=table(Name,Table),atom(Name),is_list(Table),length(Table,16),
    maplist(bit,Table),
    bfs([entry(Start,[],0)],Actions,Goal,MaxDepth,Budget,Result), !.
bit(0). bit(1).
bfs([],_,_,_,_,not_found_within_bound) :- !.
bfs(_,_,_,_,0,budget_exhausted) :- !.
bfs([entry(W,Rev,D)|Queue],A,table(Name,T),Limit,Budget,Result) :-
    (truth_table(W,Name,T) -> reverse(Rev,Plan),Result=found(Plan,W)
    ; (D<Limit -> D1 is D+1,findall(entry(Next,[Act|Rev],D1),
                        (member(Act,A),transition(W,Act,Next)),Children)
       ; Children=[]),
      B1 is Budget-1, append(Queue,Children,Q1),
      bfs(Q1,A,table(Name,T),Limit,B1,Result)).

% Build a finite one-step Kripke frame for the declared action catalogue.
% Closed relations apply at Start only, and only to these exact actions.
% Propositions are evaluated from the actual symbolic worlds, not from asserted
% predictions. An absent exposed output is false *in this symbolic model*.
immediate_model(Start,Actions,Props,model(Keys,Edges,Closed,Facts)) :-
    world_valid(Start),ground(Actions),is_list(Actions),length(Actions,N),N=<64,
    sort(Actions,Unique),same_length(Actions,Unique),
    ground(Props),is_list(Props),length(Props,P),P=<64,sort(Props,UP),same_length(Props,UP),
    maplist(supported_prop,Props),world_key(Start,K),
    findall(pair(A,V),(member(A,Actions),transition(Start,A,V)),Pairs),
    findall(edge(K,A,L),(member(pair(A,V),Pairs),world_key(V,L)),Edges),
    findall(closed(K,A),member(A,Actions),Closed),
    findall(V,member(pair(_,V),Pairs),Vs), Worlds=[Start|Vs],
    maplist(world_key,Worlds,Keys),
    findall(fact(Id,Prop,Value),(member(W,Worlds),world_key(W,Id),member(Prop,Props),
        proposition(W,Prop,Value)),Facts).
supported_prop(exists(entity(Root,Birth))) :- atom(Root),is_list(Birth),Birth=[_|_].
supported_prop(table(Name,T)) :- atom(Name),is_list(T),length(T,16),maplist(bit,T).
proposition(W,exists(Id),V) :- (entity_revision(W,Id,_)->V=true;V=false).
proposition(W,table(Name,T),V) :- (truth_table(W,Name,T)->V=true;V=false).

% Export one or more named counterfactual worlds for exact Python evaluation.
% No physical capability is implied. Exclusive creation is intentionally left
% to the Python consumer for artifacts; refuse an existing request path here.
write_request(Path,ExperimentId,Variants) :-
    atom(Path),atom(ExperimentId),ground(Variants),is_list(Variants),Variants=[_|_],
    length(Variants,N),N=<64,
    maplist(variant_spec,Variants,Graphs),
    findall(Name,member(variant(Name,_,_),Variants),Names),sort(Names,U),same_length(Names,U),
    \+ exists_file(Path),
    setup_call_cleanup(open(Path,write,Stream,[encoding(utf8)]),
       json_write_dict(Stream,_{schema:'nsr.symbolic_graph/1',id:ExperimentId,graphs:Graphs}),close(Stream)).
variant_spec(variant(Name,W,Output),Dict) :- atom(Name),graph_spec(W,Output,G),put_dict(name,G,Name,Dict).
