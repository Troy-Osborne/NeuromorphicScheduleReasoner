:- module(workbench, [serve/0, serve/1, available/3, studio_descriptor/2, layout_tab/2]).
:- use_module(library(http/thread_httpd)).
:- use_module(library(http/http_dispatch)).
:- use_module(library(http/http_json)).
:- use_module(library(http/http_files)).
:- use_module(library(http/json)).
:- use_module(library(process)).
:- use_module(library(readutil)).
:- use_module(library(lists)).
:- use_module(library(error)).
:- use_module(patterns).
:- use_module(design_triage).
:- use_module(research_goals).
:- use_module(reduction_patterns).
:- use_module(query_console,[]).
:- dynamic root_directory/1.
:- prolog_load_context(directory, Dir), file_directory_name(Dir, Root), assertz(root_directory(Root)).
:- http_handler(root(.), home, [method(get)]).
:- http_handler(root(api), api, [method(post)]).
:- http_handler(root('query'), workbench_asset('query_console.html'), [method(get)]).
:- http_handler(root('query_console_ui.js'), workbench_asset('query_console_ui.js'), [method(get)]).
:- http_handler(root('api/query'), query_api, [method(post)]).
:- http_handler(root('userbench'), workbench_asset('userbench.html'), [method(get)]).
:- http_handler(root('userbench_core.js'), workbench_asset('userbench_core.js'), [method(get)]).
:- http_handler(root('userbench_ui.js'), workbench_asset('userbench_ui.js'), [method(get)]).
:- http_handler(root('learning'), workbench_asset('learning.html'), [method(get)]).
:- http_handler(root('learning_core.js'), workbench_asset('learning_core.js'), [method(get)]).
:- http_handler(root('learning_ui.js'), workbench_asset('learning_ui.js'), [method(get)]).
:- http_handler(root('capabilities'), workbench_asset('capabilities.html'), [method(get)]).
:- http_handler(root('switchboard'), workbench_asset('switchboard.html'), [method(get)]).
:- http_handler(root('capability.css'), workbench_asset('capability.css'), [method(get)]).
:- http_handler(root('capability_catalog.js'), workbench_asset('capability_catalog.js'), [method(get)]).
:- http_handler(root('capability_ui.js'), workbench_asset('capability_ui.js'), [method(get)]).
:- http_handler(root('switchboard_core.js'), workbench_asset('switchboard_core.js'), [method(get)]).
:- http_handler(root('switchboard_ui.js'), workbench_asset('switchboard_ui.js'), [method(get)]).
:- http_handler(root('instrument'), workbench_asset('instrument.html'), [method(get)]).
:- http_handler(root('instrument_core.js'), workbench_asset('instrument_core.js'), [method(get)]).
:- http_handler(root('instrument_ui.js'), workbench_asset('instrument_ui.js'), [method(get)]).
:- http_handler(root('instrument-guide.md'), workbench_asset('INSTRUMENT_V1.md'), [method(get)]).
:- http_handler(root('design.js'), workbench_asset('design.js'), [method(get)]).
:- http_handler(root('auto-work.js'), workbench_asset('auto_work.js'), [method(get)]).
:- http_handler(root('auto-work-evidence'), auto_work_evidence, [prefix, method(get)]).
:- http_handler(root('sprint.js'), workbench_asset('sprint.js'), [method(get)]).
:- http_handler(root('property_lab.js'), workbench_asset('property_lab.js'), [method(get)]).
:- http_handler(root('studio.js'), workbench_asset('studio.js'), [method(get)]).
:- http_handler(root('strategy_pool.js'), workbench_asset('strategy_pool.js'), [method(get)]).
:- http_handler(root('guide.js'), workbench_asset('guide.js'), [method(get)]).
:- http_handler(root('navigation.css'), workbench_asset('navigation.css'), [method(get)]).
:- http_handler(root('quick-check.json'), workbench_asset('queue_packs/quick_check_v1.json'), [method(get)]).
:- http_handler(root('discovery-goal.json'), workbench_asset('queue_packs/discovery_goal_v1.json'), [method(get)]).
:- http_handler(root('cascade-goal.json'), workbench_asset('queue_packs/cascade_goal_v1.json'), [method(get)]).

