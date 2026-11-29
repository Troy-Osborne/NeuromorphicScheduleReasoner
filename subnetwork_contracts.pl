:- module(subnetwork_contracts, [
    validate_component/2,
    compose_components/5,
    check_link_assumptions/4,
    boundary_preserved/2
]).

/*
Additive, path-neutral records for describing subnetworks and experimenting with
composition. This module deliberately does not choose how subnetworks are
induced, which evidence is sufficient for promotion, or how numeric constraints
are interpreted.

Record shape:
  subnetwork(Id, Version, Members, InternalEdges, Ports,
             Assumptions, Guarantees, Evidence, Status)

  InternalEdges = [edge(SourceMember, TargetMember), ...]
  Ports         = [port(Name, in|out, Signal, Constraints), ...]
  Evidence      = an opaque list of caller-defined evidence terms

An internal edge must stay within Members. Connections between subnetworks are
separate composition links between declared output and input ports. Composition
retains each original component record verbatim; it does not flatten or rewrite
its internals. Signal compatibility is exact-term equality for now: unknown
coercions are rejected rather than guessed.
*/

:- use_module(library(lists)).
:- use_module(library(ordsets)).

validate_component(Component, Result) :-
    (   ground(Component),
        Component = subnetwork(Id, Version, Members, Edges, Ports, Assumptions,
                               Guarantees, Evidence, Status),
        atomic(Id), integer(Version), Version >= 0,
        maplist(is_list, [Members, Edges, Ports, Assumptions, Guarantees, Evidence])
    ->  findall(Error, component_error(Members, Edges, Ports, Assumptions,
                                      Guarantees, Evidence, Status, Error), Errors),
        (   Errors = []
        ->  Result = ok
        ;   Result = invalid(Errors)
        )
    ;   Result = invalid([malformed_component])
    ).

component_error(Members, _, _, _, _, _, _, empty_members) :- Members = [].
component_error(Members, _, _, _, _, _, _, duplicate_members) :-
    has_duplicates(Members).
component_error(Members, Edges, _, _, _, _, _, malformed_internal_edge(Edge)) :-
    member(Edge, Edges),
    (   Edge = edge(Source, Target)
    ->  (   memberchk(Source, Members), memberchk(Target, Members)
        ->  fail
        ;   true
        )
    ;   true
    ).
component_error(_, _, Ports, _, _, _, _, malformed_port(Port)) :-
    member(Port, Ports),
    \+ valid_port(Port).
component_error(_, _, Ports, _, _, _, _, duplicate_port_names) :-
    findall(Name, member(port(Name, _, _, _), Ports), Names),
    has_duplicates(Names).
component_error(_, _, _, Assumptions, Guarantees, Evidence, Status,
                malformed_metadata) :-
    (   \+ is_list(Assumptions)
    ;   \+ is_list(Guarantees)
    ;   \+ is_list(Evidence)
    ;   var(Status)
    ).

valid_port(port(Name, Direction, _, Constraints)) :-
    nonvar(Name),
    memberchk(Direction, [in, out]),
    is_list(Constraints).

has_duplicates(List) :-
    sort(List, Unique),
    length(List, N),
    length(Unique, M),
    N =\= M.

compose_components(Left, Right, Connections, Composition, Result) :-
    validate_component(Left, LeftResult),
    validate_component(Right, RightResult),
    findall(Error,
        composition_error(Left, Right, Connections, LeftResult, RightResult, Error),
        Errors),
    (   Errors = []
    ->  Left = subnetwork(LeftId, LeftVersion, _, _, LeftPorts, _, _, _, _),
        Right = subnetwork(RightId, RightVersion, _, _, RightPorts, _, _, _, _),
        external_ports(LeftId, LeftPorts, Connections, left, LeftBoundary),
        external_ports(RightId, RightPorts, Connections, right, RightBoundary),
        append(LeftBoundary, RightBoundary, Boundary),
        Composition = composition(
            [component_ref(LeftId, LeftVersion, Left),
             component_ref(RightId, RightVersion, Right)],
            Connections,
            Boundary),
        Result = ok
    ;   Composition = none,
        Result = invalid(Errors)
    ).

