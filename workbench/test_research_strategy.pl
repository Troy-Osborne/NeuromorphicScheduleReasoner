:- begin_tests(research_strategy).
:- use_module(research_strategy).
:- use_module(evidence_triage).

test(baseline) :- next_action(_{holdout:"unknown"},A), assertion(A.action==unit_tests).
test(failure_blocks) :- next_action(_{unit_tests:"fail",holdout:"unknown"},A),
    assertion(A.kind==gate), assertion(A.action==fix_unit_tests).
test(unknown_is_not_pass) :- recommendations(_{holdout:"unknown"},Actions),
    assertion(\+ (member(A,Actions),get_dict(action,A,prolog_tests))).
test(holdout_gate) :- next_action(_{unit_tests:"pass",prolog_tests:"pass",
    cli_readonly:"pass",modal_example:"match",route_repro:"guarded",
    cut_probe_diag:"witness",holdout:"unknown",holdout_audit:"audit_only"},A),
    assertion(A.action==check_holdout_provenance).
test(priority_order) :- recommendations(_{holdout:"unknown"},[A,B,C]),
    assertion(A.action==unit_tests),assertion(B.action==holdout_audit),assertion(C.action==check_holdout_provenance).
test(physical_never_run) :- recommendations(_{physical_requested:true},Actions),
    assertion(\+ (member(A,Actions),get_dict(kind,A,run),get_dict(action,A,physical_review_required))).

valid(_{id:"e1",status:"complete",null_arm_max:0.0,unstable_frac:0.0,
        expected_seeds:[0,1],seed_signs:[_{seed:0,sign:1},_{seed:1,sign:1}]}).
test(pass) :- valid(D),triage(D,R),assertion(R.verdict==pass_dev_gate).
test(missing_seed) :- valid(D),triage(D.put(seed_signs,[]),R),
    assertion(R.verdict==incomplete_evidence).
test(duplicate_seed) :- valid(D),triage(D.put(seed_signs,[_{seed:0,sign:1},_{seed:0,sign:1}]),R),
    assertion(R.verdict==incomplete_evidence).
test(all_anomalies) :- valid(D),triage(D.put(_{null_arm_max:0.2,unstable_frac:0.5,
    seed_signs:[_{seed:0,sign:1},_{seed:1,sign: -1}]}),R),
    assertion(R.anomalies==[anomaly_null_arm,anomaly_unstable,anomaly_sign_flip]).
test(count) :- valid(D),verdict_count([D,D.put(status,"partial")],pass_dev_gate,N),
    assertion(N==1).
test(citation) :- valid(D),assertion(citation_ok(D,"e1",null_arm_max,0.0)),
    assertion(\+ citation_ok(D,"e1",null_arm_max,0.9)),
    assertion(\+ citation_ok(D,"other",null_arm_max,0.0)).
test(overnight_initial) :- research_strategy:overnight_action(_{completed:[]},A),
    assertion(A.action=="preflight").
test(overnight_requires_smoke) :- research_strategy:overnight_action(_{g0:"pass",completed:[]},A),
    assertion(A.action=="smoke").
test(overnight_skips_completed) :- research_strategy:overnight_action(
    _{g0:"pass",smoke:"pass",completed:["c00","c02"],failed:false},A),
    assertion(A.candidate=="c03").
test(overnight_failure_blocks) :- research_strategy:overnight_action(
    _{g0:"pass",smoke:"pass",completed:[],failed:true},A),
    assertion(A.kind==gate).
test(overnight_exhausted) :- research_strategy:overnight_action(
    _{g0:"pass",smoke:"pass",completed:["c00","c01","c02","c03","c04","c05","c06"],failed:false},A),
    assertion(A.action=="review_discovery").
:- end_tests(research_strategy).
