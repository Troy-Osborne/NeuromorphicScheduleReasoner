// Loopback-only Node 22 preview of the same public synthetic task API.
import {createServer} from 'node:http';
import {mkdir,readFile,readdir,lstat,open,link,unlink,rmdir} from 'node:fs/promises';
import {join,resolve} from 'node:path';
import {randomUUID} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import app,{reference,controllerReference,compositionReference} from './dist/server/index.js';
const kinds=new Map([
  ['nsr-or-xor-gate-pairs-v1',[256,'tables',reference]],
  ['nsr-scalar-controller-v1',[64,'scores',controllerReference]],
  ['nsr-or-xor-three-stage-v1',[512,'differences',compositionReference]]
]);
function validate(key,value){
  const m=/^([a-z0-9-]+)\/(0|[1-9][0-9]{0,2})$/.exec(key);
  if(!m||!kinds.has(m[1]))throw Error('Unknown ledger key');
  const [limit,field,replay]=kinds.get(m[1]),id=Number(m[2]);
  if(id>=limit||typeof value!=='string'||Buffer.byteLength(value)>512)throw Error('Invalid receipt size or identity');
  const r=JSON.parse(value),expected=replay(id);
  if(!r||Object.keys(r).sort().join(',')!==[field,'id'].sort().join(',')||r.id!==id||
     !Array.isArray(r[field])||r[field].length!==expected.length||!expected.every((x,i)=>x===r[field][i]))
    throw Error('Stored receipt fails replay');
}
const filename=key=>key.replace('/','--')+'.json';
async function store(folder){
  folder=resolve(folder);
  await mkdir(folder,{recursive:true,mode:0o700});
  if(!(await lstat(folder)).isDirectory())throw Error('Ledger must be a directory');
  const lock=join(folder,'.owner');
  await mkdir(lock,{mode:0o700}); // exclusive local writer; stale lock requires operator review
  const records=new Map();
  try{
    for(const entry of await readdir(folder,{withFileTypes:true})){
      if(entry.name==='.owner')continue;
      if(!entry.isFile()||!entry.name.endsWith('.json'))throw Error('Unexpected ledger entry; inspect before restarting');
      const key=entry.name.slice(0,-5).replace(/--([0-9]+)$/,'/$1');
      if(filename(key)!==entry.name||(await lstat(join(folder,entry.name))).size>512)throw Error('Invalid ledger entry');
      const text=await readFile(join(folder,entry.name),'utf8');validate(key,text);
      records.set(key,text);
    }
  }catch(e){await rmdir(lock);throw e;}
  let pending=Promise.resolve();
  return {
    async list({prefix,limit}){
      return {objects:[...records.keys()].filter(k=>k.startsWith(prefix)).sort().slice(0,limit).map(key=>({key}))};
    },
    put(key,value,options){
      const write=async()=>{
        if(options?.onlyIf?.etagDoesNotMatch!=='*')throw Error('Conditional create required');
        validate(key,value);
        if(records.has(key))return null;
        const tmp=join(folder,'.pending-'+randomUUID()),final=join(folder,filename(key));
        const handle=await open(tmp,'wx',0o600);
        try{
          try{await handle.writeFile(value,'utf8');await handle.sync();}
          finally{await handle.close();}
          await link(tmp,final); // atomic no-overwrite publication
          records.set(key,value);
          return {};
        }finally{await unlink(tmp);}
      };
      const task=pending.then(write);
      pending=task.catch(()=>{});
      return task;
    },
    async close(){await pending;await rmdir(lock);}
  };
}

export async function launch(folder,port=8094){
  if(!Number.isInteger(port)||port<0||port>65535)throw Error('Invalid port');
  const bucket=await store(folder);
  let active=0;
  const server=createServer({requestTimeout:10000,headersTimeout:5000,maxHeaderSize:8192},async(req,res)=>{
    function reject(code,text){
      if(!res.headersSent)res.writeHead(code,{'Content-Type':'text/plain; charset=utf-8','Connection':'close','Cache-Control':'no-store'});
      res.end(text);
    }
    if(active>=4){reject(503,'Preview busy');return;}
    active++;
    try{
      if(!['GET','POST'].includes(req.method)||!req.url?.startsWith('/')||req.url.startsWith('//')){reject(400,'Invalid request');return;}
      let body=[];
      if(req.method==='POST'){
        let bytes=0;
        for await(const chunk of req){
          bytes+=chunk.length;
          if(bytes>512){reject(413,'Request too large');return;}
          body.push(chunk);
        }
      }
      const headers={};
      if(req.headers['content-type'])headers['Content-Type']=req.headers['content-type'];
      const request=new Request('http://127.0.0.1'+req.url,{method:req.method,headers,
        ...(req.method==='POST'?{body:Buffer.concat(body)}:{})});
      const reply=await app.fetch(request,{BUCKET:bucket});
      res.writeHead(reply.status,{...Object.fromEntries(reply.headers),'Connection':'close'});
      res.end(Buffer.from(await reply.arrayBuffer()));
    }catch(e){reject(500,'Preview error; inspect local ledger and restart if needed.');}
    finally{active--;}
  });
  server.maxConnections=8;server.setTimeout(10000,s=>s.destroy());
  try{
    await new Promise((ok,fail)=>{server.once('error',fail);server.listen(port,'127.0.0.1',ok);});
  }catch(e){await bucket.close();throw e;}
  return {port:server.address().port,close:async()=>{
    await new Promise((ok,fail)=>server.close(e=>e?fail(e):ok()));
    await bucket.close();
  }};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
  if(!process.argv[2]){console.error('Usage: node preview.mjs PRIVATE_LEDGER_DIR [port]');process.exit(2);}
  const instance=await launch(process.argv[2],process.argv[3]===undefined?8094:Number(process.argv[3]));
  console.log('Private browser preview: http://127.0.0.1:'+instance.port+'/research');
  let stopping=false;
  async function stop(){if(stopping)return;stopping=true;await instance.close();}
  process.once('SIGINT',stop);process.once('SIGTERM',stop);
}
