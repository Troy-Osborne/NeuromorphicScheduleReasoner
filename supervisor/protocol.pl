:- module(supervisor_protocol, [dispatch/4, main/0]).
:- use_module(model).
:- use_module(library(http/json)).
:- use_module(library(time)).
:- use_module(library(lists)).

% Session is supplied by the host, never discovered from message labels.
% This offline interface checks binding; it is not authentication or transport.
session_valid(M,S) :-
    supervisor_model:keys(S,[schema,organism,manifest_sha256,domain,model,revision,grammar]),
    S.schema=="nsr.supervisor_session/1",
    supervisor_model:token(S.organism),supervisor_model:sha(S.manifest_sha256),
    S.domain==M.domain,S.model==M.model,S.revision==M.revision,
    member(G,M.grammars),G.id==S.grammar.
bound(M,S,R,G) :-
    supervisor_model:keys(R,[schema,request_id,organism,manifest_sha256,domain,model,revision,grammar,tokens]),
    R.schema=="nsr.supervisor_request/1",supervisor_model:token(R.request_id),
    forall(member(K,[organism,manifest_sha256,domain,model,revision,grammar]),
           (get_dict(K,S,V),get_dict(K,R,W),V==W)),
    supervisor_model:bounded(R.tokens,16),maplist(text_token,R.tokens),
    member(G,M.grammars),G.id==S.grammar.
text_token(S) :- supervisor_model:text(S,512).

% Declarative grammar: four host-approved command kinds. New token prefixes
% and query vocabulary are model data. No generated Prolog source execution.
tokens([]) --> [].
tokens([X|Xs]) --> [X],tokens(Xs).
rest([]) --> [].
rest([X|Xs]) --> [X],rest(Xs).
command(G,query(P,A)) --> {Prefix=G.query_prefix},tokens(Prefix),[P],rest(A).
command(G,describe) --> {Prefix=G.describe_prefix},tokens(Prefix).
command(G,signal(Text)) --> {Prefix=G.signal_prefix},tokens(Prefix),[Text].
command(G,proposal(Kind,Target,Reason)) --> {Prefix=G.proposal_prefix},tokens(Prefix),
    [Kind,Target,Reason].
proposal_kind("organism_change").
proposal_kind("action").
proposal_kind("definition").
proposal_kind("domain").
proposal_kind("model").
proposal_kind("grammar").
proposal_kind("protocol").
proposal_kind("peer_link").

respond(M,_,G,query(P,A),Reply) :-
    memberchk(P,G.queryable),
    answer(M,_{sign:"pos",predicate:P,args:A},Reply).
respond(M,S,G,describe,Reply) :-
    Reply=_{domain:M.domain,model:M.model,revision:M.revision,scope:M.context,
            organism:S.organism,manifest_sha256:S.manifest_sha256,grammar:G.id,
            queryable:G.queryable,predicates:M.predicates,sorts:M.sorts,
            grammar_descriptor:G,
            capabilities:["query","describe","signal_draft","proposal_draft"],
            limits:["finite signed ground Horn closure","one immutable scoped snapshot",
                    "no execution authority","no live introspection or self modification"],
            physical_status:"unknown"}.
respond(_,_,_,signal(Text),_{kind:"user_signal",text:Text,status:"draft_only"}).
respond(_,_,_,proposal(Kind,Target,Reason),
        _{kind:Kind,target:Target,reason:Reason,status:"awaiting_review",
          execution_status:"blocked"}) :-
    proposal_kind(Kind),supervisor_model:token(Target),text_token(Reason).
dispatch(M,S,R,Reply) :-
    ( once((valid_model(M),session_valid(M,S),bound(M,S,R,G),
            phrase(command(G,C),R.tokens),respond(M,S,G,C,Body))) ->
        Reply=_{schema:"nsr.supervisor_reply/1",request_id:R.request_id,
                organism:S.organism,manifest_sha256:S.manifest_sha256,
                domain:M.domain,model:M.model,revision:M.revision,grammar:G.id,
                status:"ok",result:Body}
    ; Reply=_{schema:"nsr.supervisor_reply/1",status:"rejected",
              reason:"invalid snapshot, session, binding, grammar or query"} ).
read_bounded(Stream,Limit,D) :-
    read_string(Stream,Limit,T),string_length(T,N),N<Limit,
    atom_string(A,T),atom_json_dict(A,D,[]).
read_file(Path,D) :-
    setup_call_cleanup(open(Path,read,S,[encoding(utf8)]),read_bounded(S,524288,D),close(S)).
main :-
    current_prolog_flag(argv,[Model,Session]),
    catch((read_file(Model,M),read_file(Session,S),read_bounded(current_input,16384,R),
           call_with_time_limit(5,dispatch(M,S,R,Reply))),E,(print_message(error,E),fail)),
    !,json_write_dict(current_output,Reply),nl.
main :- json_write_dict(current_output,_{schema:"nsr.supervisor_reply/1",
            status:"rejected",reason:"invalid input or bounded evaluation failed"}),nl.

:- initialization(main, main).
