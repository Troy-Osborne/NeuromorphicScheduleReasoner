(()=>{"use strict";
const U=NSRUserbench,$=id=>document.getElementById(id),canvas=$("field"),ctx=canvas.getContext("2d");
let session=U.preset("xor"),asset=null;
const status=s=>$("status").textContent=s;
const guard=fn=>(...a)=>{try{fn(...a);}catch(e){status(e.message);}};
function settings(){return {version:1,seed:$("seed").valueAsNumber,size:$("size").valueAsNumber,rows:session.rows};}
function invalid(){asset=null;render();status("Dataset/settings changed. Train again to create a new asset.");}
function validPoint(x,y){if(!Number.isFinite(x)||!Number.isFinite(y)||Math.abs(x)>1||Math.abs(y)>1)throw Error("Coordinates must be in −1 to 1.");}
function add(x,y){validPoint(x,y);const r={x,y,label:Number($("label").value),split:$("split").value};if(session.rows.length>=1000)throw Error("Dataset limit reached");if(session.rows.some(p=>p.x===x&&p.y===y&&(p.label!==r.label||p.split!==r.split)))throw Error("Point already belongs to another label or split");session={...session,rows:[...session.rows,r]};invalid();}
function render(){
 const teach=session.rows.filter(r=>r.split==="teach").length;$("dataset").textContent=teach+" teaching points · "+(session.rows.length-teach)+" checking points";
 $("metrics").replaceChildren();$("save").disabled=!asset;$("show-spikes").disabled=!asset;
 ctx.clearRect(0,0,320,320);ctx.fillStyle="#101d23";ctx.fillRect(0,0,320,320);
 // Keep browser redraw work bounded: 16x16 spike-code preview.
 if(asset){const n=$("mode").value==="snn"?16:32,step=320/n;for(let j=0;j<n;j++)for(let i=0;i<n;i++){
 const x=2*(i+.5)/n-1,y=1-2*(j+.5)/n;const score=$("mode").value==="ann"?U.predict(asset.nodes,x,y):U.spike(asset.nodes,x,y,asset.ticks);
 ctx.globalAlpha=.2+.6*Math.abs(2*score-1);ctx.fillStyle=score>=.5?"#d98248":"#318e87";ctx.fillRect(i*step,j*step,step,step);
 }}
 ctx.globalAlpha=1;
 for(const p of session.rows){const x=(p.x+1)*160,y=(1-p.y)*160;ctx.fillStyle=p.label?"#d98248":"#318e87";ctx.strokeStyle="white";ctx.beginPath();if(p.split==="teach")ctx.arc(x,y,4,0,Math.PI*2);else ctx.rect(x-4,y-4,8,8);ctx.fill();ctx.stroke();}
 if(asset){for(const k of ["teach","check"]){const r=asset.metrics[k],tr=document.createElement("tr");for(const v of [k,r.ann+"/"+r.total,r.snn+"/"+r.total,r.agreement+"/"+r.total]){const td=document.createElement("td");td.textContent=v;tr.append(td);}$("metrics").append(tr);}
 const r=asset.metrics.check;$("readiness").textContent=r.total?"Check accuracy: ANN "+Math.round(100*r.ann/r.total)+"%, spike code "+Math.round(100*r.snn/r.total)+"%. Save only if it meets your task requirements; this is not blind evidence.":"No checking examples. Save for development only.";
 }else $("readiness").textContent="Train a network to compare results.";
 const raster=$("raster").getContext("2d");raster.clearRect(0,0,640,220);
}
$("preset").onclick=guard(()=>{session=U.preset($("task").value,$("seed").valueAsNumber,$("size").valueAsNumber);invalid();});
$("clear").onclick=()=>{session={...settings(),rows:[]};invalid();};
$("record").onclick=guard(()=>add($("x").valueAsNumber,$("y").valueAsNumber));
$("undo").onclick=()=>{session={...session,rows:session.rows.slice(0,-1)};invalid();};
canvas.onclick=guard(e=>{const r=canvas.getBoundingClientRect();const round=v=>Math.max(-1,Math.min(1,Math.round(v*100)/100));add(round(2*(e.clientX-r.left)/r.width-1),round(1-2*(e.clientY-r.top)/r.height));});
for(const id of ["seed","size","ticks"])$(id).onchange=invalid;
$("mode").onchange=render;
$("train").onclick=guard(()=>{asset=U.build(settings(),Number($("ticks").value),$("name").value);session=asset.session;render();status("Trained and evaluated. Exact weights are ready to export.");});
$("show-spikes").onclick=guard(()=>{if(!asset)return;const x=$("x").valueAsNumber,y=$("y").valueAsNumber;validPoint(x,y);const r=U.spike(asset.nodes,x,y,asset.ticks,true),c=$("raster").getContext("2d");c.clearRect(0,0,640,220);const h=220/r.streams.length,w=640/asset.ticks;for(const [j,events] of r.streams.entries())for(const [i,v] of events.entries())if(v){c.fillStyle=v>0?"#a6e8ce":"#d98248";c.fillRect(i*w,j*h,Math.max(1,w-1),Math.max(1,h-1));}$("probe").textContent="ANN "+U.predict(asset.nodes,x,y).toFixed(3)+" · spike rate "+r.score.toFixed(3)+" · rows: input X, input Y, network nodes; columns: per-node local window (not global time).";});
$("save").onclick=guard(()=>{if(!asset)return;const saved=U.validate({...asset,name:$("name").value});const url=URL.createObjectURL(new Blob([JSON.stringify(saved,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="my-network.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);status("Export requested. Keep the downloaded JSON.");});
$("load").onchange=async e=>{try{const f=e.target.files[0];if(!f||f.size>1024*1024)throw Error("Choose JSON up to 1 MiB");const d=JSON.parse(await f.text());if(d.schema==="nsr.pretrained_network/1"){asset=U.validate(d);session=asset.session;$("ticks").value=asset.ticks;$("name").value=asset.name;}else{const s={version:d.version,seed:d.seed,size:d.size,rows:d.rows};Learning.validate(s);session=s;asset=null;}$("seed").value=session.seed;$("size").value=session.size;render();status(asset?"Frozen weights restored without training.":"Teaching data restored. Train to create an asset.");}catch(err){status(err.message);}finally{e.target.value="";}};
render();
})();