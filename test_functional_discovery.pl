:- use_module(library(plunit)).
:- use_module(library(http/json)).
:- use_module(functional_discovery).
:- begin_tests(functional_discovery).

test(all_boolean_tables) :-
    consistent_hypotheses([], H), length(H,16), sort(H,U), length(U,16).
test(first_experiment_balanced) :-
    once(next_experiment([],input(0,0),partition(8,8))).
test(adaptive_experiment_balanced) :-
    once(next_experiment([row(0,0,0)],input(0,1),partition(4,4))).
test(xor_identified) :-
    classify_rows([row(0,0,0),row(0,1,1),row(1,0,1),row(1,1,0)],
                  identified(table(0,1,1,0))).
test(partial_not_identified) :-
    classify_rows([row(0,0,0)],unresolved(H)), length(H,8).
test(conflicting_observations) :-
    classify_rows([row(0,0,0),row(0,0,1)],inconsistent).
test(inconsistent_no_experiment, [fail]) :-
    next_experiment([row(0,0,0),row(0,0,1)],_,_).
test(identified_no_experiment, [fail]) :-
    next_experiment([row(0,0,0),row(0,1,1),row(1,0,1),row(1,1,0)],_,_).
test(nonbinary_rejected,[error(domain_error(boolean_rows,_))]) :-
    classify_rows([row(0,0,2)],_).
test(summary_without_raw_trials_cannot_classify, [fail]) :-
    Summary = _{schema:"functional_discovery_v0", protocol:"held_carrier_v0",
        candidates:[_{id:"c01", intervention_changes:_{}, stable_rows:[
            _{a:0,b:0,y:0}, _{a:0,b:1,y:0}, _{a:1,b:0,y:0}, _{a:1,b:1,y:1}]}]},
    tmp_file(json, Path),
    setup_call_cleanup(
        setup_call_cleanup(open(Path, write, Stream), json_write_dict(Stream, Summary), close(Stream)),
        read_pilot(Path, _),
        delete_file(Path)).
:- end_tests(functional_discovery).