composition_error(_, _, _, invalid(Errors), _, invalid_left_component(Errors)).
composition_error(_, _, _, _, invalid(Errors), invalid_right_component(Errors)).
composition_error(Left, Right, _, ok, ok, overlapping_members(Overlap)) :-
    Left = subnetwork(_, _, LeftMembers, _, _, _, _, _, _),
    Right = subnetwork(_, _, RightMembers, _, _, _, _, _, _),
    list_to_ord_set(LeftMembers, LeftSet),
    list_to_ord_set(RightMembers, RightSet),
    ord_intersection(LeftSet, RightSet, Overlap),
    Overlap \= [].
composition_error(Left, Right, _, ok, ok, duplicate_component_id(Id)) :-
    Left = subnetwork(Id, _, _, _, _, _, _, _, _),
    Right = subnetwork(Id, _, _, _, _, _, _, _, _).
composition_error(_, _, Connections, ok, ok, malformed_connections) :-
    \+ (ground(Connections), is_list(Connections)).
composition_error(_, _, Connections, ok, ok, duplicate_connection_port) :-
    ground(Connections), is_list(Connections),
    findall(Side-Name,
        ( member(connect(OutName, InName), Connections),
          (Side = left, Name = OutName ; Side = right, Name = InName)
        ), Used),
    has_duplicates(Used).
composition_error(Left, Right, Connections, ok, ok, invalid_connection(Link)) :-
    ground(Connections), is_list(Connections),
    member(Link, Connections),
    \+ valid_connection(Left, Right, Link).

valid_connection(Left, Right, connect(OutName, InName)) :-
    Left = subnetwork(_, _, _, _, LeftPorts, _, _, _, _),
    Right = subnetwork(_, _, _, _, RightPorts, _, _, _, _),
    memberchk(port(OutName, out, Signal, _), LeftPorts),
    memberchk(port(InName, in, Signal, _), RightPorts).


% Literal interface check before any behavioral interpretation. Constraints on
% connected input ports and requires(In, Condition) assumptions need an
% identical output constraint or ensures(Out, Condition) declaration.
% Establishing that a declared guarantee has physical evidence is a separate step.
check_link_assumptions(Left, Right, Connections, Report) :-
    compose_components(Left, Right, Connections, _, Structure),
    (   Structure == ok
    ->  Left = subnetwork(_, _, _, _, LeftPorts, _, Guarantees, _, _),
        Right = subnetwork(_, _, _, _, RightPorts, Assumptions, _, _, _),
        findall(missing(Out, In, Condition),
            (member(connect(Out, In), Connections),
             memberchk(port(Out, out, _, Given), LeftPorts),
             memberchk(port(In, in, _, Needed), RightPorts),
             (member(Condition, Needed); member(requires(In, Condition), Assumptions)),
             \+ memberchk(Condition, Given),
             \+ memberchk(ensures(Out, Condition), Guarantees)), Missing),
        sort(Missing, Unique),
        ( Unique == [] -> Report = supported_declarations
        ; Report = unmet(Unique)
        )
    ;   Report = Structure
    ).


external_ports(Id, Ports, Connections, Side, External) :-
    findall(port_ref(Id, Name, Direction, Signal, Constraints),
        ( member(port(Name, Direction, Signal, Constraints), Ports),
          \+ connected_port(Name, Connections, Side)
        ), External).

connected_port(Name, Connections, left) :-
    member(connect(Name, _), Connections).
connected_port(Name, Connections, right) :-
    member(connect(_, Name), Connections).

% Check a stored boundary against the complete original record and its reference.
boundary_preserved(Component, Composition) :-
    ground(Component), ground(Composition),
    Component = subnetwork(Id, Version, _, _, _, _, _, _, _),
    Composition = composition(Components, _, _),
    is_list(Components),
    memberchk(component_ref(Id, Version, Component), Components).
