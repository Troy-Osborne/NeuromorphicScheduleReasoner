(()=>{"use strict";
const S=NSRSwitchboard,C=NSRInstrument,$=id=>document.getElementById(id);
const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
let source,patch,derived,next=1;
function status(s){$("status").textContent=s;}
function guard(f){return (...a)=>{try{f(...a);}catch(e){status(e.message);}};}
function select(items,value,onchange){const n=el("select");for(const [v,label] of items){const o=el("option",label);o.value=v;n.append(o);}n.value=value;n.onchange=()=>onchange(n.value);return n;}
function label(text,control){const l=el("label",text);l.append(control);return l;}
function change(fn){const draft=JSON.parse(JSON.stringify(patch));fn(draft);patch=S.patch(draft,source.channels.length);derived=null;render();status("Patch changed. Preview to recalculate.");}
function render(){
$("source-label").textContent=source.scope+" · "+source.frames.length+" frames · "+source.channels.join(" / ");
$("nodes").replaceChildren();$("routes").replaceChildren();
for(const [i,n] of patch.graph.entries()){
 const row=el("div");row.className="node "+(n.op==="channel"?"source":"process");
 row.append(el("strong",n.id+" · "+n.op));
 for(let j=0;j<S.ops[n.op];j++)row.append(label("Input "+(j+1),select(patch.graph.slice(0,i).map(v=>[v.id,v.id]),n.inputs[j],guard(v=>change(p=>p.graph[i].inputs[j]=v)))));
 if(n.op==="channel")row.append(label("Source channel",select(source.channels.map((v,j)=>[String(j),v]),String(n.param),guard(v=>change(p=>p.graph[i].param=Number(v))))));
 else if(["constant","scale","threshold","lowpass"].includes(n.op)){const number=el("input");number.type="number";number.step="any";number.value=n.param;number.min=n.op==="lowpass"?0:-1000;number.max=n.op==="lowpass"?1:1000;number.onchange=guard(()=>{try{change(p=>p.graph[i].param=Number(number.value));}catch(e){render();throw e;}});row.append(label("Parameter",number));}
 const del=el("button","Remove");del.disabled=patch.graph.length===1||patch.graph.some(v=>v.inputs.includes(n.id))||Object.values(patch.routes).includes(n.id);del.title=del.disabled?"Disconnect its consumers and output routes first":"Remove unused node";del.onclick=guard(()=>{patch=S.remove(patch,n.id,source.channels.length);derived=null;render();status("Node removed. Preview again.");});row.append(del);$("nodes").append(row);
}
for(const t of S.targets){const row=el("div");row.className="route";row.append(el("strong",t),select(patch.graph.map(n=>[n.id,n.id]),patch.routes[t],guard(v=>change(p=>p.routes[t]=v))));row.lastChild.setAttribute("aria-label","Route "+t);$("routes").append(row);}
$("add").disabled=patch.graph.length>=64;$("trace").disabled=!derived;$("metrics").textContent=derived?"":"Preview required after changes.";
if(!derived){const ctx=$("wave").getContext("2d");ctx.clearRect(0,0,840,220);}
}
function load(s){const valid=C.validateStream(s);const p=S.recipe($("recipe").value,valid.channels);source=valid;patch=p;derived=null;render();preview();}
function demo(){load({schema:"nsr.instrument.frames/1",scope:"synthetic",channels:["sine","cosine"],frames:Array.from({length:400},(_,i)=>({tick:i,time_s:i/20,values:[Math.sin(i*.11),Math.cos(i*.073)]}))});}
function preview(){derived=S.run(patch,source);$("trace").disabled=false;draw();status("Preview calculated locally. No neural experiment has been launched.");}
function draw(){if(!derived)return;const j=derived.channels.indexOf($("plot").value);const a=derived.frames.map(f=>f.values[j]);let lo=Math.min(...a),hi=Math.max(...a);const scale=Math.max(Math.abs(lo),Math.abs(hi),1e-12);const c=$("wave").getContext("2d");c.clearRect(0,0,840,220);c.strokeStyle="#40535b";c.beginPath();c.moveTo(0,110);c.lineTo(840,110);c.stroke();c.strokeStyle="#a6e8ce";c.lineWidth=2;c.beginPath();a.forEach((v,i)=>{const x=10+820*i/Math.max(1,a.length-1),y=110-95*v/scale;i?c.lineTo(x,y):c.moveTo(x,y);});c.stroke();$("metrics").textContent="Output "+derived.channels[j]+" · min "+lo.toPrecision(4)+" · max "+hi.toPrecision(4)+" · "+a.length+" frames";}
function download(obj,name){const url=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:"application/json"}));const a=el("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
async function read(e,limit){const file=e.target.files[0];if(!file||file.size>limit)throw Error("Choose a JSON file within the size limit");return JSON.parse(await file.text());}
for(const [op,text] of Object.entries(S.help)){$("new-op").append(Object.assign(el("option",op+" — "+text),{value:op}));$("help").append(el("p",op+": "+text));}
for(const t of S.targets)$("plot").append(Object.assign(el("option",t),{value:t}));
$("new-op").value="scale";$("demo").onclick=guard(demo);
$("source").onchange=async e=>{try{load(await read(e,12*1024*1024));}catch(err){status(err.message);}finally{e.target.value="";}};
$("use-recipe").onclick=guard(()=>{patch=S.recipe($("recipe").value,source.channels);derived=null;render();preview();});
$("add").onclick=guard(()=>{const op=$("new-op").value;let id;do{id="node"+next++;}while(patch.graph.some(n=>n.id===id));const last=patch.graph.at(-1).id;change(p=>p.graph.push({id,op,inputs:Array(S.ops[op]).fill(last),param:op==="lowpass"?.2:op==="scale"?1:0}));});
$("preview").onclick=guard(preview);$("plot").onchange=guard(draw);
$("save").onclick=guard(()=>download(S.patch(patch,source.channels.length),"nsr-routing.json"));
$("trace").onclick=guard(()=>{if(!derived)throw Error("Preview first");download(derived,"nsr-derived-trace.json");});
$("import").onchange=async e=>{try{const p=S.patch(await read(e,65536),source.channels.length);patch=p;derived=null;render();preview();}catch(err){status(err.message);}finally{e.target.value="";}};
demo();
})();