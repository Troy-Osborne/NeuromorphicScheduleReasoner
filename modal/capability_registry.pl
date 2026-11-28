:- module(capability_registry, [derive_specialist/4, registry_valid/1,
    predict_composite/5, physical_obligations/5, write_composite_request/7]).
:- use_module(rigid_worlds).
:- use_module(library(lists)).
:- use_module(library(http/json)).

% Exact symbolic contracts, not physical guarantees. A derived key includes the
% entire world history and ordered input interface, since upstream rewrites can
% change a specialist's output without changing its local node revision.
bit(0). bit(1).
port(a). port(b). port(n). port(e).
unique(Xs) :- sort(Xs,S),same_length(Xs,S).
assignment([],[]).
assignment([P|Ps],[P-B|Bs]) :- bit(B),assignment(Ps,Bs).
project([],_,[]).
project([P|Ps],Env,[P-B|Bs]) :- memberchk(P-B,Env),project(Ps,Env,Bs).

% Reject any omitted input on which the output actually depends. A truth table
% is defined in the specified port order, with the first input most significant.
derive_specialist(W,Output,Ports,entry(key(K,Output,Ports),Arity,Table)) :-
    ground([W,Output,Ports]), is_list(Ports), length(Ports,Arity),between(0,4,Arity),
    unique(Ports),maplist(port,Ports),truth_table(W,Output,Full),world_key(W,K),
    findall(Env,assignment([a,b,n,e],Env),Envs),
    findall(Bits,assignment(Ports,Bits),Rows),
    maplist(reduced_row(Ports,Envs,Full),Rows,Table).
reduced_row(Ports,Envs,Full,Row,B) :-
    findall(V,(nth0(I,Envs,Env),project(Ports,Env,Row),nth0(I,Full,V)),Vs),
    sort(Vs,[B]).

registry_valid(R) :- ground(R),is_list(R),length(R,N),N=<128,
    maplist(entry_valid,R),findall(K,member(entry(K,_,_),R),Keys),unique(Keys).
entry_valid(entry(K,A,T)) :- ground(K),integer(A),between(0,4,A),
    is_list(T),L is 2^A,length(T,L),maplist(bit,T).

valid_wire(input(P),_) :- port(P).
valid_wire(const(B),_) :- bit(B).
valid_wire(out(Id),Known) :- memberchk(Id,Known).
valid_wires(Known,Args) :- is_list(Args),maplist(wire_in(Known),Args).
wire_in(Known,W) :- valid_wire(W,Known).
valid_nodes([],_,Known,Known).
valid_nodes([instance(Id,K,Args)|Ns],R,Known,All) :-
    atom(Id),Id\=='',\+memberchk(Id,Known),memberchk(entry(K,A,_),R),
    valid_wires(Known,Args),length(Args,A),valid_nodes(Ns,R,[Id|Known],All).
composite_valid(R,Nodes,Out) :- registry_valid(R),ground([Nodes,Out]),
    is_list(Nodes),length(Nodes,N),N=<32,valid_nodes(Nodes,R,[],Known),valid_wire(Out,Known).

wire_value(input(P),Env,_,B) :- memberchk(P-B,Env).
wire_value(const(B),_,_,B).
wire_value(out(Id),_,Values,B) :- memberchk(Id-B,Values).
wire_val(Env,Values,W,B) :- wire_value(W,Env,Values,B).
index([],I,I).
index([B|Bs],I,J) :- I1 is I*2+B,index(Bs,I1,J).
run_nodes([],_,_,Values,Values).
run_nodes([instance(Id,K,Args)|Ns],R,Env,Values,Final) :-
    memberchk(entry(K,_,Table),R),maplist(wire_val(Env,Values),Args,Bits),
    index(Bits,0,I),nth0(I,Table,B),run_nodes(Ns,R,Env,[Id-B|Values],Final).

% All sixteen four-port assignments, lexicographic a,b,n,e. No assertion of
% learned physical behaviour; the model predicts by total deterministic tables.
predict_composite(R,Nodes,Out,Table,symbolic_exact) :-
    composite_valid(R,Nodes,Out),
    findall(B,(assignment([a,b,n,e],Env),run_nodes(Nodes,R,Env,[],Values),
        wire_value(Out,Env,Values,B)),Table),length(Table,16).

% Obligations are intentionally unsatisfied here. Even if a specialist has a
% valid physical implementation elsewhere, actual instance state, interface,
% fanout, input history and composite-level behaviour need scoped evidence.
physical_obligations(R,Nodes,Out,Context,Obligations) :-
    composite_valid(R,Nodes,Out),ground(Context),
    findall(require_instance(Id,K,Context),member(instance(Id,K,_),Nodes),Instances),
    findall(require_binding(W,Id,Port,Context),
        (member(instance(Id,_,Args),Nodes),nth0(Port,Args,W)),Bindings),
    append([Instances,Bindings,[require_output(Out,Context),
        require_joint_behaviour(Nodes,Out,Context)]],Obligations).

% Export for independent Python evaluation. Key terms are opaque strings, not
% executable source. The request contains full tables, not just labels.
key_string(K,S) :- term_string(K,S,[quoted(true),numbervars(true)]).
entry_json(entry(K,A,T),_{key:S,arity:A,table:T}) :- key_string(K,S).
wire_json(input(P),_{input:P}).
wire_json(const(B),_{const:B}).
wire_json(out(Id),_{out:Id}).
node_json(instance(Id,K,Args),_{id:Id,key:S,args:Wires}) :-
    key_string(K,S),maplist(wire_json,Args,Wires).
write_composite_request(Path,Id,R,Nodes,Out,Context,Table) :-
    atom(Path),atom(Id),predict_composite(R,Nodes,Out,Table,symbolic_exact),
    physical_obligations(R,Nodes,Out,Context,Obligations),
    maplist(entry_json,R,Entries),maplist(node_json,Nodes,Specs),wire_json(Out,O),
    key_string(Context,C),maplist(key_string,Obligations,Ob),\+exists_file(Path),
    setup_call_cleanup(open(Path,write,Stream,[encoding(utf8)]),
        json_write_dict(Stream,_{schema:'nsr.composite_contract/1',id:Id,registry:Entries,
           nodes:Specs,output:O,expected_table:Table,context:C,physical_obligations:Ob}),close(Stream)).
