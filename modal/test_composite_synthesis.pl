:- begin_tests(composite_synthesis).
:- use_module(composite_synthesis).

sample(R,Q,Result) :-
    R=[entry(or_v1,2,[0,1,1,1])],
    T=[0,0,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
    synthesis_request(R,demo,T,[a,b,n],limits(false,2,1000),demo_context,Q),
    Nodes=[_{id:g0,key:or_v1,args:[_{input:a},_{input:b}]},
           _{id:g1,key:or_v1,args:[_{out:g0},_{input:n}]}],
    C=_{schema:'nsr.composite_contract/1',id:demo,registry:Q.registry,nodes:Nodes,
        output:_{out:g1},context:Q.context,expected_table:T,physical_obligations:[]},
    Result=_{schema:'nsr.composite_synthesis_result/1',request:Q,status:found,
        physical_status:unknown,candidate:C,node_count:2}.

test(verify_witness) :- sample(R,Q,S),
    verify_synthesis_witness(R,Q,S,witness(N,out(g1),O)),length(N,2),length(O,8).
test(reject_wrong_output,[fail]) :- sample(R,Q,S),
    put_dict(output,S.candidate,_{out:g0},C),put_dict(candidate,S,C,Bad),
    verify_synthesis_witness(R,Q,Bad,_).
test(reject_false_status,[fail]) :- sample(R,Q,S),put_dict(status,S,budget_exhausted,Bad),
    verify_synthesis_witness(R,Q,Bad,_).
test(reject_changed_request,[fail]) :- sample(R,Q,S),put_dict(max_nodes,Q,1,Bad),
    verify_synthesis_witness(R,Bad,S,_).
test(reject_hidden_input,[fail]) :- sample(R,Q,S),
    [N0,N1]=S.candidate.nodes,put_dict(args,N0,[_{input:a},_{input:e}],B0),
    put_dict(nodes,S.candidate,[B0,N1],C),put_dict(candidate,S,C,Bad),
    verify_synthesis_witness(R,Q,Bad,_).
test(reject_constants_when_disabled,[fail]) :- sample(R,Q,S),
    [N0,N1]=S.candidate.nodes,put_dict(args,N0,[_{input:a},_{const:0}],B0),
    put_dict(nodes,S.candidate,[B0,N1],C),put_dict(candidate,S,C,Bad),
    verify_synthesis_witness(R,Q,Bad,_).
test(reject_duplicate_inputs,[fail]) :- sample(R,Q,_),
    synthesis_request(R,demo,Q.target,[a,a],limits(false,2,1000),demo_context,_).
:- end_tests(composite_synthesis).