% Trusted local extensions may contribute more navigation facts/rules.
:- multifile tab/2, available/3.
tab(strategy_pool, 'Strategy laboratory').
tab(design, 'Object design').
tab(preferences, 'Preferences').
tab(auto_work, 'Auto-work').
tab(sprint, 'Sprint autorun').
tab(scripting, 'User scripting').
tab(graph_editor, 'Typed graph editor').
tab(desk, 'Research desk').
tab(experiments, 'Experiments').
tab(repository, 'NSR evidence registry').
tab(native, 'Native batch lab').
tab(builder, 'Workbench designer').
tab(packs, 'Bulk experiment packs').
tab(studio, 'Workspace studio').
tab(test, 'Auto-test').
tab(plugins, 'Plugins').
tab(interfaces, 'Interfaces').
tab(composites, 'Composite development').
tab(patterns, 'Network pattern lab').
tab(frontier, 'Research frontier').
tab(insights, 'Insights').

available(strategy_pool, _, strategy_tournament_example).
available(strategy_pool, _, strategy_tournament_validate).
available(strategy_pool, _, strategy_tournament_run).
available(strategy_pool, _, strategy_pool_example).
available(strategy_pool, _, strategy_pool_validate).
available(strategy_pool, _, strategy_pool_run).
available(design, _, design_desk).
available(design, _, design_declare).
available(design, _, design_propose).
available(design, _, design_inspect).
available(design, _, design_check).
available(preferences, _, storage_info).
available(preferences, _, storage_save).
available(preferences, _, storage_archive).
available(auto_work, _, auto_work_status).
available(auto_work, _, auto_work_start).
available(auto_work, _, auto_work_retry).
available(sprint, _, sprint_desk).
available(sprint, _, sprint_start).
available(sprint, _, sprint_report).
available(sprint, _, sprint_review).
available(scripting, _, property_catalog).
available(scripting, _, script_submit).
available(scripting, _, property_run).
available(scripting, _, property_followup).
available(graph_editor, _, graph_save).
available(desk, S, pause) :- S.desk.paused == false.
available(desk, S, resume) :- S.desk.paused == true.
available(desk, S, enable_refill) :- S.desk.refill == false.
available(desk, S, disable_refill) :- S.desk.refill == true.
available(desk, S, retry) :- S.desk.fault \== null.
available(desk, S, brief) :- S.desk.runs = [_|_].
available(desk, S, review) :- member(R,S.desk.runs), R.done =:= R.budget, R.reviewed == false.
available(experiments, _, new_campaign).
available(experiments, _, push).
available(experiments, S, step) :- S.desk.paused == false, S.desk.fault == null.
available(experiments, S, campaign) :- S.campaign_available == true.
available(native, _, native_load).
available(native, _, native_preview).
available(native, _, native_make).
available(native, _, native_queue).
available(native, _, native_change).
available(native, _, native_recover).
available(native, _, native_list).
available(native, _, native_attempts).
available(builder, _, save_view).
available(packs, _, pack_preview).
available(packs, _, pack_import).
available(packs, _, pack_report).
available(studio, _, layout_save).
available(studio, _, layout_history).
available(patterns, _, pattern_preview).
available(patterns, _, pattern_save).
available(patterns, _, reduction_graph).
available(patterns, _, reduction_probe).
available(repository, _, scan_repository).
available(repository, _, annotate_artifact).
available(repository, _, inspect_artifact).
available(test, _, test).
available(composites, _, component_list).
available(composites, _, component_check).
available(composites, _, structure).
available(composites, _, class).
available(composites, S, probe) :- S.unprobed = [_|_].
capability(plugins, 'Exact component evaluator', 'Built in • symbolic').
capability(plugins, 'Finite-domain property analysis', 'Built in • deterministic').
capability(interfaces, 'Browser', 'Loopback HTTP • JSON').
capability(interfaces, 'Command line', 'python -m workbench --help').
capability(interfaces, 'Experiment queue', 'SQLite • Python worker').
capability(interfaces, 'Native experiment batches', 'Existing pinned NSR plans and receipts; durable local queue').
capability(interfaces, 'Prolog model export', 'Latest case • worker CLI').

serve :- serve(8080).
serve(Port) :-
    bridge(storage_info, _{}, Paths), setenv('NSR_DATA_ROOT', Paths.data),
    http_server(http_dispatch, [port('127.0.0.1':Port)]).

home(Request) :-
    root_directory(Root), directory_file_path(Root, 'workbench/index.html', File),
    http_reply_file(File, [unsafe(true)], Request).

workbench_asset(Name, Request) :-
    root_directory(Root), directory_file_path(Root, workbench, Directory),
    directory_file_path(Directory, Name, File),
    http_reply_file(File, [unsafe(true)], Request).

