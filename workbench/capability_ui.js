(()=>{"use strict";
const $=id=>document.getElementById(id);
const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
function render(){
const rows=NSRLauncher.search($("query").value,$("group").value);
$("count").textContent=rows.length+" capabilities";$("cards").replaceChildren();
for(const item of rows){
const card=el("article");const tag=el("small",item.group+" · "+item.scope);tag.className="tag";
card.append(tag,el("h2",item.name),el("p",item.description));
if(item.link){const a=el("a","Open "+item.name);a.href=item.link;card.append(a);}
if(item.command){const pre=el("pre",item.command),copy=el("button","Copy command");copy.onclick=async()=>{try{await navigator.clipboard.writeText(item.command);copy.textContent="Copied";}catch{const range=document.createRange();range.selectNodeContents(pre);const sel=getSelection();sel.removeAllRanges();sel.addRange(range);copy.textContent="Selected — copy manually";}};card.append(pre,copy);}
const d=el("details"),ol=el("ol");d.append(el("summary","Show me how"));
for(const step of item.steps)ol.append(el("li",step));d.append(ol);card.append(d);$("cards").append(card);
}}
$("query").oninput=render;$("group").onchange=render;render();
})();