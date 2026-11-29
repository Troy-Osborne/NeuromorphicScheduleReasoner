:- use_module(library(plunit)).
:- use_module(subnetwork_contracts).

:- begin_tests(subnetwork_contracts).

component_left(subnetwork(sensor_pool, 1, [a, b], [edge(a, b)],
    [port(raw, in, signal(phasor, hz(40, 50)), []),
     port(pulse, out, signal(pulse, hz(42, 48)), [])],
    [drive_amplitude(0.01, 0.05)], [latency_ms(10, 25)],
    [candidate_source(simulation_run_1)], candidate)).

component_right(subnetwork(readout, 2, [c], [],
    [port(input, in, signal(pulse, hz(42, 48)), []),
     port(label, out, signal(class_label, four_classes), [])],
    [], [accuracy(0.7, 0.9)], [], candidate)).

test(valid_component) :-
    component_left(C), validate_component(C, ok).

test(rejects_edge_outside_members) :-
    C = subnetwork(bad, 1, [a], [edge(a, outside)], [], [], [], [], candidate),
    validate_component(C, invalid(Errors)),
    memberchk(malformed_internal_edge(edge(a, outside)), Errors).

test(rejects_duplicate_boundary_names) :-
    C = subnetwork(bad, 1, [a], [],
        [port(p, in, signal(x), []), port(p, out, signal(x), [])], [], [], [], candidate),
    validate_component(C, invalid(Errors)),
    memberchk(duplicate_port_names, Errors).

test(composes_compatible_ports_and_retains_boundaries) :-
    component_left(Left), component_right(Right),
    compose_components(Left, Right, [connect(pulse, input)], Composition, ok),
    boundary_preserved(Left, Composition),
    boundary_preserved(Right, Composition),
    Composition = composition(_, _, Boundary),
    assertion(memberchk(port_ref(sensor_pool, raw, in,
        signal(phasor, hz(40, 50)), []), Boundary)),
    assertion(memberchk(port_ref(readout, label, out,
        signal(class_label, four_classes), []), Boundary)),
    \+ memberchk(port_ref(sensor_pool, pulse, out, _, _), Boundary),
    \+ memberchk(port_ref(readout, input, in, _, _), Boundary).

test(boundary_check_rejects_partial_component, [fail]) :-
    component_left(Left), component_right(Right),
    compose_components(Left, Right, [], Composition, ok),
    boundary_preserved(subnetwork(sensor_pool, 1, _, _, _, _, _, _, _), Composition).

test(boundary_check_rejects_partial_composition, [fail]) :-
    component_left(Left),
    boundary_preserved(Left, composition([component_ref(sensor_pool, 1, _)], [], [])).

test(boundary_check_requires_matching_reference_identity) :-
    component_left(Left),
    \+ boundary_preserved(Left, composition([component_ref(other, 1, Left)], [], [])),
    \+ boundary_preserved(Left, composition([component_ref(sensor_pool, 2, Left)], [], [])).

test(rejects_incompatible_signal) :-
    component_left(Left), component_right(Right),
    BadRight = subnetwork(readout, 2, [c], [],
        [port(input, in, signal(pulse, hz(30, 35)), [])], [], [], [], candidate),
    compose_components(Left, BadRight, [connect(pulse, input)], none,
        invalid(Errors)),
    assertion(memberchk(invalid_connection(connect(pulse, input)), Errors)),
    assertion(Right \= BadRight).

test(rejects_duplicate_use_of_port) :-
    component_left(Left), component_right(Right),
    compose_components(Left, Right,
        [connect(pulse, input), connect(pulse, input)], none,
        invalid(Errors)),
    memberchk(duplicate_connection_port, Errors).

test(rejects_overlapping_member_ids) :-
    component_left(Left),
    Right = subnetwork(readout, 2, [b], [], [], [], [], [], candidate),
    compose_components(Left, Right, [], none, invalid(Errors)),
    memberchk(overlapping_members([b]), Errors).

test(rejects_external_source) :-
    C = subnetwork(bad, 1, [a], [edge(outside, a)], [], [], [], [], candidate),
    validate_component(C, invalid(Errors)),
    memberchk(malformed_internal_edge(edge(outside, a)), Errors).
test(rejects_unsorted_overlap) :-
    L = subnetwork(left, 1, [z,a], [], [], [], [], [], candidate),
    R = subnetwork(right, 1, [a,b], [], [], [], [], [], candidate),
    compose_components(L,R,[],none,invalid(Errors)),
    memberchk(overlapping_members([a]), Errors).
test(rejects_nonground_component_without_binding) :-
    C = subnetwork(bad, 1, [X], [], [], [], [], [], candidate),
    validate_component(C, invalid(_)), var(X).
test(rejects_improper_members) :-
    validate_component(subnetwork(bad,1,[a|b],[],[],[],[],[],candidate),invalid(_)).
test(rejects_duplicate_component_id) :-
    L = subnetwork(same,1,[a],[],[],[],[],[],candidate),
    R = subnetwork(same,2,[b],[],[],[],[],[],candidate),
    compose_components(L,R,[],none,invalid(Errors)),
    memberchk(duplicate_component_id(same),Errors).
test(rejects_unbound_connection_without_binding) :-
    component_left(L), component_right(R),
    compose_components(L,R,[connect(X,input)],none,invalid(Errors)),
    var(X), memberchk(malformed_connections,Errors).

test(link_assumptions_require_port_specific_guarantees) :-
    Left = subnetwork(u, 1, [u0], [], [port(out, out, bit, [latency(1)])],
                      [], [ensures(out, synchronous), ensures(other, bounded)], [], draft),
    Right = subnetwork(v, 1, [v0], [], [port(in, in, bit, [latency(1)])],
                       [requires(in, synchronous), requires(in, bounded)], [], [], draft),
    check_link_assumptions(Left, Right, [connect(out, in)], Result),
    assertion(Result == unmet([missing(out, in, bounded)])).

:- end_tests(subnetwork_contracts).
