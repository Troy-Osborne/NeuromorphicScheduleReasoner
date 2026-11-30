:- begin_tests(reduction_patterns).
:- use_module(reduction_patterns).

design(_{kind:"reduction",levels:[_{op:"or",fanin:2},_{op:"and",fanin:2}]}).
test(summary) :- design(D), reduction_summary(D,M),
    assertion(M.instances=:=7), assertion(M.in_ports=:=4), assertion(M.links=:=6).
test(graph) :- design(D), reduction_graph(D,G),
    assertion(G.inputs==["l0_0","l0_1","l0_2","l0_3"]),
    assertion(G.output=="l2_0"),length(G.edges,6),length(G.modules,7).
test(probe) :- design(D), reduction_probe(D,R),
    assertion(R.coverage=="exhaustive"), assertion(R.total=:=32),
    assertion(R.matched=:=32), assertion(R.physical=="unknown"),
    member(Row,R.rows), Row.inputs==[1,1,1,1], Row.arm=="cut", !,
    assertion(Row.observed=:=0).
test(majority) :- D=_{kind:"reduction",levels:[_{op:"majority",fanin:3}]},
    reduction_probe(D,R), assertion(R.matched=:=16),
    member(Row,R.rows),Row.inputs==[1,0,1],Row.arm=="live",!,
    assertion(Row.observed=:=1).
test(large_lazy) :- length(L,6),maplist(=(_{op:"or",fanin:8}),L),
    reduction_summary(_{kind:"reduction",levels:L},M),
    assertion(M.in_ports=:=262144), assertion(M.instances=:=299593).
test(limit,[throws(error(resource_error(reduction_expansion_limit),_))]) :-
    length(L,5),maplist(=(_{op:"or",fanin:8}),L),
    reduction_graph(_{kind:"reduction",levels:L},_).
test(invalid,[throws(error(domain_error(bounded_reduction,_),_))]) :-
    reduction_summary(_{kind:"reduction",levels:[_{op:"execute",fanin:2}]},_).
test(compile_wrong_kind,[throws(error(domain_error(reduction_design,_),_))]) :-
    reduction_graph(_{kind:"repeat"},_).
test(probe_wrong_kind,[throws(error(domain_error(reduction_design,_),_))]) :-
    reduction_probe(_{kind:"repeat"},_).
:- end_tests(reduction_patterns).
