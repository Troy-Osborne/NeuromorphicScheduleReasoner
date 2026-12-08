:- module(frontier_http,[serve/2,serve/3,cli/0]).
:- use_module(library(http/thread_httpd)).
:- use_module(library(http/http_dispatch)).
:- use_module(library(http/http_json)).
:- use_module(library(http/json)).
:- use_module(library(http/http_authenticate), [http_authorization_data/2]).
:- use_module(library(apply), [foldl/5, maplist/2]).
:- use_module(library(readutil), [read_file_to_string/3]).
:- use_module(library(sha), [sha_hash/3, hash_atom/2]).
:- dynamic status_config/2.
:- http_handler(root(status), status, [method(get)]).

% Read-only local snapshot. No request data becomes a file name, goal or command.
status(Request) :-
    status_config(Path, Access),
    authorize(Access, Request),
    format('Cache-Control: no-store~n'),
    ( catch(setup_call_cleanup(open(Path,read,S,[encoding(utf8)]),
                   json_read_dict(S,D),close(S)),_,fail), is_dict(D) ->
        status_view(Access,D,View),
        reply_json_dict(View)
    ; reply_json_dict(_{state:"snapshot_unavailable"},[status(503)]) ).

authorize(local, _).
authorize(private(Expected), Request) :-
    ( memberchk(authorization(Credential), Request),
      catch(http_authorization_data(Credential, basic(operator, Password)), _, fail),
      length(Password,64),
      sha_hash(Password,Hash,[algorithm(sha256),encoding(octet)]),
      hash_atom(Hash, Hex), atom_codes(Hex, Actual),
      foldl(hash_difference, Actual, Expected, 0, Difference),
      Difference =:= 0 -> true
    ; throw(http_reply(authorise(basic, 'NSR Fleet'))) ).

hash_difference(A, B, Before, After) :- After is Before \/ (A xor B).
hex_digit(C) :- between(0'0,0'9,C) ; between(0'a,0'f,C).

status_view(local, D, D).
status_view(private(_), D, View) :-
    get_time(Now),
    ( get_dict(updated_at,D,Stamp), number(Stamp) ->
        Age is max(0, Now - Stamp),
        ( Age > 15 -> Stale = true ; Stale = false ),
        View = D.put(_{snapshot_age_seconds:Age,stale:Stale})
    ; View = D.put(stale,true) ).

serve(Path,Port) :-
    serve_status(Path,Port,local).
serve(Path,Port,PasswordHashFile) :-
    read_file_to_string(PasswordHashFile, Raw, []),
    normalize_space(atom(Hex), Raw),
    atom_codes(Hex, Expected),
    length(Expected,64),
    maplist(hex_digit, Expected),
    serve_status(Path,Port,private(Expected)).

serve_status(Path,Port,Access) :-
    integer(Port), between(1024,65535,Port),
    absolute_file_name(Path,Absolute,[access(none),file_errors(fail)]),
    retractall(status_config(_,_)), assertz(status_config(Absolute,Access)),
    http_server(http_dispatch,[port('127.0.0.1':Port),workers(2)]),
    thread_get_message(stop).
cli :-
    current_prolog_flag(argv,Args),
    ( Args = [Path,PortAtom] -> atom_number(PortAtom,Port), serve(Path,Port)
    ; Args = [Path,PortAtom,PasswordFile] ->
        atom_number(PortAtom,Port), serve(Path,Port,PasswordFile) ).
