const C=require('./instrument_core.js');
const check=(x,m)=>{if(!x)throw Error(m)};
(function tests(C,check){
 const g=C.compile([{id:"a",op:"channel",inputs:[],param:0},{id:"b",op:"scale",inputs:["a"],param:2},{id:"d",op:"delta",inputs:["b"]}],1);
 let z=C.evaluate(g,[.2]);check(z.out.get("d")===0,"initial delta");z=C.evaluate(g,[.7],z.next);check(Math.abs(z.out.get("d")-1)<1e-9,"delta");
 const bad=[()=>C.compile([{id:"a",op:"sum",inputs:["a","a"]}],1),()=>C.compile([{id:"a",op:"channel",inputs:[],param:1}],1),()=>C.mesh([[0,0,0],[1,0,0],[2,0,0]],[[0,1,2]]),()=>C.validateStream({schema:"nsr.instrument.frames/1",scope:"manual",channels:["a"],frames:[{tick:0,time_s:0,values:[NaN]}]})];
 for(const fn of bad){let ok=false;try{fn()}catch{ok=true}check(ok,"reject malformed");}
 for(const [k,n] of [["square",4],["hex",6],["triangle",3]])check(C.cell(k,1,1).length===n,"grid");
 const m=C.mesh([[-1,-1,1],[1,-1,1],[0,1,1]],[[0,1,2]]);
 const h=C.project([0,0,3],[0,0,2],[m]);check(h.object===0&&Math.abs(h.point[2]-1)<1e-9,"nearest hit");check(C.project([0,0,3],[0,0,2],[]).object==="background","page fallback");check(C.project([0,0,3],[0,0,4],[])===null,"miss");
 for(const kind of ["polynomial","wave","torus","wall"])check(C.surface(kind,8).faces.length===128,"surface");
 for(const mode of ["harmonic","spring"]){const samples=C.sound(mode,.8);check(samples.length===12000&&samples.every(x=>Number.isFinite(x)&&Math.abs(x)<=.5)&&samples.some(x=>Math.abs(x)>.001),"audio");}
 check(C.byte(1)===255&&C.byte(-1)===0,"byte");
 check(C.address(-1,144)===0&&C.address(1,144)===143&&C.address(0,144)===72,"address endpoints");
 check(C.centroid(C.cell("square",0,0)).every(x=>x===.5),"cell centroid");
})(C,check);
console.log('Instrument core checks passed');
