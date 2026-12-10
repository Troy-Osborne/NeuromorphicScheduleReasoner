:- module(query_console,[query/3]).
:- use_module(library(time)).
:- use_module(library(lists)).
:- use_module(library(solution_sequences)).
:- use_module('../microcircuit_reasoner',[]).
:- use_module('../research/audio_composite',[]).

% An explicit data-only goal grammar; never call a term supplied by HTTP.
% No module qualification, meta-calls, I/O, directives, mutation, or consult.
query(Text,Offset,Reply) :-
    string(Text), string_length(Text,N), between(1,2048,N),
    integer(Offset), between(0,100,Offset),
    call_with_time_limit(2,
        (parse(Text,Goal,Names),
         compile(Goal,Safe),
         Count is Offset+21,
         call_with_inference_limit(once(findnsols(Count,Row,
             (call(Safe), bindings(Names,Row)),Rows)),1000000,Limit),
         (Limit == inference_limit_exceeded -> throw(error(resource_error(inferences),_));true),
         page(Rows,Offset,Page,More),
         Reply=_{schema:"nsr.query_receipt/1",scope:"read_only_symbolic",
                 query:Text,offset:Offset,answers:Page,more:More,
                 execution_authority:"none"})), !.
% Kept separate so deterministic pages are replayed, not a live server session.
page(Rows,Offset,Page,More) :-
    length(Rows,N), Skip is min(N,Offset),
    length(Prefix,Skip), append(Prefix,Tail,Rows),
    (length(Page,20),append(Page,[_|_],Tail),Offset<100 -> More=true
    ; length(Tail,L), K is min(20,L),length(Page,K),append(Page,_,Tail),More=false).

parse(Text,Goal,Names) :-
    string_codes(Text,C), reverse(C,R),drop_space(R,Trim),
    (Trim=[46|_] -> Source=Text ; string_concat(Text,"\n.",Source)),
    setup_call_cleanup(open_string(Source,S),
      (read_term(S,T,[variable_names(Names),syntax_errors(error),quasi_quotations(QQ),module(query_console)]),
       QQ==[],read_term(S,End,[syntax_errors(error),quasi_quotations(Q2),module(query_console)]),
       End==end_of_file,Q2==[]),close(S)),
    (nonvar(T),T=(?- G) -> Goal=G ; Goal=T),
    acyclic_term(Goal),length(Names,V),V=<16,
    nonvar(Goal).
drop_space([C|Cs],R) :- code_type(C,space),!,drop_space(Cs,R).
drop_space(R,R).

compile(G,Safe) :-
    nonvar(G), compile_known(G,Safe), !.
compile_known((A,B),(GA,GB)) :- compile(A,GA),compile(B,GB).
compile_known((A;B),(GA;GB)) :- compile(A,GA),compile(B,GB).
compile_known(true,true).
compile_known(fail,fail).
compile_known(A=B,unify_with_occurs_check(A,B)) :- data(A),data(B).
compile_known(member(X,L),finite_member(X,L)) :- data(X),data(L).
compile_known(between(A,B,X),finite_between(A,B,X)) :- maplist(data,[A,B,X]).
compile_known(length(L,N),finite_length(L,N)) :- data(L),data(N).
compile_known(infer_two_input(R,T),infer(R,T)) :- data(R),data(T).
compile_known(rewrite_verdict(A,B,V),rewrite(A,B,V)) :- maplist(data,[A,B,V]).
compile_known(or_summary(W,G,D,S),summary(W,G,D,S)) :- maplist(data,[W,G,D,S]).
compile_known(or_plan(W,Nodes),small_plan(W,Nodes)) :- data(W),data(Nodes).
compile_known(gate(Op,A,B,Y),gate_value(Op,A,B,Y)) :- maplist(data,[Op,A,B,Y]).

data(X) :- var(X),!.
data(X) :- integer(X),!,between(-1000000,1000000,X).
data(X) :- atom(X),!,atom_length(X,N),N=<128.
data(X) :- string(X),!,string_length(X,N),N=<128.
data(X) :- is_list(X),!,length(X,N),N=<128,maplist(data,X).
data(row(A,B,C)) :- maplist(data,[A,B,C]).

finite_member(X,L) :- ground(L),is_list(L),length(L,N),N=<128,member(X,L).
finite_between(A,B,X) :- integer(A),integer(B),between(-10000,10000,A),
    between(-10000,10000,B),B-A=<1024,between(A,B,X).
finite_length(L,N) :- ground(L),is_list(L),length(L,N),N=<128.
infer(R,T) :- ground(R),is_list(R),length(R,N),N=<16,microcircuit_reasoner:infer_two_input(R,T).
rewrite(A,B,V) :- ground(A),ground(B),is_list(A),is_list(B),length(A,N),N=<128,
    microcircuit_reasoner:rewrite_verdict(A,B,V).
summary(W,G,D,S) :- integer(W),audio_composite:plan(W,P),
    length(P.nodes,G),D=P.depth,S is 2*W-1.
small_plan(W,Nodes) :- integer(W),between(2,32,W),audio_composite:plan(W,P),
    maplist(gate_term,P.nodes,Nodes).
gate_term(D,gate(D.id,D.left,D.right)).
gate_value(Op,A,B,Y) :- member(Op,[and,or,xor]),member(A,[0,1]),member(B,[0,1]),
    (Op==and -> Y is A*B ; Op==or -> Y is max(A,B) ; Y is (A+B) mod 2).

bindings(Names,Row) :-
    copy_term(Names,Copy),numbervars(Copy,0,_),maplist(binding,Copy,Row).
binding(Name=Value,_{name:Name,value:Display}) :-
    term_string(Value,S,[quoted(true),numbervars(true),max_depth(20)]),
    string_length(S,N),
    (N=<1024 -> Display=S ; sub_string(S,0,1024,_,Part),string_concat(Part,"…",Display)).
