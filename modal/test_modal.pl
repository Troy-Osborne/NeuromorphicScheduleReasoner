:- begin_tests(nsr_modal).
:- use_module(rigid_worlds).
:- use_module(modal_logic).
:- use_module(modal_planner).

base(W,Id) :- new_world(test,W0),transition(W0,add(g,or,[input(a),input(b)]),W1),
    entity_id(W1,g,Id),transition(W1,expose(y,named(g)),W).

test(rigid_identity_contingent_function) :- base(W,Id),
    transition(W,rewrite(Id,xor,[input(a),input(b)]),V),
    entity_id(V,g,Id),entity_revision(W,Id,0),entity_revision(V,Id,1),
    truth_table(W,y,A),truth_table(V,y,B),A\==B.
test(fork_has_distinct_identity_and_lineage) :- base(W,Id),transition(W,fork(Id,copy),V),
    entity_id(V,copy,Child),Child\==Id,V=world(_,_,Ns,_,_),memberchk(node(Child,copy,0,or,_,Id),Ns),
    truth_table(W,y,T),truth_table(V,y,T).
test(pruned_label_never_reuses_identity) :- base(W,Id),transition(W,hide(y),V),
    transition(V,prune(Id),P),transition(P,add(g,or,[input(a),input(b)]),Q),
    entity_id(Q,g,New),New\==Id,\+entity_revision(Q,Id,_).
test(branch_births_distinct) :- base(W,Id),transition(W,fork(Id,copy),A),
    transition(W,hide(y),V),transition(V,fork(Id,copy),B),entity_id(A,copy,X),entity_id(B,copy,Y),X\==Y.
test(reject_referenced_prune,[fail]) :- base(W,Id),transition(W,prune(Id),_).
test(reject_cycle,[fail]) :- base(W,Id),transition(W,rewrite(Id,not,[ref(Id)]),_).
test(reject_dangling,[fail]) :- new_world(test,W),transition(W,add(g,not,[named(missing)]),_).
test(reject_nonground_action,[fail]) :- new_world(test,W),transition(W,add(_,not,[input(a)]),_).
test(unknown_is_not_false) :- M=model([w],[],[],[]),evaluate(M,w,atom(p),unknown),evaluate(M,w,not(atom(p)),unknown).
test(bound_unknown_does_not_match_false_conjunction,[fail]) :-
    M=model([w],[],[],[]),evaluate(M,w,and(bottom,atom(p)),unknown).
test(bound_unknown_does_not_match_true_disjunction,[fail]) :-
    M=model([w],[],[],[]),evaluate(M,w,or(top,atom(p)),unknown).
test(open_relation_witness_and_unknown) :- M=model([w,v],[edge(w,a,v)],[],[fact(v,p,true)]),
    evaluate(M,w,diamond(a,atom(p)),true),evaluate(M,w,box(a,atom(p)),unknown).
test(closed_relation_necessity) :- M=model([w,v],[edge(w,a,v)],[closed(w,a)],[fact(v,p,true)]),
    evaluate(M,w,box(a,atom(p)),true),evaluate(M,w,executable_box(a,atom(p)),true).
test(empty_relation_vacuity) :- M=model([w],[],[closed(w,a)],[]),
    evaluate(M,w,box(a,atom(p)),true),evaluate(M,w,executable_box(a,atom(p)),false),evaluate(M,w,diamond(a,atom(p)),false).
test(contradiction_rejected,[fail]) :- valid_model(model([w],[],[],[fact(w,p,true),fact(w,p,false)])).
test(counterexample_in_open_relation) :- M=model([w,v],[edge(w,a,v)],[],[fact(v,p,false)]),evaluate(M,w,box(a,atom(p)),false).
test(minimal_plan_and_bounds) :- new_world(test,W),
    findall(Y,(between(0,1,A),between(0,1,B),between(0,1,N),between(0,1,_E),Y is max(A,B)*N),T),
    Acts=[add(g,or,[input(a),input(b)]),add(h,and,[named(g),input(n)]),expose(y,named(h))],
    plan(W,Acts,table(y,T),2,100,not_found_within_bound),
    plan(W,Acts,table(y,T),3,1,budget_exhausted),
    plan(W,Acts,table(y,T),3,100,found(P,V)),length(P,3),truth_table(V,y,T).
test(wire_export) :- base(W,_),graph_spec(W,y,G),get_dict(output,G,g0),get_dict(nodes,G,[N]),get_dict(op,N,or),get_dict(args,N,[a,b]),get_dict(expected_table,G,T),truth_table(W,y,T).
test(derived_frame_not_asserted) :- base(W,Id),world_key(W,K),truth_table(W,y,T),
    A=rewrite(Id,xor,[input(a),input(b)]),B=fork(Id,copy),C=prune(Id),P=table(y,T),
    immediate_model(W,[A,B,C],[P,exists(Id)],M),valid_model(M),
    evaluate(M,K,diamond(A,not(atom(P))),true),
    evaluate(M,K,executable_box(B,atom(P)),true),
    evaluate(M,K,executable_box(A,atom(exists(Id))),true),
    evaluate(M,K,executable_box(C,top),false).
:- end_tests(nsr_modal).

:- begin_tests(discovery_trial_lookup).
:- use_module(discovery_registry).

trial_report(Report) :-
    T = trial{seed:0, amplitude:0.4, arm:live, a:0, b:1, y:0},
    U = T.put(_{seed:1, y:1}),
    Report = report{schema:'nsr.discovery_trials/1', artifact_sha256:fixture,
                    sources:_{}, context:_{protocol:fixture}, decoder:_{threshold:0.02},
                    trials:[row{candidate:c03, weights:[1,1], trial:T},
                            row{candidate:c03, weights:[1,1], trial:U}]}.

test(enumerate_distinct_seeds) :-
    trial_report(R),
    findall(Seed-Bit, discovery_trial(R, trial(c03,Seed,0.4,live,0,1), Bit, _),
            [0-0,1-1]).

test(missing_context, [fail]) :-
    trial_report(R), discovery_trial(R, trial(c03,0,0.85,live,0,1), _, _).

test(trace_selected_trial) :-
    trial_report(R),
    once(discovery_trial(R, trial(c03,1,0.4,live,0,1), 1, W)),
    W.artifact_sha256 == fixture, W.trial.seed == 1, W.decoder.threshold =:= 0.02.

:- end_tests(discovery_trial_lookup).
