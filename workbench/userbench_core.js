"use strict";
const NSRUserbench=(()=>{
const LearningCore=typeof module!=="undefined"?require("./learning_core.js"):Learning;
const SCHEMA="nsr.pretrained_network/1";
const TICKS=[16,32,64,128];
function require(ok,msg){if(!ok)throw Error(msg);}
function fields(o,keys){return o&&typeof o==="object"&&!Array.isArray(o)&&Object.keys(o).sort().join(",")===keys.split(" ").sort().join(",");}
function finite(v,bound=100){return typeof v==="number"&&Number.isFinite(v)&&Math.abs(v)<=bound;}
function validateSession(s){
require(fields(s,"version seed size rows"),"Invalid training data fields");
LearningCore.validate(s);
const points=new Map();
for(const r of s.rows){
 require(fields(r,"x y label split"),"Invalid example fields");
 const key=JSON.stringify([r.x,r.y]);require(!points.has(key)||points.get(key)===r.label,"Conflicting labels at same point");points.set(key,r.label);
}
require(new Set(s.rows.filter(r=>r.split==="teach").map(r=>r.label)).size===2,"Teach both classes.");
return s;
}
function preset(name,seed=7,size=12){
require(["xor","or","and","circle"].includes(name),"Unknown preset");
const rows=[];
for(let i=0;i<9;i++)for(let j=0;j<9;j++){
 const x=(i-4)/4,y=(j-4)/4;
 const label=name==="xor"?Number((x>0)!==(y>0)):name==="or"?Number(x>0||y>0):name==="and"?Number(x>0&&y>0):Number(x*x+y*y<.55);
 // Fixed disjoint grid; check set is public development evaluation, not blind.
 rows.push({x,y,label,split:(i+2*j)%4===0?"check":"teach"});
}
return validateSession({version:1,seed,size,rows});
}
function validateNodes(nodes,size){
require(Array.isArray(nodes)&&nodes.length===size+1,"Network size mismatch");
for(const [i,n] of nodes.entries()){
 require(fields(n,"parents weights bias")&&Array.isArray(n.parents)&&n.parents.length>0&&n.parents.length<=34&&
   new Set(n.parents).size===n.parents.length&&n.parents.every(p=>Number.isInteger(p)&&p>=0&&p<i+2)&&
   Array.isArray(n.weights)&&n.weights.length===n.parents.length&&n.weights.every(w=>finite(w))&&finite(n.bias),"Invalid network node");
}
return nodes;
}
function counts(value,ticks){
 // Signed rate code; bounded input, deterministic round-half-up.
 const n=Math.floor(Math.abs(Math.max(-1,Math.min(1,value)))*ticks+.5);
 return value<0?-n:n;
}
function events(n,ticks){
 let phase=0;const sign=Math.sign(n),out=[];
 for(let t=0;t<ticks;t++){phase+=Math.abs(n);if(phase>=ticks){out.push(sign);phase-=ticks;}else out.push(0);}
 return out;
}
function spike(nodes,x,y,ticks,trace=false){
 require(TICKS.includes(ticks),"Unsupported coding window");
 // Layerwise spike-count communication: each DAG node gets its own window.
 // Synaptic drive is the integrated weighted signed events plus bias.
 const streams=[events(counts(x,ticks),ticks),events(counts(y,ticks),ticks)];
 for(const [i,n] of nodes.entries()){
   let z=n.bias;
   for(let j=0;j<n.parents.length;j++){const total=streams[n.parents[j]].reduce((a,b)=>a+b,0);z+=n.weights[j]*total/ticks;}
   const value=i===nodes.length-1?1/(1+Math.exp(-z)):Math.tanh(z);
   streams.push(events(counts(value,ticks),ticks));
 }
 const score=streams.at(-1).reduce((a,b)=>a+b,0)/ticks;
 return trace?{score,streams}:score;
}
function report(s,nodes,ticks){
 const rows=s.rows.map(r=>{const ann=LearningCore.predict(nodes,r.x,r.y),snn=spike(nodes,r.x,r.y,ticks);return {split:r.split,label:r.label,ann:Number(ann>=.5),snn:Number(snn>=.5)};});
 const splits={};
 for(const split of ["teach","check"]){const a=rows.filter(r=>r.split===split);splits[split]={total:a.length,ann:a.filter(r=>r.ann===r.label).length,snn:a.filter(r=>r.snn===r.label).length,agreement:a.filter(r=>r.ann===r.snn).length};}
 return splits;
}
function build(session,ticks,name){
 validateSession(session);require(TICKS.includes(ticks),"Unsupported coding window");
 require(typeof name==="string"&&name.trim().length>0&&name.length<=80,"Enter a name up to 80 characters");
 const nodes=validateNodes(LearningCore.train(session),session.size);
 return {schema:SCHEMA,kind:"ann_signed_rate_network",scope:"learned_development_only",name,session:JSON.parse(JSON.stringify(session)),nodes,ticks,metrics:report(session,nodes,ticks),physical_status:"unknown",execution_authority:"none"};
}
function validate(a){
 require(fields(a,"schema kind scope name session nodes ticks metrics physical_status execution_authority")&&a.schema===SCHEMA&&a.kind==="ann_signed_rate_network"&&a.scope==="learned_development_only"&&a.physical_status==="unknown"&&a.execution_authority==="none","Invalid asset scope");
 require(typeof a.name==="string"&&a.name.trim().length>0&&a.name.length<=80,"Invalid name");
 validateSession(a.session);validateNodes(a.nodes,a.session.size);require(TICKS.includes(a.ticks),"Invalid ticks");
 const r=report(a.session,a.nodes,a.ticks);
 for(const k of ["teach","check"]){require(fields(a.metrics[k],"total ann snn agreement")&&Object.keys(r[k]).every(v=>r[k][v]===a.metrics[k][v]),"Metric replay mismatch");}
 require(fields(a.metrics,"teach check"),"Invalid metrics");
 return a;
}
return {TICKS,preset,validateSession,build,validate,spike,report,predict:LearningCore.predict};
})();
if(typeof module!=="undefined")module.exports=NSRUserbench;
