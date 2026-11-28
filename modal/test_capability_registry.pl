:- begin_tests(capability_registry).
:- use_module(rigid_worlds).
:- use_module(capability_registry).

base(W) :- new_world(contract_test,W0),transition(W0,add(g,or,[input(a),input(b)]),W1),
    transition(W1,expose(y,named(g)),W).

test(derive_ordered_contract) :- base(W),derive_specialist(W,y,[a,b],entry(_,2,[0,1,1,1])).
test(omitted_dependency_rejected,[fail]) :- base(W),derive_specialist(W,y,[a],_).
test(rewrite_changes_world_key) :- base(W),entity_id(W,g,Id),
    transition(W,rewrite(Id,xor,[input(a),input(b)]),V),
    derive_specialist(W,y,[a,b],entry(K,2,[0,1,1,1])),
    derive_specialist(V,y,[a,b],entry(L,2,[0,1,1,0])),K\==L.
test(reordered_noncommutative_interface) :- new_world(reorder,W0),
    transition(W0,add(g,not,[input(b)]),W1),transition(W1,add(h,and,[input(a),named(g)]),W2),
    transition(W2,expose(y,named(h)),W),derive_specialist(W,y,[b,a],entry(_,2,[0,1,0,0])).
test(composition_and_obligations) :- R=[entry(or_v1,2,[0,1,1,1]),entry(and_v1,2,[0,0,0,1])],
    N=[instance(g,or_v1,[input(a),input(b)]),instance(h,and_v1,[out(g),input(n)])],
    predict_composite(R,N,out(h),[0,0,0,0,0,0,1,1,0,0,1,1,0,0,1,1],symbolic_exact),
    physical_obligations(R,N,out(h),test_context,O),length(O,8).
test(reject_duplicate_contract,[fail]) :- registry_valid([entry(k,1,[0,1]),entry(k,1,[1,0])]).
test(reject_cycle,[fail]) :- predict_composite([entry(k,1,[0,1])],[instance(g,k,[out(g)])],out(g),_,_).
test(reject_wrong_arity,[fail]) :- predict_composite([entry(k,2,[0,0,0,1])],[instance(g,k,[input(a)])],out(g),_,_).
test(arbitrary_truth_table) :- R=[entry(implication,2,[1,1,0,1])],
    predict_composite(R,[instance(g,implication,[input(a),input(b)])],out(g),
        [1,1,1,1,1,1,1,1,0,0,0,0,1,1,1,1],symbolic_exact).
:- end_tests(capability_registry).
