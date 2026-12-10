:- begin_tests(query_console).
:- use_module(query_console).
test(bindings) :- query("member(X,[1,2]), gate(xor,X,1,Y).",0,R),
    R.answers=[[A,B]],A.value=="1",B.value=="0".
test(all_solutions) :- query("gate(or,A,B,Y)",0,R),length(R.answers,4).
test(pages) :- query("between(1,45,X).",0,A),A.more==true,length(A.answers,20),
    query("between(1,45,X).",20,B),B.more==true,B.answers=[First|_],First=[F],F.value=="21",
    query("between(1,45,X).",40,C),C.more==false,length(C.answers,5).
test(false) :- query("fail.",0,R),R.answers==[].
test(ground_true) :- query("true.",0,R),R.answers==[[]].
test(plan) :- query("or_summary(1024,G,D,S).",0,R),R.answers=[[G,D,S]],G.value=="1023",D.value=="10",S.value=="2047".
test(infer) :- query("infer_two_input([row(0,0,0),row(1,1,1)],T).",0,R),R.answers=[[_]].
test(qualified,[fail]) :- query("system:halt.",0,_).
test(meta,[fail]) :- query("call(halt).",0,_).
test(file,[fail]) :- query("open('/etc/passwd',read,S).",0,_).
test(mutation,[fail]) :- query("assertz(x).",0,_).
test(second_term,[fail]) :- query("true. halt.",0,_).
test(variable_goal,[fail]) :- query("X.",0,_).
test(nested_execution,[fail]) :- query("member(X,[a]), X.",0,_).
test(cycle) :- query("X=[X].",0,R),R.answers==[].
test(bounded) :- query("between(1,1000000,X).",0,R),R.answers==[].
:- end_tests(query_console).
