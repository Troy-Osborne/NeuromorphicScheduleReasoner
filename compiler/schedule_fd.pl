:- module(schedule_fd,[cli/0, schedule/3]).
:- use_module(library(clpfd)).
:- use_module(library(http/json)).
:- use_module(library(time)).

% A bounded exact-reference scheduler. Python validates/expands the route and
% independently checks the returned intervals and all truth-table rows.
schedule(G,S,Reply) :-
    length(G.nodes,N), N=<32,
    T=S.timing, D=S.deadline,
    make_stages(G.nodes,T,D,Stages,Starts,Readies,Compute,Storage),
    ( Readies=[] -> Result #= 0 ; maximum_fd(Readies,Result) ),
    Result in 0..D,
    maplist(retention(G.nodes,Stages,G.output,Result,T.ttl),Stages),
    cumulative(Compute,[limit(S.capacity)]),
    cumulative(Storage,[limit(S.storage_capacity)]),
    labeling([min(Result),ffc,bisect],[Result|Starts]),
    maplist(stage_json,Stages,Rows),
    Reply=_{status:"found",stages:Rows,result_at:Result}.

make_stages([],_,_,[],[],[],[],[]).
make_stages([N|Ns],T,D,[stage(Id,C,X,F,R,U)|Ss],[C|Cs],[R|Rs],
            [task(C,Duration,R,Slots,Index)|CT],[task(F,SD,U,1,Index)|ST]) :-
    Id=N.id, Upper is D+1, C in 0..D, X in 0..D, F in 0..D, R in 0..D, U in 1..Upper,
    X #= C+T.construct, F #= X+T.execute, R #= F+T.transfer,
    Slots=T.slots, length(Ns,Index), Duration is T.construct+T.execute+T.transfer,
    SD #= U-F,
    make_stages(Ns,T,D,Ss,Cs,Rs,CT,ST).

maximum_fd([X|Xs],M) :- foldl(max_fd,Xs,X,M).
max_fd(A,B,M) :- M #= max(A,B).

retention(Nodes,Stages,Output,Result,TTL,stage(Id,_,_,_,Ready,Until)) :-
    % findall would copy attributed variables. Recursively gather real
    % consumer read variables, preserving their CLP(FD) relationships.
    consumer_reads(Nodes,Stages,Id,Reads),
    ( get_dict(out,Output,Id) -> All=[Result|Reads] ; All=Reads ),
    maplist(after_ready(Ready),All),
    maximum_fd([Ready|All],Last),
    Until #= Last+1, Until #=< Ready+TTL.
after_ready(Ready,Read) :- Read #>= Ready.
consumer_reads([],[],_,[]).
consumer_reads([N|Ns],[stage(_,_,X,_,_,_)|Ss],Id,Reads) :-
    ( once((member(W,N.args),get_dict(out,W,Id))) -> Reads=[X|Tail] ; Reads=Tail ),
    consumer_reads(Ns,Ss,Id,Tail).
stage_json(stage(Id,C,X,F,R,U),_{id:Id,construct:C,execute:X,finish:F,ready:R,release:R,store_until:U}).

cli :-
    json_read_dict(current_input,Q),
    catch(( call_with_time_limit(8,once(schedule(Q.graph,Q.spec,R))) -> true
          ; R=_{status:"no_schedule_within_model"} ),
          time_limit_exceeded,R=_{status:"budget_exhausted"}),
    json_write_dict(current_output,R),nl.
