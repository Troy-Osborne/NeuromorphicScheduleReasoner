:- module(vicarious_learning,[analyze/2,cli/0]).
:- use_module('../microcircuit_reasoner',[infer_two_input/2]).
:- use_module(library(http/json)).
:- use_module(library(lists)).
% Bounded, pure epistemic model. No assertion of supplied terms, physical
% claims, automatic controller admission or host execution.
bit(X) :- integer(X),memberchk(X,[0,1]).
hex_code(C) :- between(48,57,C);between(97,102,C).
sha(S) :- string(S),string_length(S,64),string_codes(S,Cs),maplist(hex_code,Cs).
input([A,B]) :- bit(A),bit(B).
observation(Scope,O) :-
 is_dict(O),dict_pairs(O,_,Pairs),pairs_keys(Pairs,Keys),
 Keys==[bit,channel,id,input,phase,scope_id],
 sha(O.id),O.scope_id==Scope,input(O.input),bit(O.bit),
 memberchk(O.channel,["direct","vicarious"]),memberchk(O.phase,["train","check"]).
valid(B) :-
 is_dict(B),B.schema=="nsr.vicarious_observations/1",sha(B.scope_id),
 is_list(B.observations),length(B.observations,N),N=<256,
 maplist(observation(B.scope_id),B.observations),
 findall(Id,(member(O,B.observations),Id=O.id),Ids),sort(Ids,U),same_length(Ids,U).
:- use_module(library(pairs)).
included("combined",_).
included("direct_only",O) :- O.channel=="direct".
training(Os,Mode,Train) :-
 findall(O,(member(O,Os),O.phase=="train",included(Mode,O)),Train).
cells(Train,Cells) :-
 findall(C,(between(0,1,A),between(0,1,B),I=[A,B],
   findall(Y,(member(O,Train),O.input==I,Y=O.bit),Ys),
   include(=(0),Ys,Zs),include(=(1),Ys,Ones),length(Zs,Z),length(Ones,N),
   state(Z,N,S),C=cell{input:I,zero:Z,one:N,status:S}),Cells).
state(0,0,"unknown") :- !.
state(0,_,"observed_one") :- !.
state(_,0,"observed_zero") :- !.
state(_,_, "mixed").
rows(Train,Rows) :-
 findall(row(A,B,Y),(member(O,Train),O.input=[A,B],Y=O.bit),Raw),sort(Raw,Rows).
prediction(Tables,[A,B],Value) :-
 I is A*2+B,findall(Y,(member(T,Tables),nth0(I,T,Y)),Ys),sort(Ys,U),
 (U=[V]->Value=V;Value="unknown").
query_score(Tables,I,Score) :-
 I=[A,B],N is A*2+B,
 findall(Y,(member(T,Tables),nth0(N,T,Y)),Ys),
 include(=(0),Ys,Zs),include(=(1),Ys,Ones),length(Zs,Z),length(Ones,O),
 Score is min(Z,O).
recommend(Cells,Tables,R) :-
 ( member(C,Cells),C.status=="mixed" ->
    R=_{kind:"repeat_conflicting_context",input:C.input,reason:"Preserve conflicting witnesses; repeat under controlled conditions."}
 ; findall(Key-I,(member(C,Cells),C.status=="unknown",I=C.input,
      query_score(Tables,I,S),S>0,Key is -S),Pairs),Pairs\==[] ->
    keysort(Pairs,[K-Next|_]),Gain is -K,
    R=_{kind:"discriminate",input:Next,worst_case_eliminated:Gain}
 ; Tables=[_] -> R=_{kind:"reference_check",reason:"One exact table fits; confirm on separately declared trials."}
 ; R=_{kind:"abstain",reason:"No discriminating input in this bounded hypothesis space."}
 ).
check_row(Tables,O,R) :-
 prediction(Tables,O.input,P),
 (P=="unknown"->Outcome="abstain";P=:=O.bit->Outcome="correct";Outcome="wrong"),
 R=_{id:O.id,input:O.input,observed:O.bit,prediction:P,outcome:Outcome}.
checks(Os,Tables,R) :-
 findall(X,(member(O,Os),O.phase=="check",check_row(Tables,O,X)),Rows),
 findall(N,(member(X,Rows),X.outcome=="correct",N=1),C),length(C,Correct),
 findall(N,(member(X,Rows),X.outcome=="wrong",N=1),W),length(W,Wrong),
 findall(N,(member(X,Rows),X.outcome=="abstain",N=1),A),length(A,Abstain),
 R=_{rows:Rows,correct:Correct,wrong:Wrong,abstain:Abstain}.
report(Os,Mode,R) :-
 training(Os,Mode,Train),cells(Train,Cells),rows(Train,Rows),
 infer_two_input(Rows,Tables),length(Tables,N),length(Train,Count),
 recommend(Cells,Tables,Next),checks(Os,Tables,Check),
 findall(P,(member(C,Cells),prediction(Tables,C.input,V),P=_{input:C.input,value:V}),Preds),
 R=_{mode:Mode,training_observations:Count,cells:Cells,candidate_count:N,
 candidates:Tables,predictions:Preds,next_experiment:Next,reference_checks:Check}.
analyze(B,R) :-
 valid(B),report(B.observations,"direct_only",Direct),report(B.observations,"combined",Combined),
 R=_{schema:"nsr.vicarious_learning/1",scope_id:B.scope_id,direct_only:Direct,combined:Combined,
     hypothesis_space:"all sixteen exact two-input Boolean tables",
     evidence_status:"context_scoped_observations",physical_status:"unknown",execution_authority:"none"}.
cli :- json_read_dict(current_input,B),
 (analyze(B,R)->json_write_dict(current_output,R),nl;halt(2)).
