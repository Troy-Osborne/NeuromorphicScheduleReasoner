:- module(rigid_worlds, [new_world/2, world_key/2, world_valid/1,
    entity_id/3, entity_revision/3, transition/3, truth_table/3,
    graph_spec/3]).
:- use_module(library(lists)).

% All objects are immutable ground terms. Root is a caller-assigned unique namespace.
% Identity is the root and the birth event's complete action path, not a slot,
% current gate name, function, or revision. Only transition/3 creates descendants.
new_world(Root, world(Root, [], [], [], [])) :- atom(Root), Root \== ''.
world_key(world(Root, Path, _, _, _), world_id(Root,Path)).
entity_id(world(_,_,Nodes,_,_), Name, Id) :- member(node(Id,Name,_,_,_,_),Nodes).
entity_revision(world(_,_,Nodes,_,_), Id, Rev) :- member(node(Id,_,Rev,_,_,_),Nodes).

arity(and,2). arity(or,2). arity(xor,2). arity(not,1).
input(a). input(b). input(n). input(e).
bit(0). bit(1).
unique(Xs) :- sort(Xs,S), same_length(Xs,S).
valid_id(Root,Path,entity(Root,Birth)) :- Birth = [_|_], is_list(Birth), append(Birth,_,Path).
valid_ref(input(X),_) :- input(X).
valid_ref(const(X),_) :- bit(X).
valid_ref(ref(Id),Ids) :- memberchk(Id,Ids).
valid_node(Root,Path,node(Id,Name,Rev,Op,Args,Parent),Ids,All) :-
    valid_id(Root,Path,Id), atom(Name), Name \== '', integer(Rev), Rev>=0,
    arity(Op,N), is_list(Args), length(Args,N), maplist(ref_in(Ids),Args),
    (Parent == none ; memberchk(Parent,All), Parent \== Id).
ref_in(Ids,R) :- valid_ref(R,Ids).

% Topologically reorder an arbitrary acyclic graph. No self or dangling edges.
order_nodes([],_,[]) :- !.
order_nodes(Nodes,Known,[N|Rest]) :-
    select(N,Nodes,Pending), N=node(Id,_,_,_,Args,_),
    maplist(ref_in(Known),Args), !,
    order_nodes(Pending,[Id|Known],Rest).

world_valid(W) :-
    ground(W), W=world(Root,Path,Nodes,Outputs,Retired), atom(Root), Root\=='',
    is_list(Path), is_list(Nodes), is_list(Outputs), is_list(Retired),
    length(Nodes,N), N=<16, length(Path,D), D=<32,
    findall(Id,member(node(Id,_,_,_,_,_),Nodes),Ids), same_length(Ids,Nodes),
    findall(Name,member(node(_,Name,_,_,_,_),Nodes),Names), unique(Names),
    append(Ids,Retired,All), unique(All), maplist(valid_id(Root,Path),All),
    forall(member(Node,Nodes), valid_node(Root,Path,Node,Ids,All)),
    order_nodes(Nodes,[],_),
    findall(Name,member(output(Name,_),Outputs),OutNames), same_length(OutNames,Outputs), unique(OutNames),
    forall(member(output(Name,Ref),Outputs),(atom(Name),Name\=='',valid_ref(Ref,Ids))).

% Names are local handles for action construction only. Stored edges use IDs.
resolve(_,input(X),input(X)) :- input(X).
resolve(_,const(X),const(X)) :- bit(X).
resolve(Nodes,named(Name),ref(Id)) :- memberchk(node(Id,Name,_,_,_,_),Nodes).
resolve(Nodes,ref(Id),ref(Id)) :- memberchk(node(Id,_,_,_,_,_),Nodes).

transition(W,Action,Next) :-
    ground(Action), world_valid(W), W=world(Root,Path,Nodes,Out,Retired),
    append(Path,[Action],NewPath), NewId=entity(Root,NewPath),
    apply_action(Action,NewId,Nodes,Out,Retired,N1,O1,R1),
    order_nodes(N1,[],Ordered),
    Next=world(Root,NewPath,Ordered,O1,R1), world_valid(Next), !.

