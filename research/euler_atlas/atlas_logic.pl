:- module(atlas_logic, [finite_closure/3, load_basis/2]).
:- use_module(library(http/json)).
:- use_module(library(ordsets)).
:- use_module(library(apply)).
:- use_module(library(error)).

% Explicit scope, no assert/retract, no execution of imported terms.
load_basis(Path, finite(Sizes, Properties, Rules)) :-
    setup_call_cleanup(open(Path, read, Stream),
        json_read_dict(Stream, Data, [value_string_as(atom)]), close(Stream)),
    Sizes = Data.scope, sort(Data.properties, Properties),
    maplist(read_rule(Properties), Data.basis, Rules).

read_rule(Properties, Row, implication(Premise, Consequence, Support)) :-
    sort(Row.premise, Premise), sort(Row.consequence, Consequence),
    ord_subset(Premise, Properties), ord_subset(Consequence, Properties),
    Support = Row.support, must_be(nonneg, Support).

finite_closure(finite(Sizes, Properties, Rules), Premise, scoped(Sizes, Closure)) :-
    must_be(list(atom), Premise), sort(Premise, Initial),
    ord_subset(Initial, Properties),
    saturate(Rules, Initial, Closure).

saturate(Rules, Known, Closure) :-
    foldl(apply_rule, Rules, Known, Expanded),
    ( Known == Expanded -> Closure = Known
    ; saturate(Rules, Expanded, Closure) ).

apply_rule(implication(Premise, Consequence, _), Known, Expanded) :-
    ( ord_subset(Premise, Known) -> ord_union(Known, Consequence, Expanded)
    ; Expanded = Known ).
