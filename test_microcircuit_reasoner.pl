:- use_module(library(plunit)).
:- use_module(microcircuit_reasoner).
:- begin_tests(microcircuit_reasoner).

test(all_tables) :- infer_two_input([],T), length(T,16).
test(and) :- infer_two_input([row(0,0,0),row(0,1,0),row(1,0,0),row(1,1,1)],[[0,0,0,1]]).
test(contradiction) :- infer_two_input([row(0,0,0),row(0,0,1)],[]).
test(guarded_insertion) :-
    guarded_extension([0,0,0,1],
        [0,0,0,0, 0,0,0,1, 0,0,0,0, 1,1,1,0],
        [0,0,0,1],[7,15]).
test(rejects_context_leak,[fail]) :-
    guarded_extension([0,0,0,1],
        [0,0,0,0, 0,0,1,1, 0,0,0,0, 1,1,1,0],
        [0,0,0,1],_).
test(rewrite_equivalent) :- rewrite_verdict([0,0,0,1],[0,0,0,1],equivalent).
test(rewrite_changed) :- rewrite_verdict([0,0,0,1],[0,1,0,1],changed).
test(reject_unknown) :- rewrite_verdict([0,X],[0,1],invalid), var(X).

:- end_tests(microcircuit_reasoner).
