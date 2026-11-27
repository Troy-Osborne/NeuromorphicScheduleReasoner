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

:- end_tests(subnetwork_contracts).
