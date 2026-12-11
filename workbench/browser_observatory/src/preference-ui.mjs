// Local explicit pairwise preference ranking. Never calls fetch or storage.
const el=id=>document.getElementById(id),policies=[9,18,27,36],pairs=[];
for(let i=0;i<policies.length;i++)for(let j=i+1;j<policies.length;j++)pairs.push([policies[i],policies[j]]);
let choices=[],index=0,pair=null;
const clip=(x,n)=>Math.max(-n,Math.min(n,x));
function trajectory(id){
  let x=15,v=-3;const points=[x];
  for(let t=0;t<40;t++){const u=clip(Math.trunc((-(id>>3)*x-(id&7)*v)/4),6);v=clip(v+u,16);x+=v;points.push(x);}
  return points;
}
function render(){
  const c=el('motion'),ctx=c.getContext('2d');ctx.clearRect(0,0,c.width,c.height);
  const w=c.width,h=c.height,scale=4,offset=h/2;
  ctx.strokeStyle='#82959c';ctx.setLineDash([6,5]);ctx.beginPath();ctx.moveTo(0,offset);ctx.lineTo(w,offset);ctx.stroke();ctx.setLineDash([]);
  if(!pair)return;
  pair.forEach((id,i)=>{ctx.strokeStyle=i?'#92dfac':'#7eaeef';ctx.lineWidth=3;ctx.beginPath();trajectory(id).forEach((v,t)=>{const x=12+t*(w-24)/40,y=offset-v*scale;t?ctx.lineTo(x,y):ctx.moveTo(x,y);});ctx.stroke();});
}
function show(){
  if(index>=pairs.length){pair=null;render();update();return;}
  pair=pairs[index];render();update();
}
function update(){
  const scores=new Map(policies.map(id=>[id,0]));
  for(const c of choices){if(c.preferred!==null){scores.set(c.preferred,scores.get(c.preferred)+1);const other=c.pair.find(x=>x!==c.preferred);scores.set(other,scores.get(other)-1);}}
  const rank=[...scores].sort((a,b)=>b[1]-a[1]||a[0]-b[0]);
  el('preference').textContent=choices.length+' / '+pairs.length+' comparisons recorded. '+(choices.length?'Local score ranking: '+rank.map(([id,s])=>id+' ('+s+')').join(', ')+'.':'No preferences recorded.');
  for(const id of ['choice-a','choice-b','skip'])el(id).disabled=!pair;
  el('preview').disabled=Boolean(pair)||index>=pairs.length;el('export').disabled=!choices.length;
}
function choose(preferred){if(!pair)return;choices.push({pair:[...pair],preferred});index++;pair=null;show();}
el('preview').onclick=show;
el('choice-a').onclick=()=>{if(pair)choose(pair[0]);};el('choice-b').onclick=()=>{if(pair)choose(pair[1]);};el('skip').onclick=()=>choose(null);
el('reset').onclick=()=>{choices=[];index=0;pair=null;render();update();};
el('export').onclick=()=>{if(!choices.length)return;const url=URL.createObjectURL(new Blob([JSON.stringify({schema:'nsr.local_motion_preferences/1',scenario:[15,-3],scope:'explicit local subjective feedback',choices},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='nsr-local-motion-preferences.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
update();
