:- module(microcircuit_reasoner,
    [equivalent_tables/2, guarded_extension/4, infer_two_input/2, rewrite_verdict/3]).
:- use_module(library(lists)).

bit(0).
bit(1).
valid_table(N,T) :- ground(T), length(T,N), maplist(bit,T).

% Exact equivalence over a declared finite domain, not general equivalence.
equivalent_tables(A,B) :-
    ground(A), is_list(A), A = [_|_], length(A,N),
    valid_table(N,A), valid_table(N,B), A == B.

% Tables use row order a,b,n,e (lexicographic).
% Base is a two-input table. Preserve every inactive row, permit differences
% only on the declared trigger. Require an actual exceptional difference.
guarded_extension(Base,Expanded,Trigger,ChangedRows) :-
    valid_table(4,Base), valid_table(16,Expanded), valid_table(4,Trigger),
    findall(I,(between(0,15,I), J is I//4,
               nth0(J,Base,Y), nth0(I,Expanded,Z), Y \== Z),ChangedRows),
    ChangedRows \= [],
    forall(member(I,ChangedRows),(K is I mod 4,nth0(K,Trigger,1))).

infer_two_input(Rows,Tables) :-
    ground(Rows), is_list(Rows),
    maplist(valid_row,Rows),
    findall([A,B,C,D],
       (maplist(bit,[A,B,C,D]), forall(member(row(X,Y,Z),Rows),
          (I is X*2+Y,nth0(I,[A,B,C,D],Z)))),Tables).
valid_row(row(A,B,C)) :- bit(A),bit(B),bit(C).

rewrite_verdict(Before,After,Verdict) :-
    (equivalent_tables(Before,After) -> Verdict=equivalent
    ; ground(Before),ground(After),is_list(Before),length(Before,N),N>0,
      valid_table(N,Before),valid_table(N,After) -> Verdict=changed
    ; Verdict=invalid).
