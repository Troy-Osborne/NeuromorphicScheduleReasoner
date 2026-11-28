:- begin_tests(counterfactual_rows).
:- use_module(counterfactual_rows).

hypotheses([h(0,[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]),
            h(1,[0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1]),
            h(2,[0,0,0,0,0,0,0,0,0,0,0,0,0,0,1,1])]).
test(equal_tables_not_distinguishable) :- hypotheses(H),row_coverage(H,[],2,2).
test(one_row_separates_all) :- hypotheses(H),row_coverage(H,[14],2,0).
test(uninformative_row) :- hypotheses(H),row_coverage(H,[0],2,2).
test(reject_duplicate_rows,[fail]) :- hypotheses(H),row_coverage(H,[14,14],_,_).
test(reject_duplicate_ids,[fail]) :- hypotheses([A|_]),row_coverage([A,A],[],_,_).
:- end_tests(counterfactual_rows).
