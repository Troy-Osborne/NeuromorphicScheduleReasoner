:- begin_tests(workbench).
:- use_module(workbench).
test(probe_option_appears) :- available(composites, _{unprobed:["pair"]}, probe).
test(probe_option_disappears,[fail]) :- available(composites, _{unprobed:[]}, probe).
test(queue_available) :- available(experiments, _{}, push).
:- end_tests(workbench).
