(()=>{"use strict";
const $=id=>document.getElementById(id), q=$("query"), status=$("status");
const examples=[
["Build a large composite","or_summary(1024, Gates, Depth, Slots)."],
["Inspect a small composite","or_plan(8, Nodes)."],
["Infer a partially known Boolean function","infer_two_input([row(0,0,0),row(1,1,1)], Tables)."],
["Enumerate XOR","gate(xor, A, B, Y)."],
["Combine two gates","gate(or,A,B,C), gate(and,C,B,Y)."],
["Compare truth tables","rewrite_verdict([0,1,1,1],[0,1,1,0], Verdict)."],
["Enumerate numbers","between(1,45,X)."]];
let receipt=null,busy=false,active="",history=[];
for(const [i,[name]] of examples.entries())$("examples").append(Object.assign(document.createElement("option"),{value:String(i),textContent:name}));
function reset(){receipt=null;$("next").disabled=true;$("copy").disabled=true;$("answers").textContent="";}
function load(s){q.value=s;reset();status.textContent="Query ready. Review and press Run.";}
function controls(){ $("run").disabled=busy;$("next").disabled=busy||!receipt||!receipt.more||q.value!==active; }
async function run(offset=0){
if(busy)return; const query=q.value.trim();if(!query||query.length>2048){status.textContent="Enter 1–2048 characters.";return;}
if(offset===0)reset();busy=true;controls();status.textContent="Running bounded query…";
try{const r=await fetch("/api/query",{method:"POST",headers:{"Content-Type":"application/json","X-NSR-Workbench":"1"},body:JSON.stringify({query,offset})});const d=await r.json();if(!r.ok)throw Error(d.error||"Query rejected");if(q.value.trim()!==query){status.textContent="Editor changed. Run the new query.";return;}
receipt=d;active=q.value;
$("answers").textContent=d.answers.length?d.answers.map((row,i)=>(offset+i+1)+". "+(row.length?row.map(b=>b.name+" = "+b.value).join(", "):"true")).join("\n"):"false (no answers)";
status.textContent=d.answers.length+" answer(s) on this page"+(d.more?" · more available":" · end of permitted page range");
$("copy").disabled=false;
if(!history.includes(query)){history.unshift(query);history=history.slice(0,12);$("history").replaceChildren();for(const text of history){const b=document.createElement("button");b.textContent=text;b.onclick=()=>load(text);$("history").append(b);}}
}catch(e){reset();status.textContent=e.message;}finally{busy=false;controls();}}
async function copy(text){try{await navigator.clipboard.writeText(text);status.textContent="Copied.";}catch{status.textContent="Clipboard unavailable; select and copy manually.";}}
$("example").onclick=()=>load(examples[Number($("examples").value)][1]);
$("run").onclick=()=>run();$("next").onclick=()=>run(receipt.offset+20);$("copy").onclick=()=>receipt&&copy(JSON.stringify(receipt,null,2));
$("share").onclick=()=>{const url=new URL(location.href);url.hash="q="+encodeURIComponent(q.value);copy(url.href);};
q.oninput=()=>{reset();controls();};q.onkeydown=e=>{if(e.ctrlKey&&e.key==="Enter"){e.preventDefault();run();}};
try{load(location.hash.startsWith("#q=")?decodeURIComponent(location.hash.slice(3)):examples[0][1]);}catch{load(examples[0][1]);}
})();