python(Exe) :- (getenv('NSR_PYTHON', Exe) -> true ; Exe = path(python)).
bridge(Action, Data, Reply) :-
    python(Exe),
    root_directory(Root),
    process_create(Exe, ['-m', 'workbench.apparatus', Action],
                   [cwd(Root), stdin(pipe(In)), stdout(pipe(Out)), process(PID)]),
    setup_call_cleanup(true, json_write_dict(In, Data), close(In)),
    setup_call_cleanup(true, read_string(Out, _, Text), close(Out)),
    process_wait(PID, Status),
    ( Status == exit(0) -> atom_string(Atom, Text), atom_json_dict(Atom, Reply, [])
    ; throw(error(process_error(Action, Status), _)) ).

% Custom views are persistent declarative facts, never consulted as executable code.
view_condition("always", _).
view_condition("queue_empty", S) :- \+ (member(R,S.native.runs), R.status == "queued").
view_condition("queue_waiting", S) :- member(R,S.native.runs), R.status == "queued", !.
view_condition("has_failure", S) :- member(R,S.native.runs), memberchk(R.status,["failed","interrupted"]), !.
view_condition("has_completed", S) :- member(R,S.native.runs), R.status == "completed", !.
view_tab(S, _{key:Key,title:T,actions:Actions,items:[],custom:true}) :-
    member(V,S.native.views), V.enabled == true,
    view_condition(V.condition,S), T=V.title,
    string_concat("custom:",V.name,Key),
    findall(A,(member(X,V.actions),atom_string(A,X),once(available(_,S,A))),Actions).


% Declarative workspace palette. The generic renderer never executes user code.
% A layout revision records authorship as a label, not an authentication identity.
studio_widget(worker, 'Worker status', _{kind:fields,path:[desk],columns:[
    _{key:online,label:'Online'},_{key:paused,label:'Paused'},_{key:fault,label:'Fault'}]}).
studio_widget(native_runs, 'Native queue', _{kind:table,path:[native,runs],limit:12,columns:[
    _{key:status,label:'Status'},_{key:priority,label:'Priority'},_{key:attempt,label:'Attempt'},_{key:message,label:'Message'}]}).
studio_widget(campaigns, 'Symbolic campaigns', _{kind:table,path:[desk,runs],limit:12,columns:[
    _{key:question,label:'Question'},_{key:done,label:'Done'},_{key:budget,label:'Budget'},_{key:reviewed,label:'Reviewed'}]}).
studio_widget(packs, 'Experiment packs', _{kind:table,path:[packs],limit:12,columns:[
    _{key:name,label:'Pack'},_{key:jobs,label:'Jobs'},_{key:timeout_seconds,label:'Timeout seconds'}]}).
studio_widget(evidence, 'Evidence catalogue', _{kind:table,path:[catalog,artifacts],limit:12,columns:[
    _{key:path,label:'Artifact'},_{key:grade,label:'Grade'},_{key:validity,label:'Validity'}]}).
studio_widget(controls, 'Research controls', _{kind:actions}).
studio_control(desk,pause,'Pause new work').
studio_control(desk,resume,'Resume').
studio_control(desk,enable_refill,'Enable symbolic refill').
studio_control(desk,disable_refill,'Stop symbolic refill').
studio_control(repository,scan_repository,'Rescan evidence').
studio_descriptor(S,D) :- studio_descriptor(S,_,D).
studio_descriptor(S,Id,D) :-
    studio_widget(Id,T,Spec),
    ( Id == controls -> findall(_{action:A,label:L},
        (studio_control(Tab,A,L),once(available(Tab,S,A))),Actions), D=Spec.put(_{id:Id,title:T,actions:Actions})
    ; D=Spec.put(_{id:Id,title:T}) ).
layout_tab(S, _{key:Key,title:T,actions:[],items:[],layout:true,widgets:Widgets}) :-
    member(V,S.layouts), V.enabled == true, T=V.title,
    string_concat("layout:",V.name,Key),
    findall(D,(member(X,V.widgets),atom_string(Id,X),studio_descriptor(S,Id,D)),Widgets).

api(Request) :-
    ( memberchk(x_nsr_workbench('1'), Request), local_host(Request)
    -> catch(dispatch_request(Request), E, failure_reply(E))
    ; reply_json_dict(_{error:"Missing workbench header"}, [status(403)]) ).
% Reject DNS rebinding as well as cross-origin requests (no CORS is enabled).
local_host(Request) :-
    memberchk(host(H),Request),
    ( memberchk(H,['127.0.0.1',localhost])
    ; atom(H), atomic_list_concat([Base,Port],':',H),
      memberchk(Base,['127.0.0.1',localhost]), atom_number(Port,N), between(1,65535,N) ).
