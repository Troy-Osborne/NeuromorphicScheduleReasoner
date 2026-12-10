:- module(audio_composite, [plan/2, cli/0]).
:- use_module(library(http/json)).
:- use_module(library(lists)).

% Leaves are distinct band ports, internal slots combine two inputs by OR.
% By induction each parent denotes the disjunction of its disjoint children.
% This is a static Boolean construction, not a measured neural contract.
plan(Width, Plan) :-
    integer(Width), between(2,1024,Width),
    0 is Width /\ (Width-1),
    Last is Width-1, numlist(0,Last,Leaves),
    levels(Leaves,Width,0,Nodes,Root,Depth),
    Plan = _{schema:"nsr.audio_or_plan/1",width:Width,root:Root,depth:Depth,nodes:Nodes}.
levels([Root],_,D,[],Root,D) :- !.
levels(L,Next,D,Nodes,Root,Depth) :-
    pair_level(L,Next,After,Parents,Layer),
    D1 is D+1,
    levels(Parents,After,D1,Tail,Root,Depth),
    append(Layer,Tail,Nodes).
pair_level([],N,N,[],[]).
pair_level([A,B|Rest],N,After,[N|Parents],
           [_{id:N,left:A,right:B}|Nodes]) :-
    N1 is N+1, pair_level(Rest,N1,After,Parents,Nodes).
cli :-
    current_prolog_flag(argv,[Arg]),
    atom_number(Arg,Width),
    (plan(Width,P) -> json_write_dict(current_output,P,[width(0)]),nl
    ; halt(2)).
