:- begin_tests(workbench).
:- use_module(workbench).
:- use_module(research_goals).
test(goal_agenda_order_and_fields) :-
    research_goals(Goals), maplist(goal_id, Goals, Ids),
    assertion(Ids == ["G0","G1","G2","G3","G4","G5","G6","G7"]),
    forall(member(G,Goals), (G.question \== "", G.acceptance \== "", G.next \== "")).
goal_id(G, I) :- I = G.id.
test(probe_option_appears) :- available(composites, _{unprobed:["pair"]}, probe).
test(probe_option_disappears,[fail]) :- available(composites, _{unprobed:[]}, probe).
test(queue_available) :- available(experiments, _{}, push).
:- end_tests(workbench).
