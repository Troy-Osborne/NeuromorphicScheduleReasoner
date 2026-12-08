:- module(frontier_http,[serve/2,cli/0]).
:- use_module(library(http/thread_httpd)).
:- use_module(library(http/http_dispatch)).
:- use_module(library(http/http_json)).
:- use_module(library(http/json)).
:- dynamic status_path/1.
:- http_handler(root(status), status, [method(get)]).

% Read-only local snapshot. No request data becomes a file name, goal or command.
status(_Request) :-
    status_path(Path),
    ( catch(setup_call_cleanup(open(Path,read,S,[encoding(utf8)]),
                   json_read_dict(S,D),close(S)),_,fail) ->
        reply_json_dict(D)
    ; reply_json_dict(_{state:"snapshot_unavailable"},[status(503)]) ).

serve(Path,Port) :-
    integer(Port), between(1024,65535,Port),
    absolute_file_name(Path,Absolute,[access(none),file_errors(fail)]),
    retractall(status_path(_)), assertz(status_path(Absolute)),
    http_server(http_dispatch,[port('127.0.0.1':Port),workers(2)]),
    thread_get_message(stop).
cli :-
    current_prolog_flag(argv,[Path,PortAtom]),
    atom_number(PortAtom,Port),
    serve(Path,Port).