apply_action(add(Name,Op,Args),Id,N,O,R,N1,O,R) :-
    atom(Name), \+ memberchk(node(_,Name,_,_,_,_),N),
    is_list(Args), maplist(resolve(N),Args,Resolved),
    append(N,[node(Id,Name,0,Op,Resolved,none)],N1).
apply_action(fork(Parent,Name),Id,N,O,R,N1,O,R) :-
    memberchk(node(Parent,_,_,Op,Args,_),N), atom(Name),
    \+ memberchk(node(_,Name,_,_,_,_),N),
    append(N,[node(Id,Name,0,Op,Args,Parent)],N1).
apply_action(rewrite(Id,Op,Args),_,N,O,R,[node(Id,Name,V1,Op,A1,Parent)|Rest],O,R) :-
    select(node(Id,Name,V,Old,A,Parent),N,Rest), is_list(Args),
    maplist(resolve(N),Args,A1), (Old\==Op ; A\==A1), V1 is V+1.
apply_action(prune(Id),_,N,O,R,Rest,O,[Id|R]) :-
    select(node(Id,_,_,_,_,_),N,Rest),
    \+ (member(node(_,_,_,_,Args,_),Rest),memberchk(ref(Id),Args)),
    \+ memberchk(output(_,ref(Id)),O).
apply_action(expose(Name,Ref),_,N,O,R,N,[output(Name,Resolved)|Rest],R) :-
    atom(Name), resolve(N,Ref,Resolved),
    (select(output(Name,Old),O,Rest) -> Old\==Resolved ; Rest=O).
apply_action(hide(Name),_,N,O,R,N,Rest,R) :- select(output(Name,_),O,Rest).

value(input(X),Env,_,V) :- memberchk(X-V,Env).
value(const(V),_,_,V).
value(ref(Id),_,Values,V) :- memberchk(Id-V,Values).
val(Env,Values,Ref,V) :- value(Ref,Env,Values,V).
operation(and,[A,B],V) :- V is A*B.
operation(or,[A,B],V) :- V is max(A,B).
operation(xor,[A,B],V) :- V is (A+B) mod 2.
operation(not,[A],V) :- V is 1-A.
eval_nodes([],_,Values,Values).
eval_nodes([node(Id,_,_,Op,Args,_)|Ns],Env,Values,Result) :-
    maplist(val(Env,Values),Args,Bits), operation(Op,Bits,V),
    eval_nodes(Ns,Env,[Id-V|Values],Result).
row([a-A,b-B,n-N,e-E]) :- bit(A),bit(B),bit(N),bit(E).
truth_table(W,Output,Table) :-
    world_valid(W), W=world(_,_,Nodes,Outputs,_),
    member(output(Output,Ref),Outputs), order_nodes(Nodes,[],Ordered),
    findall(V,(row(Env),eval_nodes(Ordered,Env,[],Values),value(Ref,Env,Values,V)),Table),
    length(Table,16).

% Wire-format graph uses local g0,g1,... handles only; rigid IDs are recorded
% separately as strings. Never interpret an ID as a Python expression.
term_string_safe(T,S) :- term_string(T,S,[quoted(true),numbervars(true)]).
handle_map(Nodes,Map) :- findall(Id-H,(nth0(I,Nodes,node(Id,_,_,_,_,_)),format(atom(H),'g~d',[I])),Map).
wire(_,input(X),X).
wire(_,const(X),H) :- atom_number(H,X).
wire(Map,ref(Id),H) :- memberchk(Id-H,Map).
node_spec(Map,node(Id,Name,Rev,Op,Args,Parent),Dict) :-
    memberchk(Id-H,Map), maplist(wire(Map),Args,Wires),
    term_string_safe(Id,Identity),term_string_safe(Parent,Lineage),
    Dict=_{handle:H, name:Name, rigid_id:Identity, revision:Rev, op:Op, args:Wires, parent:Lineage}.
graph_spec(W,Output,Dict) :-
    truth_table(W,Output,Table), W=world(_,_,Nodes,Outputs,_),
    order_nodes(Nodes,[],Ordered),handle_map(Ordered,Map),
    maplist(node_spec(Map),Ordered,Specs),memberchk(output(Output,Ref),Outputs),wire(Map,Ref,H),
    world_key(W,Key),term_string_safe(Key,WorldString),
    Dict=_{world:WorldString,nodes:Specs,output:H,expected_table:Table}.
