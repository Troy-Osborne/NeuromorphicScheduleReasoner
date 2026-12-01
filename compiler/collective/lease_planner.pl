:- module(lease_planner,[plan/2,frame/3,function_frame/2,main/0]).
:- use_module(library(clpfd)).
:- use_module(library(http/json)).
:- use_module(library(time)).
:- use_module(library(pairs)).
:- use_module('../../modal/modal_logic.pl').

% Finite catalogue: A recruit spare, switch, release old; B recruit old,
% switch, release base. Each event has its own positive tick. Not S4 edges.
schedule(F,W,Ts) :-
    Ts=[R,S,L,U,V,D], H is F.horizon-1, Ts ins 1..H,
    R #>= W.spare_from, S #>= R+F.latency, L #> S,
    L #=< F.a_release_by, U #> L, V #>= U+F.latency,
    D #> V, D #=< F.b_release_by, F.capacity >= 3,
    labeling([up],Ts).
row(_,W,_{world:W.id,status:"authority_obligation"}) :- W.permission=="unknown", !.
row(_,W,_{world:W.id,status:"authority_denied"}) :- W.permission=="denied", !.
row(F,W,Row) :- W.permission=="granted", !,
    (once(schedule(F,W,Ticks)) -> Row=_{world:W.id,status:"candidate",ticks:Ticks}
    ; Row=_{world:W.id,status:"no_schedule_in_catalogue"}).
plan(F,P) :- F.schema=="nsr.collective_leases/1", F.horizon=:=9,
    maplist(row(F),F.worlds,Rows), P=_{schema:"nsr.collective_lease_plan/1",worlds:Rows}.

% Structural feasibility ignores authority. Temporal edges are only the
% selected candidate schedule (not all feasible schedules or live actions).
% Epistemic alternatives are explicit teaching assumptions, not observed belief.
root(F,Id,W) :- member(W,F.worlds),get_dict(id,W,Id).
path(P,Id,Ts) :- member(R,P.worlds),R.status=="candidate",
    get_dict(world,R,Id),get_dict(ticks,R,Ts).
frame(F,P,M) :-
    findall(Id,root(F,Id,_),Roots),
    findall(structural(Id,Ts),(root(F,Id,W),once(schedule(F,W,Ts))),Structural),
    findall(step(Id,T),(path(P,Id,Ts),member(T,Ts)),Steps),
    append([Roots,Structural,Steps],Worlds),
    findall(edge(Id,structural_candidate,structural(Id,Ts)),member(structural(Id,Ts),Structural),SE),
    findall(edge(A,temporal_selected,B),(path(P,Id,Ts),
        (Ts=[First|_],A=Id,B=step(Id,First);
         append(_,[X,Y|_],Ts),A=step(Id,X),B=step(Id,Y))),TE),
    EE=[edge("unknown",epistemic,"early"),edge("unknown",epistemic,"denied")],
    append([SE,TE,EE],E),
    findall(closed(Id,structural_candidate),member(Id,Roots),SC),
    findall(closed(Id,temporal_selected),(member(Id,Roots),Id\=="unknown"),TC),
    findall(closed(S,temporal_selected),member(S,Steps),ST),
    append([SC,TC,ST,[closed("unknown",epistemic)]],C),
    findall(fact(Id,authority(recruit),V),(root(F,Id,W),
        (W.permission=="granted",V=true;W.permission=="denied",V=false)),Facts),
    M=model(Worlds,E,C,Facts),valid_model(M).

% Trusted handoff from the independent Python verifier. This adapter is not
% itself a receipt authenticator. Equality is exact stateless table equality.
function_frame(Receipt,M) :-
    Receipt.schema=="nsr.collective_lease_receipt/1",
    Receipt.physical_status=="unknown", Receipt.review_status=="unreviewed",
    findall(at(Id,C,T)-Table,(member(R,Receipt.worlds),R.status=="candidate",
        get_dict(world,R,Id),member(Row,R.trace),get_dict(tick,Row,T),
        get_dict(tables,Row,Tables),get_dict(C,Tables,Table)),Pairs),
    pairs_keys(Pairs,Worlds),
    findall(edge(A,functional_equivalent,B),(member(A-T,Pairs),member(B-T,Pairs)),E),
    findall(closed(A,functional_equivalent),member(A,Worlds),C),
    findall(fact(A,reference_table(T),true),member(A-T,Pairs),F),
    M=model(Worlds,E,C,F),valid_model(M).
read_json(Path,D) :-
    setup_call_cleanup(open(Path,read,S,[encoding(utf8)]),json_read_dict(S,D),close(S)).
main :- current_prolog_flag(argv,[Path]),!,read_json(Path,F),
    call_with_time_limit(5,(plan(F,P),frame(F,P,M),
       evaluate(M,"unknown",atom(authority(recruit)),unknown),
       evaluate(M,"unknown",diamond(epistemic,atom(authority(recruit))),true),
       evaluate(M,"unknown",box(epistemic,atom(authority(recruit))),false),
       evaluate(M,"denied",diamond(structural_candidate,top),true),
       evaluate(M,"denied",diamond(temporal_selected,top),false),
       evaluate(M,"early",diamond(temporal_selected,top),true))),
    json_write_dict(current_output,P),nl.
main :- current_prolog_flag(argv,['--receipt',Path]),read_json(Path,R),
    call_with_time_limit(5,(function_frame(R,M),
      evaluate(M,at("early",'A',0),box(functional_equivalent,atom(reference_table([0,0,0,1]))),true))),
    writeln(reference_function_frame_ok).
:- initialization(main,main).
