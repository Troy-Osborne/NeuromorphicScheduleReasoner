/* Switchboard adapter around the existing instrument scalar DAG. No arbitrary code. */
const NSRSwitchboard=(function(C){
"use strict";
const ops={channel:0,constant:0,sum:2,product:2,scale:1,abs:1,delta:1,lowpass:1,threshold:1};
const targets=["grid","shape","sound","text","projector","address"];
const help={channel:"Read a named input channel",constant:"Fixed scalar",sum:"Mix two signals by addition",product:"Multiply or modulate two signals",scale:"Adjust gain (negative reverses sign)",abs:"Magnitude without sign",delta:"Change since the previous frame",lowpass:"Smooth a signal; alpha 0–1",threshold:"1 above threshold, otherwise 0"};
function patch(p,width){
if(!p||p.schema!=="nsr.instrument.routing/1")throw Error("Unsupported routing format");
const graph=C.compile(p.graph,width);
if(!p.routes||Object.keys(p.routes).sort().join(",")!==targets.slice().sort().join(",")||!Object.values(p.routes).every(id=>graph.some(n=>n.id===id)))throw Error("Every output must connect to a valid node");
return {schema:p.schema,graph,routes:{...p.routes}};
}
function recipe(name,channels){
if(!Array.isArray(channels)||!channels.length)throw Error("Load a source first");
const idx=name=>Math.max(0,channels.indexOf(name));
let a=name==="neural"?idx("root_x"):0,b=name==="neural"?idx("root_y"):Math.min(1,channels.length-1);
const graph=[{id:"a",op:"channel",inputs:[],param:a},{id:"b",op:"channel",inputs:[],param:b}];
const add=(id,op,inputs,param=0)=>graph.push({id,op,inputs,param});
if(name==="motion"){add("mix","sum",["a","b"]);add("motion","delta",["mix"]);add("feature","abs",["motion"]);}
else if(name==="neural"){add("mix","abs",["a"]);add("motion","channel",[],channels.includes("root_spike")?idx("root_spike"):b);add("feature","lowpass",["mix"],.2);}
else if(name==="threshold"){add("mix","sum",["a","b"]);add("motion","threshold",["mix"],.4);add("feature","lowpass",["motion"],.2);}
else if(name==="mix"){add("mix","sum",["a","b"]);add("motion","delta",["mix"]);add("feature","lowpass",["mix"],.2);}
else throw Error("Unknown recipe");
return patch({schema:"nsr.instrument.routing/1",graph,routes:{grid:"mix",shape:"feature",sound:"motion",text:"a",projector:"feature",address:"b"}},channels.length);
}
function run(p,s){
C.validateStream(s);const v=patch(p,s.channels.length);let previous=new Map();
const channels=targets.slice();
const frames=s.frames.map(f=>{const result=C.evaluate(v.graph,f.values,previous);previous=result.next;return {tick:f.tick,time_s:f.time_s,values:channels.map(t=>result.out.get(v.routes[t]))};});
return C.validateStream({schema:s.schema,scope:s.scope,channels,frames,provenance:{kind:"derived_scalar_display",source_channels:s.channels.slice(),source_scope:s.scope,routing:v,not_native_measurement:true}});
}
function remove(p,id,width){
if(p.graph.length===1||p.graph.some(n=>n.inputs.includes(id))||Object.values(p.routes).includes(id))throw Error("Disconnect its consumers and outputs first");
return patch({...p,graph:p.graph.filter(n=>n.id!==id)},width);
}
return {ops,targets,help,patch,recipe,run,remove};
})(typeof module!=="undefined"?require("./instrument_core.js"):NSRInstrument);
if(typeof module!=="undefined")module.exports=NSRSwitchboard;
