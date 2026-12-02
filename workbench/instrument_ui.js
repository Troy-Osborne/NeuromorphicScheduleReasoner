(function instrumentUI(){
  "use strict";
  const C=NSRInstrument,$=id=>document.getElementById(id),ctx=$("view").getContext("2d");
  let stream=null,graph=[],state=new Map(),out=new Map(),index=0,timer=null,bytes=[],record=[],recording=false,audio=null,meshCache=null,meshKey="",lastGraphText="",lastRoutes="",manualTick=0,recordSize=0,lattice=new Float64Array(144),latticeSource="",activeAudio=null,lastFrame=null,lastScope="";
  const defaultGraph=[{id:"a",op:"channel",inputs:[],param:0},{id:"b",op:"channel",inputs:[],param:1},{id:"mix",op:"sum",inputs:["a","b"]},{id:"motion",op:"delta",inputs:["mix"]},{id:"smooth",op:"lowpass",inputs:["mix"],param:.2}];
  const routes={grid:"mix",shape:"smooth",sound:"motion",text:"a",projector:"mix",address:"b"};
  $("graph").value=JSON.stringify(defaultGraph,null,2);$("routes").value=JSON.stringify(routes,null,2);
  function report(s){$("status").textContent=s;}
  function safe(fn){return (...args)=>{try{fn(...args)}catch(e){pause();report(e.message);}}}
  function pause(){if(timer!==null)clearInterval(timer);timer=null;}
  function config(width){
    const g=C.compile(JSON.parse($("graph").value),width),r=JSON.parse($("routes").value);
    if(!r||Object.keys(r).sort().join(",")!=="address,grid,projector,shape,sound,text"||!Object.values(r).every(x=>g.some(n=>n.id===x)))throw Error("Each target must bind an existing composite output");
    if(lastGraphText!==$("graph").value||lastRoutes!==$("routes").value){state=new Map();lastGraphText=$("graph").value;lastRoutes=$("routes").value;}
    graph=g;return r;
  }
  function synthetic(){
    return C.validateStream({schema:"nsr.instrument.frames/1",scope:"synthetic",channels:["sine","cosine"],frames:Array.from({length:600},(_,i)=>({tick:i,time_s:i/20,values:[Math.sin(i*.11),Math.cos(i*.073)]}))});
  }
  function load(s){pause();stream=C.validateStream(s);index=0;state=new Map();bytes=[];lattice.fill(0);latticeSource="";$("source").textContent=stream.scope+" • "+stream.channels.join(", ");$("channels").textContent=stream.channels.map((v,i)=>i+": "+v).join(" | ");show(stream.frames[0],stream.scope);index=1;}
  function poly(points,color,stroke="#233d49"){
    ctx.beginPath();points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));ctx.closePath();ctx.fillStyle=color;ctx.fill();ctx.strokeStyle=stroke;ctx.stroke();
  }
  const color=v=>"hsl("+Math.round(200+95*C.clamp(v))+" 75% "+Math.round(32+22*Math.abs(C.clamp(v)))+"%)";
  const iso=p=>[565+100*(p[0]-.52*p[1]),215+52*(p[0]+p[1])-118*p[2]];
  function draw(r){
    const W=ctx.canvas.width,H=ctx.canvas.height;ctx.fillStyle="#0b161c";ctx.fillRect(0,0,W,H);
    const grid=$("gridKind").value,g=out.get(r.grid),shape=C.clamp(out.get(r.shape)),proj=out.get(r.projector);
    ctx.font="13px system-ui";ctx.fillStyle="#d4e8e9";ctx.fillText("Signal lattice",18,22);ctx.fillText("Surface / projector · nearest intersections",420,22);
    const N=12,sz=grid==="hex"?13:grid==="triangle"?26:25,cells=[];
    if($("gridMode").value==="field"){for(let j=0;j<N;j++)for(let i=0;i<N;i++)lattice[j*N+i]=Math.sin(g*2+i*.54+j*.39);}
    for(let j=0;j<N;j++)for(let i=0;i<N;i++){
      const points=C.cell(grid,i,j,sz);cells.push(C.centroid(points));
      poly(points.map(([x,y])=>[x+22,y+48]),color(lattice[j*N+i]));
    }
    const xs=cells.map(p=>p[0]),ys=cells.map(p=>p[1]),minX=Math.min(...xs),maxX=Math.max(...xs),minY=Math.min(...ys),maxY=Math.max(...ys);
    // Quantised amplitude avoids rebuilding an identical mesh on every frame.
    const kind=$("surfaceKind").value,degree=Number($("degree").value),q=Math.round(shape*8)/8,key=kind+":"+degree+":"+q;
    if(!meshCache||meshKey!==key){meshCache=kind==="custom"?customMesh:C.surface(kind,12,q*.4,degree);meshKey=key;}
    const objects=[meshCache]; if($("wall").checked)objects.push(C.surface("wall",4));
    const origin=[0,-.3,2.8];const page=[[-2,-2,0],[2,-2,0],[2,2,0],[-2,2,0]];poly(page.map(iso),"#142c35");
    for(const m of objects){
      const faces=m.faces.map(f=>f.map(i=>m.vertices[i])).sort((a,b)=>a.reduce((s,p)=>s+p[0]+p[1],0)-b.reduce((s,p)=>s+p[0]+p[1],0));
      for(const f of faces)poly(f.map(iso),"#163b48","#37606b");
    }
    const p=iso(origin);ctx.fillStyle="#ffcc80";ctx.beginPath();ctx.arc(...p,5,0,Math.PI*2);ctx.fill();
    let hits=0,miss=0;
    for(let j=0;j<9;j+=2)for(let i=0;i<9;i+=2){
      const cellIndex=j*N+i,[cx,cy]=cells[cellIndex];
      const x=(2*(cx-minX)/(maxX-minX)-1)*.65,y=(2*(cy-minY)/(maxY-minY)-1)*.65;
      const hit=C.project(origin,[x,y-.3,1.75],objects);
      if(!hit){miss++;continue;}if(hit.object!=="background")hits++;
      const end=iso(hit.point);ctx.strokeStyle="#7bb5bd44";ctx.beginPath();ctx.moveTo(...p);ctx.lineTo(...end);ctx.stroke();
      ctx.fillStyle=color(lattice[cellIndex]*C.clamp(proj));ctx.beginPath();ctx.arc(...end,4,0,Math.PI*2);ctx.fill();
    }
    $("hits").textContent=hits+" mesh hits · "+(25-hits-miss)+" background · "+miss+" misses";
  }
  let customMesh=null;
  function show(f,scope,advance=true){
    lastFrame=f;lastScope=scope;
    const r=config(f.values.length),z=C.evaluate(graph,f.values,state);if(advance)state=z.next;out=z.out;
    if(advance){
      if(latticeSource!==scope){lattice.fill(0);latticeSource=scope;}
      if($("gridMode").value==="write")lattice[C.address(out.get(r.address),144)]=C.clamp(out.get(r.grid));
      bytes.push(C.byte((C.clamp(out.get(r.text))+1)/2));if(bytes.length>256)bytes.shift();
    }
    $("bytes").textContent=bytes.map(x=>x.toString(16).padStart(2,"0")).join(" ");
    $("text").textContent=new TextDecoder().decode(new Uint8Array(bytes));
    $("signals").textContent=JSON.stringify(Object.fromEntries(out),null,2);
    draw(r);$("position").textContent="tick "+f.tick+" · source time "+f.time_s.toFixed(3)+" s";
    if(recording&&advance){
      const item={scope,frame:f,graph:graph.map(n=>({...n})),routes:r,display:{grid:$("gridKind").value,grid_mode:$("gridMode").value,surface:$("surfaceKind").value,degree:Number($("degree").value),wall:$("wall").checked,custom:$("surfaceKind").value==="custom"?customMesh:null},wall_time_ms:performance.now()};
      const size=JSON.stringify(item).length;
      if(record.length>=2000||recordSize+size>4000000){recording=false;$("record").textContent="Start observation";report("Observation limit reached; export recorded frames.");}
      else {record.push(item);recordSize+=size;}
    }
  }
  function step(){if(stream&&latticeSource!==stream.scope){state=new Map();bytes=[];}if(!stream||index>=stream.frames.length){pause();report("Playback ended.");return;}show(stream.frames[index++],stream.scope);}
  $("demo").onclick=safe(()=>load(synthetic()));
  $("clearGrid").onclick=safe(()=>{lattice.fill(0);if(lastFrame)show(lastFrame,lastScope,false);});
  $("play").onclick=safe(()=>{pause();if(!stream)load(synthetic());if(index>=stream.frames.length)load(stream);timer=setInterval(safe(step),1000/Number($("speed").value));});
  $("pause").onclick=pause;$("step").onclick=safe(step);
  $("manual").onclick=safe(()=>{pause();if(latticeSource!=="manual"){state=new Map();bytes=[];}const values=[Number($("a").value),Number($("b").value)];$("source").textContent="manual";$("channels").textContent="0: A | 1: B";show({tick:manualTick++,time_s:performance.now()/1000,values},"manual");});
  $("apply").onclick=safe(()=>{config(stream?stream.channels.length:2);if(lastFrame)show(lastFrame,lastScope,false);report("Composite and routing validated.");});
  $("add").onclick=safe(()=>{const g=JSON.parse($("graph").value);const op=$("op").value,inputs=$("inputs").value.split(",").map(x=>x.trim()).filter(Boolean);g.push({id:$("nodeId").value,op,inputs,param:Number($("param").value)});C.compile(g,stream?stream.channels.length:2);$("graph").value=JSON.stringify(g,null,2);report("Feature added. Bind its ID to a target and Apply.");});
  $("load").onchange=async e=>{try{const f=e.target.files[0];if(!f||f.size>12*1024*1024)throw Error("Select JSON stream under 12 MiB");load(JSON.parse(await f.text()));}catch(err){report(err.message);}};
  $("mesh").onchange=async e=>{try{const f=e.target.files[0];if(!f||f.size>1024*1024)throw Error("Mesh max 1 MiB");const m=JSON.parse(await f.text());customMesh=C.mesh(m.vertices,m.faces);meshKey="";$("surfaceKind").value="custom";report("Mesh accepted; apply or step to render.");}catch(err){report(err.message);}};
  $("sound").onclick=async()=>{try{const r=JSON.parse($("routes").value);const x=out.get(r.sound);if(!Number.isFinite(x))throw Error("Apply valid routing first");audio=audio||new AudioContext();await audio.resume();const samples=C.sound($("soundKind").value,x,Number($("hz").value));const buf=audio.createBuffer(1,samples.length,24000);buf.copyToChannel(samples,0);if(activeAudio){try{activeAudio.stop();}catch{}}const src=audio.createBufferSource();activeAudio=src;src.buffer=buf;src.connect(audio.destination);src.onended=()=>{if(activeAudio===src)activeAudio=null;src.disconnect();};src.start();}catch(e){report(e.message);}};
  $("record").onclick=()=>{recording=!recording;if(recording){record=[];recordSize=0;}$("record").textContent=recording?"Stop observation":"Start observation";report(recording?"Recording instrument frames only; no global input capture.":"Observation paused.");};
  function save(obj,name){const url=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}
  $("export").onclick=()=>save({schema:"nsr.instrument.observations/1",scope:"unreviewed_observation",records:record},"nsr-observations.json");
  $("saveGraph").onclick=safe(()=>{const r=config(stream?stream.channels.length:2);save({schema:"nsr.instrument.routing/1",graph,routes:r},"nsr-routing.json");});
  $("loadGraph").onchange=async e=>{try{const f=e.target.files[0];if(!f||f.size>65536)throw Error("Routing file max 64 KiB");const d=JSON.parse(await f.text());if(d.schema!=="nsr.instrument.routing/1")throw Error("Unsupported routing");const g=C.compile(d.graph,stream?stream.channels.length:2);if(!d.routes||Object.keys(d.routes).sort().join(",")!=="address,grid,projector,shape,sound,text"||!Object.values(d.routes).every(x=>g.some(n=>n.id===x)))throw Error("Invalid routes");$("graph").value=JSON.stringify(g,null,2);$("routes").value=JSON.stringify(d.routes,null,2);report("Routing loaded; Apply to use.");}catch(e){report(e.message);}};
  load(synthetic());
})();
