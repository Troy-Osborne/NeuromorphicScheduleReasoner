:- module(collective_planner,[plan/3,main/0]).
:- use_module('../../supervisor/protocol.pl', [dispatch/4]).
:- use_module(library(http/json)).
:- use_module(library(time)).

% Trusted fixture and session are selected by the environment. No side effects.
% This is one finite reference policy, not general resource search.
plan(F,M,Reply) :-
    F.schema == "nsr.collective_fixture/1",
    dispatch(M,F.session,F.request,R), R.status == "ok",
    get_dict(result,R,B), B.kind == "organism_change", B.target == F.collective,
    B.status == "awaiting_review", B.execution_status == "blocked",
    findall(Row,(member(W,F.worlds),decision(F,W,Row)),Rows),
    same_length(Rows,F.worlds),
    Reply=_{schema:"nsr.collective_plan/1",request_id:R.request_id,
            organism:R.organism,manifest_sha256:R.manifest_sha256,
            collective:F.collective,scope:F.scope,execution_status:"blocked",
            worlds:Rows}.

decision(_,W,_{world:W.id,status:"authority_obligation",reason:"recruit_permission_unknown"}) :-
    W.permission == "unknown", !.
decision(_,W,_{world:W.id,status:"authority_denied",reason:"recruit_permission_denied"}) :-
    W.permission == "denied", !.
decision(_,W,_{world:W.id,status:"resource_conflict",port:"spare",owner:W.spare_owner,
                reason:"exclusive_port_already_committed"}) :-
    W.permission == "granted", string(W.spare_owner), !.
decision(F,W,_{world:W.id,status:"candidate_schedule",events:Events}) :-
    W.permission == "granted", W.spare_owner == null,
    F.construction_ticks == 1, F.compute_capacity >= 3,
    F.old_available_until >= 4, F.horizon >= 5,
    Events=[_{tick:1,action:"recruit",member:"spare"},
            _{tick:2,action:"ready",member:"spare"},
            _{tick:3,action:"switch",member:"spare"},
            _{tick:4,action:"release",member:"old"}].

main :-
    current_prolog_flag(argv,[Fixture,Model]),
    setup_call_cleanup(open(Fixture,read,S,[encoding(utf8)]),json_read_dict(S,F,[null(null)]),close(S)),
    setup_call_cleanup(open(Model,read,T,[encoding(utf8)]),json_read_dict(T,M),close(T)),
    call_with_time_limit(5,plan(F,M,R)),json_write_dict(current_output,R),nl.
:- initialization(main,main).
