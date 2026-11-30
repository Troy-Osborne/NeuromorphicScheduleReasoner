:- module(evidence_triage,[triage/2, verdict_count/3, citation_ok/4, triage_cli/0]).
:- use_module(library(http/json)).
:- use_module(library(lists)).
:- use_module(library(pairs)).

% Owner prototype triage_gate.pl thresholds, isolated as a versioned,
% development-only policy. Inputs are reported facts, not authenticated runs.
% Missing or conflicting required facts never become a pass.
triage(Record, Result) :-
    ( is_dict(Record), get_dict(status,Record,"complete") ->
        ( valid_metrics(Record,Signs) ->
            findall(A, anomaly(Record,Signs,A), Anomalies),
            ( Anomalies=[] -> V=pass_dev_gate ; V=anomaly_detected )
        ; V=incomplete_evidence, Anomalies=[] )
    ; V=invalid_receipt, Anomalies=[] ),
    Result=_{policy:"prototype_dev_triage/1",verdict:V,anomalies:Anomalies,
             scope:"reported_metrics_only",physical_status:"unknown"}.

valid_metrics(R,Signs) :-
    get_dict(id,R,Id), string(Id), string_length(Id,L), L>0,
    get_dict(null_arm_max,R,N), finite_nonnegative(N),
    get_dict(unstable_frac,R,F), finite_nonnegative(F), F=<1,
    get_dict(expected_seeds,R,Seeds), is_list(Seeds), Seeds=[_|_],
    maplist(integer,Seeds), sort(Seeds,Unique), same_length(Seeds,Unique),
    get_dict(seed_signs,R,Rows), is_list(Rows),
    maplist(seed_row,Rows,Pairs), keysort(Pairs,Sorted),
    pairs_keys_values(Sorted,Actual,Signs), Actual==Unique.
finite_nonnegative(X) :-
    number(X), X>=0, (float(X) -> float_class(X,C),memberchk(C,[normal,subnormal,zero]); true).
seed_row(R,S-V) :-
    is_dict(R),get_dict(seed,R,S),integer(S),
    get_dict(sign,R,V),integer(V),memberchk(V,[-1,0,1]).
anomaly(R,_,anomaly_null_arm) :- R.null_arm_max>0.05.
anomaly(R,_,anomaly_unstable) :- R.unstable_frac>0.25.
anomaly(_,Signs,anomaly_sign_flip) :- sort(Signs,U),length(U,N),N>1.

% Compute every record's verdict first, then filter; no enumerating cuts.
verdict_count(Records,V,N) :-
    maplist(triage,Records,Results),
    include(has_verdict(V),Results,Matches),length(Matches,N).
has_verdict(V,R) :- R.verdict==V.

% A citation refers to a concrete record identifier and exact reported value.
% It is NOT approval of the source, interpretation, or scientific claim.
citation_ok(Record,Id,Metric,Value) :-
    is_dict(Record),get_dict(id,Record,ActualId),ActualId==Id,
    memberchk(Metric,[status,null_arm_max,unstable_frac]),
    get_dict(Metric,Record,Actual),Actual==Value.

triage_cli :-
    json_read_dict(current_input,Record), triage(Record,R),
    json_write_dict(current_output,R),nl.
