:- module(research_strategy,[recommendations/2, next_action/2, strategy_cli/0, overnight_cli/0]).
:- use_module(library(http/json)).
:- use_module(library(lists)).

% Adapted from the owner-provided strategy.pl, 30 November 2026.
% No dynamic context, generated Prolog source, or arbitrary executable action.
% Confidence is a subjective preregistered forecast, not calibrated evidence.
rule(r01,120,[unknown(unit_tests)],run,unit_tests,pass,0.90,
     "Establish a baseline before other diagnostics.").
rule(r02,115,[holds(unit_tests,fail)],gate,fix_unit_tests,none,0.95,
     "Investigate failing or incomplete Python tests.").
rule(r03,110,[holds(unit_tests,pass),unknown(prolog_tests)],run,prolog_tests,pass,0.85,
     "Run the independent symbolic suite.").
rule(r04,105,[holds(prolog_tests,fail)],gate,fix_prolog_tests,none,0.95,
     "Stop until symbolic tests pass.").
rule(r05,90,[holds(prolog_tests,pass),unknown(cli_readonly)],run,cli_readonly,pass,0.90,
     "Check the stateless component CLI; do not open the live database.").
rule(r06,80,[holds(cli_readonly,pass),unknown(modal_example)],run,modal_example,match,0.80,
     "Compare the modal reference predictions with the returned tables.").
rule(r11,75,[holds(modal_example,match),unknown(route_repro)],run,route_repro,guarded,0.85,
     "Check that a repeat tree is accepted by check but rejected by compile.").
rule(r07,70,[holds(route_repro,untyped)],file,route_by_kind,none,0.90,
     "Review incorrect input-kind routing; do not patch automatically.").
rule(r13,65,[holds(route_repro,guarded),unknown(cut_probe_diag)],run,cut_probe_diag,witness,0.70,
     "Measure symbolic cut contrast and retain coverage separately.").
rule(r08,60,[holds(cut_probe_diag,no_witness)],file,cut_probe,none,0.80,
     "No discriminating witness: inspect the probe before interpreting it.").
rule(r12,55,[holds(holdout,unknown),unknown(holdout_audit)],run,holdout_audit,audit_only,0.60,
     "Inventory documentation references only; cannot establish freshness.").
rule(r09,50,[holds(holdout,unknown)],gate,check_holdout_provenance,none,0.70,
     "Holdout provenance requires a human; no holdout is read or run.").
rule(r10,40,[holds(physical_requested,true)],gate,physical_review_required,none,0.95,
     "Physical work requires separately reviewed native plans and apparatus evidence.").
rule(r14,100,[holds(cli_readonly,fail)],gate,fix_cli,none,0.90,"Inspect the CLI failure.").
rule(r15,100,[holds(modal_example,fail)],gate,fix_modal_example,none,0.90,"Inspect prediction mismatch or execution error.").
rule(r16,100,[holds(route_repro,fail)],gate,fix_route_diagnostic,none,0.90,"Inspect failed route diagnostic.").
rule(r17,100,[holds(cut_probe_diag,fail)],gate,fix_cut_diagnostic,none,0.90,"Inspect failed cut diagnostic.").
rule(r18,100,[holds(holdout_audit,fail)],gate,fix_audit,none,0.90,"Audit failed; no freshness inference.").

% Values originate in JSON. The conditions are trusted, ground rule data.
condition(C,holds(K,V)) :- get_dict(K,C,X), atom_string_if_needed(V,Y), X == Y.
condition(C,unknown(K)) :- \+ get_dict(K,C,_).
atom_string_if_needed(true,true) :- !.
atom_string_if_needed(false,false) :- !.
atom_string_if_needed(A,S) :- atom_string(A,S).

recommendations(Context, Actions) :-
    is_dict(Context),
    findall(Key-A,
      (rule(Id,P,Conditions,Kind,Name,Pred,Conf,Reason),
       maplist(condition(Context),Conditions),
       Neg is -P, Key=Neg-Id,
       A=_{rule:Id,priority:P,kind:Kind,action:Name,predicted:Pred,
           confidence:Conf,confidence_basis:"subjective_forecast",reason:Reason}),
      Pairs),
    keysort(Pairs,Sorted), pairs_values_local(Sorted,Actions).
pairs_values_local([],[]).
pairs_values_local([_-V|T],[V|R]) :- pairs_values_local(T,R).
next_action(Context,A) :- recommendations(Context,[A|_]).
strategy_cli :-
    json_read_dict(current_input,Context),
    recommendations(Context,Actions),
    json_write_dict(current_output,_{schema:"nsr.strategy_recommendations/1",actions:Actions}), nl.


% Separate, explicitly opted-in development mode. A candidate is attempted at
% most once, using the frozen G1 job grid. Any execution/verification failure
% stops this campaign rather than spending compute on uncontrolled retries.
% Ordering is a research priority, not a prediction of biological usefulness.
overnight_order(["c00","c02","c03","c04","c05","c01","c06"]).
overnight_action(C,A) :-
    ( get_dict(g0,C,"pass") ->
      ( get_dict(smoke,C,"pass") ->
        ( get_dict(failed,C,true) ->
            A=_{kind:gate,action:"review_failed_job",reason:"Native verification failed"}
        ; get_dict(completed,C,Done),overnight_order(Order),
          ( once((member(K,Order),\+ memberchk(K,Done))) ->
            A=_{kind:run,action:"discovery",candidate:K,predicted:"verified_grid",
                reason:"Complete the frozen G1 development grid; no tuning"}
          ; A=_{kind:gate,action:"review_discovery",reason:"All seven grids complete; review raw evidence before further physical experiments"} ))
      ; get_dict(smoke,C,"fail") ->
          A=_{kind:gate,action:"repair_smoke",reason:"Native smoke failed"}
      ; A=_{kind:run,action:"smoke",predicted:"verified_grid",reason:"G0 native execution-only gate"} )
    ; get_dict(g0,C,"fail") ->
        A=_{kind:gate,action:"repair_g0",reason:"Combined baseline failed"}
    ; A=_{kind:run,action:"preflight",predicted:"pass",reason:"G0 full tests and HTTP smoke"} ).
overnight_cli :-
    json_read_dict(current_input,C),overnight_action(C,A),
    json_write_dict(current_output,A),nl.
