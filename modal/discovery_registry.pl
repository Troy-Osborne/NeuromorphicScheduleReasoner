:- module(discovery_registry, [read_discovery_registry/3, read_discovery_trials/2, discovery_trial/4]).
:- use_module(capability_registry).
:- use_module(library(process)).
:- use_module(library(http/json)).

% The Python boundary revalidates raw evidence and reviewed producer pins.
% Keys identify scoped observations, NOT rigid runtime entities. The complete
% report must accompany entries: composition is a conditional symbolic claim.
read_discovery_registry(Path, Registry, Report) :-
    read_report(Path, [], Report),
    Report.schema == 'nsr.discovery_registry/1',
    maplist(entry_term, Report.registry, Registry),
    registry_valid(Registry).

% Read once, then enumerate or select verified trials without rerunning Python.
read_discovery_trials(Path, Report) :-
    read_report(Path, ['--trials'], Report),
    Report.schema == 'nsr.discovery_trials/1'.

% Key = trial(Candidate, Seed, Amplitude, Arm, A, B). A missing key has no witness.
discovery_trial(Report, trial(Candidate, Seed, Amplitude, Arm, A, B), Bit, Witness) :-
    Report.schema == 'nsr.discovery_trials/1',
    member(Entry, Report.trials),
    Candidate = Entry.candidate,
    T = Entry.trial,
    Seed = T.seed, Amplitude = T.amplitude, Arm = T.arm, A = T.a, B = T.b,
    Bit = T.y,
    Witness = witness{artifact_sha256:Report.artifact_sha256, sources:Report.sources,
                      context:Report.context, decoder:Report.decoder, weights:Entry.weights,
                      trial:T, candidate:Candidate}.

read_report(Path, Options, Report) :-
    ground(Path),
    source_file(discovery_registry:read_discovery_registry(_,_,_), Source),
    file_directory_name(Source, Dir),
    directory_file_path(Dir, 'discovery_registry.py', Verifier),
    append([Verifier|Options], ['--', Path], Args),
    setup_call_cleanup(
        process_create(path(python), Args,
            [stdout(pipe(Stream)), process(Pid)]),
        read_string(Stream, _, Json),
        (close(Stream), process_wait(Pid, Status))),
    Status == exit(0),
    atom_json_dict(Json, Report, [value_string_as(atom)]),
    Report.physical_status == unknown.

entry_term(D, entry(D.key,D.arity,D.table)).
