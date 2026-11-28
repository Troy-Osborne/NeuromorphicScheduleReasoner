:- begin_tests(patterns).
:- use_module(patterns).
leaf(N, _{kind:"leaf",name:"relay",neurons:N,input:"spike",output:"spike"}).
test(million_specialists) :- leaf(32,L), pattern_summary(_{kind:"repeat",mode:"bank",count:1000000,child:L},M), assertion(M.nodes=:=32000000), assertion(M.instances=:=1000000), assertion(M.links=:=0), assertion(M.physical=="unknown").
test(nested_chain) :- leaf(4,L), B=_{kind:"repeat",mode:"bank",count:8,child:L}, pattern_summary(_{kind:"repeat",mode:"chain",count:3,child:B},M), assertion(M.nodes=:=96), assertion(M.links=:=16), assertion(M.in_ports=:=8).
test(mismatch, [throws(error(domain_error(bounded_network_pattern,_),_))]) :- leaf(4,L), X=L.put(input,"bit"), pattern_summary(_{kind:"sequence",children:[L,X]},_).
test(incompatible_repeat,[throws(error(domain_error(bounded_network_pattern,_),_))]) :- leaf(4,L), X=L.put(output,"bit"), pattern_summary(_{kind:"repeat",mode:"chain",count:2,child:X},_).
test(backlog) :- research_frontier(T), member(R,T), R.id==recursive_scale, assertion(member(substitution,R.requires)).
:- end_tests(patterns).
