:- module(modal_demo,[demo/1]).
:- use_module(rigid_worlds).
:- use_module(modal_planner).
:- use_module(modal_logic).

% OR then AND with N, ignores E. The catalogue is finite and ground.
demo(Path) :-
    new_world(demo_001,W0),
    findall(Y,(between(0,1,A),between(0,1,B),between(0,1,N),between(0,1,_E),Y is max(A,B)*N),Target),
    Actions=[add(or1,or,[input(a),input(b)]),
             add(and1,and,[named(or1),input(n)]),expose(y,named(and1))],
    plan(W0,Actions,table(y,Target),3,100,found(Plan,W1)),
    entity_id(W1,or1,Id),
    transition(W1,rewrite(Id,xor,[input(a),input(b)]),W2),
    transition(W1,fork(Id,or_copy),W3),
    Rewrite=rewrite(Id,xor,[input(a),input(b)]), Fork=fork(Id,or_copy),
    world_key(W1,K1),Goal=table(y,Target),
    immediate_model(W1,[Rewrite,Fork],[Goal,exists(Id)],M),
    evaluate(M,K1,diamond(Rewrite,not(atom(Goal))),true),
    evaluate(M,K1,executable_box(Fork,atom(Goal)),true),
    evaluate(M,K1,executable_box(Rewrite,atom(exists(Id))),true),
    writeln(Plan),
    write_request(Path,demo_001,[variant(intact,W1,y),variant(rewrite_xor,W2,y),variant(fork_copy,W3,y)]).
