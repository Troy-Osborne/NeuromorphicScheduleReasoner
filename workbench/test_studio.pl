:- begin_tests(studio).
:- use_module(workbench).

test(widget_descriptors) :-
    findall(D,studio_descriptor(_{desk:_{paused:false,refill:false}},D),Ds0),
    include(non_controls,Ds0,Ds),length(Ds,5).
non_controls(D) :- D.id \== controls.

test(ordered_layout) :-
    S=_{layouts:[_{name:"lab",title:"Lab",enabled:true,widgets:["packs","worker"]}]},
    once(layout_tab(S,V)), assertion(V.key=="layout:lab"),
    findall(Id,(member(W,V.widgets),Id=W.id),Ids),assertion(Ids==[packs,worker]).

test(disabled_layout,[fail]) :-
    layout_tab(_{layouts:[_{name:"lab",title:"Lab",enabled:false,widgets:["worker"]}]},_).
:- end_tests(studio).
