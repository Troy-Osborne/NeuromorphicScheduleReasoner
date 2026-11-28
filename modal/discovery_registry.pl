:- module(discovery_registry, [read_discovery_registry/3]).
:- use_module(capability_registry).
:- use_module(library(process)).
:- use_module(library(http/json)).

% The Python boundary revalidates raw evidence and reviewed producer pins.
% Keys identify scoped observations, NOT rigid runtime entities. The complete
% report must accompany entries: composition is a conditional symbolic claim.
read_discovery_registry(Path, Registry, Report) :-
    ground(Path),
    source_file(discovery_registry:read_discovery_registry(_,_,_), Source),
    file_directory_name(Source, Dir),
    directory_file_path(Dir, 'discovery_registry.py', Verifier),
    setup_call_cleanup(
        process_create(path(python), [Verifier, '--', Path],
            [stdout(pipe(Stream)), process(Pid)]),
        read_string(Stream, _, Json),
        (close(Stream), process_wait(Pid, Status))),
    Status == exit(0),
    atom_json_dict(Json, Report, [value_string_as(atom)]),
    Report.schema == 'nsr.discovery_registry/1',
    Report.physical_status == unknown,
    maplist(entry_term, Report.registry, Registry),
    registry_valid(Registry).

entry_term(D, entry(D.key,D.arity,D.table)).
