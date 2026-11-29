:- module(discovery_followup, [followup_requests/2]).
:- use_module('../functional_discovery').
:- use_module(library(http/json)).

followup_requests(Path, Requests) :-
    read_pilot(Path, Reports),
    findall(_{candidate:Id,a:A,b:B,zero_hypotheses:Z,one_hypotheses:O},
        member(report(Id, _, _, _, next(input(A,B),partition(Z,O))), Reports), Requests).

emit_followups :-
    current_prolog_flag(argv, [Path]),
    followup_requests(Path, Requests),
    json_write_dict(current_output, _{requests:Requests}), nl.
