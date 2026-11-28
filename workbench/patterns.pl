:- module(patterns, [pattern_summary/2, research_frontier/1]).
:- use_module(library(error)).
:- use_module(library(lists)).

% Data-only recursive grammar. All declarations are hypotheses, not contracts.
% A leaf describes one independently addressable specialist, not a verified gate.
% Bank exposes separate ports; chain connects corresponding output/input ports.
pattern_summary(D, Summary) :-
    ( once(shape(D, 0, M)), M.nodes =< 1000000000000,
      M.instances =< 1000000000000, M.links =< 1000000000000
    -> Summary = M.put(_{scope:"abstract_pattern_only", physical:"unknown"})
    ; throw(error(domain_error(bounded_network_pattern,D),_)) ).

shape(D, Depth, M) :-
    Depth =< 16, is_dict(D), get_dict(kind,D,K),
    ( K == "leaf" ->
        get_dict(name,D,Name), string(Name), string_length(Name,L), between(1,80,L),
        get_dict(neurons,D,N), integer(N), between(1,1000000,N),
        get_dict(input,D,I), get_dict(output,D,O), signal(I), signal(O),
        M = _{nodes:N,instances:1,links:0,input:I,output:O,in_ports:1,out_ports:1,depth:0}
    ; K == "repeat" ->
        get_dict(count,D,C), integer(C), between(1,1000000,C),
        D1 is Depth+1, shape(D.child,D1,A),
        N is C*A.nodes, S is C*A.instances, H is A.depth+1,
        ( D.mode == "bank" ->
          P is C*A.in_ports, Q is C*A.out_ports, E is C*A.links
        ; D.mode == "chain", A.input == A.output, A.in_ports =:= A.out_ports,
          P=A.in_ports, Q=A.out_ports, E is C*A.links+(C-1)*P ),
        M = A.put(_{nodes:N,instances:S,links:E,in_ports:P,out_ports:Q,depth:H})
    ; K == "sequence" ->
        get_dict(children,D,Children), is_list(Children), length(Children,Len), between(2,64,Len),
        D1 is Depth+1, maplist(at_depth(D1),Children,[A|Rest]),
        foldl(join,Rest,A,B), H is B.depth+1, M=B.put(depth,H)
    ).
at_depth(D, X, M) :- shape(X,D,M).
signal(X) :- string(X), memberchk(X,["spike","rate","event","bit","symbol"]).
join(B,A,M) :-
    A.output == B.input, A.out_ports =:= B.in_ports,
    N is A.nodes+B.nodes, S is A.instances+B.instances,
    E is A.links+B.links+A.out_ports, H is max(A.depth,B.depth),
    M = _{nodes:N,instances:S,links:E,input:A.input,output:B.output,
          in_ports:A.in_ports,out_ports:B.out_ports,depth:H}.

% The workbench surfaces open questions rather than claiming completed research.
track(cascade_holdout, [], "Frozen regenerative relay replication", "Run or import original holdout; repeats are not fresh holdouts").
track(physical_or, [], "Independently characterise OR and its ports", "Validate raw native results and paired controls").
track(spectral, [], "Calibrate spectral gates (#9)", "Pure tone, off-band, short-window, zero energy and noise controls").
track(composition, [cascade_holdout,physical_or], "Heterogeneous signal-level composition (#18)", "No intermediate decoded-bit reinjection; paired edge cuts and isolated twins").
track(substitution, [composition], "Component substitution and interference (#18)", "Reroute actual consumers and measure shared resources and timing").
track(discovery, [], "Function acquisition (#20)", "Nonfunctional initial weights, held-out contexts, matched no-learning controls").
track(induction, [composition,discovery], "Evidence-backed grammar induction (#17)", "Canonical motifs, independent measurements, counterexamples and revision").
track(recursive_scale, [substitution,induction], "Recursive network patterning", "Repeat heterogeneous modules; test boundaries, fan-out, routing, latency and sparse scaling").
track(tempo, [spectral], "Fair temporal controls (#12/#13)", "Match integrator, masks, features, seeds and budgets; blind routing").
track(maze, [tempo], "Maze memory and development (#14/#15)", "Complete paired manifests and matched developmental arms").
research_frontier(Tracks) :- findall(_{id:Id,requires:Deps,title:T,acceptance:A,status:"unresolved"},track(Id,Deps,T,A),Tracks).