auto_work_evidence(Request) :-
    (   memberchk(x_nsr_workbench('1'), Request), local_host(Request)
    ->  (   memberchk(path_info(Path), Request), atom_concat('/', Id, Path),
            bridge(auto_work_download, _{id:Id}, Reply), get_dict(file, Reply, Name)
        ->  http_reply_file(Name, [unsafe(true), cache(false), headers([cache_control('no-store')])], Request)
        ;   reply_json_dict(_{error:"Evidence ZIP is unavailable"}, [status(404)])
        )
    ;   reply_json_dict(_{error:"Missing workbench header"}, [status(403)])
    ).
% Same loopback/Host/custom-header boundary as the Workbench.
query_api(Request) :-
    ( memberchk(x_nsr_workbench('1'),Request), local_host(Request)
    -> ( memberchk(content_length(L),Request), integer(L),between(1,8192,L)
       -> catch((http_read_json_dict(Request,D),
                 (query_console:query(D.query,D.offset,R)
                  -> reply_json_dict(R)
                  ; reply_json_dict(_{error:"Query rejected: check the permitted predicate grammar and limits."},[status(400)]))),
                _,reply_json_dict(_{error:"Query failed, was malformed, or exceeded its resource budget."},[status(400)]))
       ; reply_json_dict(_{error:"Bounded JSON body required."},[status(413)]) )
    ; reply_json_dict(_{error:"Missing workbench header or nonlocal Host."},[status(403)]) ).
failure_reply(E) :- message_to_string(E, S), reply_json_dict(_{error:S}, [status(400)]).
dispatch_request(Request) :-
    ( memberchk(content_length(L),Request), L > 3145728 -> throw(error(resource_error(request_size),_)) ; true ),
    http_read_json_dict(Request, D), atom_string(A, D.action),
    bridge(state, _{}, S),
    ( A == state ->
        findall(_{key:K,title:T,actions:Actions,items:Items},
                (tab(K,T), findall(X,available(K,S,X),Actions),
                 findall(_{name:N,detail:V},capability(K,N,V),Items)), BaseTabs),
        findall(V,view_tab(S,V),CustomTabs),
        findall(V,layout_tab(S,V),Layouts), append([BaseTabs,CustomTabs,Layouts],Tabs),
        findall(W,studio_descriptor(S,W),StudioWidgets),
        research_frontier(Tracks),
        research_goals(Goals),
        reply_json_dict(_{
            tabs:Tabs,
            state:S,
            frontier:Tracks,
            goals:Goals,
            studio_widgets:StudioWidgets
        })
    ; A == design_inspect ->
        bridge(A, D, Report),
        (get_dict(error,Report,_) -> reply_json_dict(Report,[status(400)])
        ; maplist(triage_route(Report.goal.table), Report.worlds, Worlds),
          reply_json_dict(Report.put(worlds,Worlds)))
    ; A == pattern_preview ->
        design_summary(D.pattern, M),
        reply_json_dict(M)
    ; memberchk(A,[reduction_graph,reduction_probe]),
      \+ (is_dict(D.pattern),get_dict(kind,D.pattern,"reduction")) ->
        reply_json_dict(_{error:"Choose a reduction pattern to compile wiring or run a cut screen. For banks and chains choose Check and estimate."},[status(400)])
    ; A == reduction_graph ->
        reduction_graph(D.pattern, G),
        reply_json_dict(G)
    ; A == reduction_probe ->
        reduction_probe(D.pattern, R),
        reply_json_dict(R)
    ; A == pattern_save ->
        design_summary(D.pattern, M),
        bridge(A, D, R),
        (get_dict(error,R,_) -> reply_json_dict(R,[status(400)]) ; reply_json_dict(R.put(summary,M)))
    ; once(available(_, S, A)) ->
        bridge(A, D, R),
        (get_dict(error,R,_) -> reply_json_dict(R,[status(400)]) ; reply_json_dict(R))
    ; reply_json_dict(_{error:"Action unavailable in current state"}, [status(409)]) ).

% The existing pattern store remains content-addressed; dispatch by schema.
design_summary(D,M) :-
    (is_dict(D), get_dict(kind,D,"reduction") -> reduction_summary(D,M) ; pattern_summary(D,M)).

% The local CLI uses the same grammar and emits only JSON on success.
pattern_cli :-
    current_prolog_flag(argv, [Command]),
    json_read_dict(current_input, Pattern),
    cli_pattern_result(Command, Pattern, Result),
    json_write_dict(current_output, Result), nl.

cli_pattern_result(check, Pattern, Result) :- design_summary(Pattern, Result).
cli_pattern_result(compile, Pattern, Result) :- reduction_graph(Pattern, Result).
cli_pattern_result(probe, Pattern, Result) :- reduction_probe(Pattern, Result).
