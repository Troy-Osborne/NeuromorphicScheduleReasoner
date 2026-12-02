/* Bounded display adapters; no scientific evidence authority. */
const NSRInstrument = (function instrumentCore(){
  "use strict";
  const fail=(m)=>{throw Error(m)}, finite=x=>typeof x==="number"&&Number.isFinite(x), clamp=(x,a=-1,b=1)=>Math.max(a,Math.min(b,x));
  const integer=(x,a,b)=>Number.isInteger(x)&&x>=a&&x<=b;
  const vector=(v,n)=>Array.isArray(v)&&v.length===n&&v.every(finite);
  const ops={channel:0,constant:0,sum:2,product:2,scale:1,abs:1,delta:1,lowpass:1,threshold:1};
  function compile(graph,width){
    if(!integer(width,1,128)||!Array.isArray(graph)||graph.length<1||graph.length>64)fail("Graph: 1–64 nodes; 1–128 channels");
    const ids=new Set();
    return graph.map(n=>{
      if(!n||typeof n.id!=="string"||!/^[a-zA-Z][a-zA-Z0-9_]{0,31}$/.test(n.id)||ids.has(n.id)||!Object.hasOwn(ops,n.op)||!Array.isArray(n.inputs)||n.inputs.length!==ops[n.op]||!n.inputs.every(i=>ids.has(i)))fail("Invalid node or forward/cyclic binding");
      const p=n.param??0;
      if(!finite(p)||Math.abs(p)>1000||(n.op==="channel"&&!integer(p,0,width-1))||(n.op==="lowpass"&&(p<0||p>1)))fail("Invalid parameter");
      ids.add(n.id);return {id:n.id,op:n.op,inputs:[...n.inputs],param:p};
    });
  }
  function evaluate(graph,values,previous=new Map()){
    if(!Array.isArray(values)||!values.every(finite))fail("Nonfinite signal");
    const out=new Map(),next=new Map();
    for(const n of graph){
      const [a,b]=n.inputs.map(i=>out.get(i));let v;
      switch(n.op){
      case "channel":v=values[n.param];break;case "constant":v=n.param;break;
      case "sum":v=a+b;break;case "product":v=a*b;break;case "scale":v=a*n.param;break;case "abs":v=Math.abs(a);break;
      case "delta":v=previous.has(n.id)?a-previous.get(n.id):0;next.set(n.id,a);break;
      case "lowpass":v=previous.has(n.id)?previous.get(n.id)+(a-previous.get(n.id))*n.param:a;next.set(n.id,v);break;
      case "threshold":v=Number(a>=n.param);break;
      default:fail("Unknown op");
      }
      if(!finite(v))fail("Nonfinite derived signal");out.set(n.id,v);
    }return {out,next};
  }
  function validateStream(s){
    if(!s||s.schema!=="nsr.instrument.frames/1"||!["synthetic","substrate_simulation","manual"].includes(s.scope)||!Array.isArray(s.channels)||!integer(s.channels.length,1,128)||new Set(s.channels).size!==s.channels.length||!s.channels.every(x=>typeof x==="string"&&x.length>0&&x.length<=80)||!Array.isArray(s.frames)||!integer(s.frames.length,1,12000))fail("Invalid stream");
    let last=-1;
    for(const f of s.frames){
      if(!f||!integer(f.tick,0,Number.MAX_SAFE_INTEGER)||f.tick<=last||!finite(f.time_s)||f.time_s<0||!vector(f.values,s.channels.length))fail("Invalid frame");
      last=f.tick;
    }
    for(let i=1;i<s.frames.length;i++)if(s.frames[i].time_s<s.frames[i-1].time_s)fail("Time went backwards");
    return s;
  }
  function cell(kind,i,j,size=1){
    if(!["square","hex","triangle"].includes(kind)||!integer(i,0,63)||!integer(j,0,63)||!finite(size)||size<=0)fail("Invalid cell");
    if(kind==="square")return [[i*size,j*size],[(i+1)*size,j*size],[(i+1)*size,(j+1)*size],[i*size,(j+1)*size]];
    if(kind==="hex"){const x=Math.sqrt(3)*size*(i+j%2/2),y=1.5*size*j;return Array.from({length:6},(_,k)=>[x+size*Math.cos(Math.PI/6+k*Math.PI/3),y+size*Math.sin(Math.PI/6+k*Math.PI/3)]);}
    const h=Math.sqrt(3)*size/2,x=i*size/2,y=j*h;
    return (i+j)%2===0?[[x,y+h],[x+size/2,y],[x+size,y+h]]:[[x,y],[x+size,y],[x+size/2,y+h]];
  }
  function address(x,n){if(!finite(x)||!integer(n,1,4096))fail("Invalid grid address");return Math.min(n-1,Math.floor((clamp(x)+1)*n/2));}
  function centroid(points){return points[0].map((_,k)=>points.reduce((s,p)=>s+p[k],0)/points.length);}
  const sub=(a,b)=>a.map((x,i)=>x-b[i]),add=(a,b)=>a.map((x,i)=>x+b[i]),mul=(a,t)=>a.map(x=>x*t),dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  function mesh(vertices,faces){
    if(!Array.isArray(vertices)||!integer(vertices.length,3,2500)||!vertices.every(v=>vector(v,3)&&v.every(x=>Math.abs(x)<=100))||!Array.isArray(faces)||!integer(faces.length,1,4800)||!faces.every(f=>Array.isArray(f)&&f.length===3&&new Set(f).size===3&&f.every(i=>integer(i,0,vertices.length-1))))fail("Invalid bounded triangle mesh");
    for(const f of faces){const n=cross(sub(vertices[f[1]],vertices[f[0]]),sub(vertices[f[2]],vertices[f[0]]));if(dot(n,n)<1e-18)fail("Degenerate triangle");}
    return {vertices,faces};
  }
  function surface(kind,n,amplitude=0.5,degree=3){
    if(!integer(n,4,32)||!finite(amplitude)||Math.abs(amplitude)>3||!integer(degree,3,8))fail("Invalid surface");
    if(!["polynomial","wave","torus","wall"].includes(kind))fail("Unknown surface");
    const vertices=[],faces=[];
    for(let j=0;j<=n;j++)for(let i=0;i<=n;i++){
      const x=2*i/n-1,y=2*j/n-1,u=2*Math.PI*i/n,v=2*Math.PI*j/n;
      if(kind==="torus"){const q=.65+.23*Math.cos(v);vertices.push([q*Math.cos(u),q*Math.sin(u),.7+.23*Math.sin(v)]);}
      else if(kind==="wall")vertices.push([x,0.25*y,.5+.45*y]);
      else vertices.push([x,y,.55+amplitude*(kind==="wave"?Math.sin(3*x)*Math.cos(3*y):(Math.pow(x,degree)-Math.pow(y,degree))/2)]);
    }
    for(let j=0;j<n;j++)for(let i=0;i<n;i++){const a=j*(n+1)+i,b=a+1,c=a+n+1,d=c+1;faces.push([a,b,c],[b,d,c]);}
    return mesh(vertices,faces);
  }
  function rayTriangle(o,d,a,b,c){
    const e1=sub(b,a),e2=sub(c,a),p=cross(d,e2),det=dot(e1,p);
    if(Math.abs(det)<1e-10)return null;
    const tvec=sub(o,a),u=dot(tvec,p)/det;if(u<-1e-9||u>1+1e-9)return null;
    const q=cross(tvec,e1),v=dot(d,q)/det;if(v<-1e-9||u+v>1+1e-9)return null;
    const t=dot(e2,q)/det;return t>1e-8?t:null;
  }
  function project(o,point,objects){
    if(!vector(o,3)||!vector(point,3))fail("Invalid ray");
    const d=sub(point,o);if(dot(d,d)<1e-15)fail("Zero ray");
    let best=d[2]!==0?-o[2]/d[2]:Infinity,id="background";
    if(best<=0)best=Infinity;
    for(let k=0;k<objects.length;k++){
      const m=objects[k];
      for(const f of m.faces){const t=rayTriangle(o,d,...f.map(i=>m.vertices[i]));if(t!==null&&t<best){best=t;id=k;}}
    }return Number.isFinite(best)?{object:id,t:best,point:add(o,mul(d,best))}:null;
  }
  function sound(mode,excitation,frequency=220,seconds=.5,sampleRate=24000){
    if(!["harmonic","spring"].includes(mode)||!finite(excitation)||!finite(frequency)||frequency<40||frequency>800||!finite(seconds)||seconds<=0||seconds>2||!integer(sampleRate,16000,48000))fail("Invalid audio settings");
    const n=Math.floor(sampleRate*seconds),out=new Float32Array(n),e=clamp(excitation),dt=1/sampleRate;
    let x=[e,0,0],v=[0,0,0],w=2*Math.PI*frequency,k=w*w,link=.15*k;
    for(let i=0;i<n;i++){
      let s=0;
      if(mode==="harmonic"){for(let h=1;h<=4;h++)s+=e*Math.sin(w*h*i*dt)*Math.exp(-4*i*dt)/h;s*=.2;}
      else{const acc=x.map((z,j)=>-k*z-18*v[j]+link*((j?x[j-1]-z:0)+(j<2?x[j+1]-z:0)));v=v.map((z,j)=>z+dt*acc[j]);x=x.map((z,j)=>z+dt*v[j]);s=.35*x[1];}
      out[i]=clamp(s,-.5,.5)*Math.min(1,i/100,(n-i)/100);
    }return out;
  }
  function byte(x){if(!finite(x))fail("Invalid byte source");return Math.round(clamp(x,0,1)*255);}
  return {compile,evaluate,validateStream,cell,address,centroid,mesh,surface,project,sound,byte,clamp};
})();
if(typeof module!=='undefined')module.exports=NSRInstrument;
