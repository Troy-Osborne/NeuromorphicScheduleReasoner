:- module(supervisor_model, [valid_model/1, literal/3, answer/3]).
:- use_module(library(lists)).
:- use_module(library(pairs)).

% One immutable, operator-selected snapshot; no consult/assert/call of data.
% Signed ground Horn clauses: explicit negative evidence, no closed-world
% default. The finite closure supports both polarities without explosion.
keys(D, Expected) :-
    is_dict(D), dict_pairs(D, _, P), pairs_keys(P, K), sort(Expected, K).
bounded(L, Max) :- is_list(L), length(L,N), N=<Max.
unique(L) :- sort(L,U), same_length(L,U).
text(S,Max) :- string(S), string_length(S,N), N>=1,N=<Max.
token(S) :- text(S,128).
sha(S) :- string(S),string_codes(S,C),length(C,64),maplist(hex,C).
hex(C) :- between(48,57,C);between(97,102,C).
evidence(E) :- bounded(E,16),E=[_|_],maplist(sha,E),unique(E).

valid_model(M) :-
    keys(M,[schema,domain,model,revision,context,sorts,predicates,facts,rules,hypotheses,grammars]),
    M.schema=="nsr.supervisor_model/1",
    maplist(token,[M.domain,M.model,M.revision]),text(M.context,8192),
    bounded(M.sorts,32),maplist(sort_valid,M.sorts),
    maplist(name,M.sorts,SN),unique(SN),
    bounded(M.predicates,64),maplist(predicate_valid(SN),M.predicates),
    maplist(name,M.predicates,PN),unique(PN),
    bounded(M.facts,128),maplist(fact_valid(M),M.facts),
    bounded(M.rules,128),maplist(rule_valid(M),M.rules),
    bounded(M.hypotheses,128),maplist(hypothesis_valid(M),M.hypotheses),
    append([M.facts,M.rules,M.hypotheses],Records),maplist(id,Records,Ids),unique(Ids),
    bounded(M.grammars,16),M.grammars=[_|_],maplist(grammar_valid(PN),M.grammars),
    maplist(id,M.grammars,GIds),unique(GIds).
name(D,N) :- N=D.name.
id(D,I) :- I=D.id.
sort_valid(D) :-
    keys(D,[name,values]),token(D.name),bounded(D.values,128),
    D.values=[_|_],maplist(token,D.values),unique(D.values).
predicate_valid(Sorts,D) :-
    keys(D,[name,types]),token(D.name),bounded(D.types,4),
    forall(member(T,D.types),memberchk(T,Sorts)).
arg_valid(M,T,A) :-
    token(A), member(S,M.sorts),S.name==T,memberchk(A,S.values).
literal(M,D,lit(Sign,P,A)) :-
    keys(D,[sign,predicate,args]),
    Sign=D.sign,memberchk(Sign,["pos","neg"]),
    P=D.predicate,token(P),A=D.args,bounded(A,4),
    member(Pred,M.predicates),Pred.name==P,
    maplist(arg_valid(M),Pred.types,A).
fact_valid(M,F) :-
    keys(F,[id,literal,evidence,review,reason]),token(F.id),
    literal(M,F.literal,_),evidence(F.evidence),token(F.review),text(F.reason,512).
rule_valid(M,R) :-
    keys(R,[id,head,body,review,reason,evidence]),token(R.id),
    literal(M,R.head,_),bounded(R.body,16),R.body=[_|_],
    maplist(lit_valid(M),R.body),
    token(R.review),text(R.reason,512),evidence(R.evidence).
lit_valid(M,D) :- literal(M,D,_).
hypothesis_valid(M,H) :-
    keys(H,[id,literal,reason]),token(H.id),literal(M,H.literal,_),text(H.reason,512).
prefix_valid(P) :- bounded(P,4),P=[_|_],maplist(token,P).
grammar_valid(Predicates,G) :-
    keys(G,[id,query_prefix,describe_prefix,signal_prefix,proposal_prefix,queryable]),
    token(G.id),Prefixes=[G.query_prefix,G.describe_prefix,G.signal_prefix,G.proposal_prefix],
    maplist(prefix_valid,Prefixes),maplist(first,Prefixes,First),unique(First),
    bounded(G.queryable,64),unique(G.queryable),
    forall(member(P,G.queryable),memberchk(P,Predicates)).
first([X|_],X).

% Proofs are finite first witnesses. Each newly derived literal points only
% to already supported premises; cycles cannot invent support. All original
% observations stay in the model even when one witness is chosen.
seed(M,Proofs) :-
    get_dict(facts,M,Facts),
    findall(proof(L,W),
            (member(F,Facts),get_dict(literal,F,FL),literal(M,FL,L),
             get_dict(id,F,I),get_dict(review,F,Review),
             get_dict(evidence,F,E),get_dict(reason,F,R),
             W=_{kind:"reviewed_fact",id:I,review:Review,evidence:E,reason:R}),
            Proofs).
supported(P,L) :- memberchk(proof(L,_),P).
derive(M,P,L,Why) :-
    get_dict(rules,M,Rules),member(R,Rules),
    get_dict(head,R,Head),literal(M,Head,L), \+ supported(P,L),
    get_dict(body,R,Bodies),maplist(literal(M),Bodies,Body),
    maplist(supported(P),Body),
    maplist(witness(P),Body,Premises),
    get_dict(id,R,I),get_dict(review,R,Review),
    get_dict(evidence,R,E),get_dict(reason,R,Reason),
    Why=_{kind:"reviewed_rule",id:I,review:Review,
          evidence:E,reason:Reason,premises:Premises}.
% Proof references rather than recursively copied proof trees.
witness(P,L,W) :- memberchk(proof(L,D),P),lit_json(L,J),get_dict(id,D,I),W=_{literal:J,source:I}.
close(M,P,Final) :-
    ( once(derive(M,P,L,W)) -> close(M,[proof(L,W)|P],Final);Final=P ).
lit_json(lit(S,P,A),_{sign:S,predicate:P,args:A}).
polarity("pos","neg"). polarity("neg","pos").
present(P,L,true) :- supported(P,L),!.
present(_,_,false).
truth(true,false,"supported").
truth(false,true,"refuted").
truth(true,true,"both").
truth(false,false,"unknown").
% Each query returns the bounded full support graph; no hidden missing proof
% edges, and all source records for a literal remain inspectable.
answer(M,Q,Result) :-
    valid_model(M),literal(M,Q,L),L=lit(Sign,Pred,Args),
    polarity(Sign,Other),Opp=lit(Other,Pred,Args),
    seed(M,P),close(M,P,Final),
    present(Final,L,A),present(Final,Opp,B),truth(A,B,Truth),
    findall(_{literal:J,reason:D},(member(proof(X,D),Final),lit_json(X,J)),Graph),
    get_dict(hypotheses,M,Hs),
    findall(H,(member(H,Hs),get_dict(literal,H,HL),literal(M,HL,lit(_,Pred,Args))),Hyp),
    Result=_{truth:Truth,query:Q,hypotheses:Hyp,support_graph:Graph,
             scope:M.context,physical_status:"unknown",
             semantics:"signed_ground_horn_support_not_execution_authority"}.
