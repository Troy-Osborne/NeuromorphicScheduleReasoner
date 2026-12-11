// Independent packed-word reference for three downstream gates.
// Five inputs abnzq, least significant bit is row zero.
export function compositionReference(id) {
  if(!Number.isInteger(id)||id<0||id>=512)throw new Error('Invalid composition shard');
  const shared=id>=256,g=(id>>4)&15,h=id&15;
  const a=0xffff0000,b=0xff00ff00,n=0xf0f0f0f0,z=0xcccccccc,q=0xaaaaaaaa;
  const apply=(code,x,y)=>{
    let out=0;
    for(let i=0;i<4;i++)if(code&(1<<i))out|=(i&2?x:~x)&(i&1?y:~y);
    return out>>>0;
  };
  const before=apply(h,apply(g,a|b,n),shared?n:z);
  const after=apply(h,apply(g,a^b,n),shared?n:z);
  return Array.from({length:16},(_,k)=>(apply(k,before,shared?n:q)^apply(k,after,shared?n:q))>>>0);
}
const compositionCampaign='nsr-or-xor-three-stage-v1',compositionPrefix=compositionCampaign+'/';
async function compositionIds(env){
  const list=await env.BUCKET.list({prefix:compositionPrefix,limit:1000});
  return [...new Set(list.objects.map(o=>o.key.slice(compositionPrefix.length)).filter(k=>/^(0|[1-9][0-9]{0,2})$/.test(k)).map(Number).filter(id=>id<512))].sort((a,b)=>a-b);
}
// Independent replay of a fixed-point scalar controller. Public synthetic data only.
export function controllerReference(id) {
  const initial = [[-12,0],[8,2],[15,-3],[-5,4],[-16,3],[11,-4],[4,5],[-9,-2]];
  return initial.map(pair=>{
    let [position,velocity]=pair, loss=0;
    for(let tick=0;tick!==40;tick++){
      const raw=-(Math.floor(id/8)*position+(id%8)*velocity);
      const rounded=Math.sign(raw)*Math.floor(Math.abs(raw)/4);
      const action=Math.min(6,Math.max(-6,rounded));
      velocity=Math.min(16,Math.max(-16,velocity+action));
      position=position+velocity;
      loss+=Math.abs(position)*4+Math.abs(velocity)+Math.abs(action);
    }
    return loss;
  });
}
const controllerCampaign='nsr-scalar-controller-v1';
const controllerPrefix=controllerCampaign+'/';
// The coordinator replays entire tables with bitwise Boolean functions.
export function reference(id) {
  const mask = 0xffff;
  function compose(code, x, y) {
    const minterms = [~x & ~y, ~x & y, x & ~y, x & y];
    return minterms.reduce((bits, term, i) => bits | ((code & (1 << i)) ? term : 0), 0) & mask;
  }
  return [0xff00 | 0xf0f0, 0xff00 ^ 0xf0f0].map(signal =>
    compose(id & 15, compose(id >> 4, signal, 0xcccc), 0xaaaa));
}
const campaign = 'nsr-or-xor-gate-pairs-v1';
const prefix = campaign + '/';
export default {
  async fetch(req, env) {
    const path = new URL(req.url).pathname;
    const json = (data, status = 200) => Response.json(data, {status,headers:{'Cache-Control':'no-store'}});
    if (req.method === 'GET' && Object.hasOwn(assets, path)) {
      const [type, body] = assets[path];
      return new Response(body,{headers:{'Content-Type':type,'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'none'; script-src 'self'; worker-src 'self'; connect-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}});
    }
    if (['/api/composition-progress','/api/compositions'].includes(path) && req.method === 'GET') {
      const ids=await compositionIds(env);
      if(path==='/api/composition-progress')return json({campaign:compositionCampaign,ids});
      return json({campaign:compositionCampaign,scope:'exact Boolean three-stage difference masks',
        rowOrder:'abnzq binary ascending, row zero at least significant bit',results:ids.map(id=>({id,differences:compositionReference(id)}))});
    }
    if (path === '/api/controllers' && req.method === 'GET') {
      const list=await env.BUCKET.list({prefix:controllerPrefix,limit:128});
      const results=list.objects.map(o=>Number(o.key.slice(controllerPrefix.length)))
        .filter(id=>Number.isInteger(id)&&id>=0&&id<64).sort((a,b)=>a-b)
        .map(id=>({id,scores:controllerReference(id)}));
      return json({campaign:controllerCampaign,scope:'synthetic scalar control only',results});
    }
    if (path === '/api/results' && req.method === 'GET') {
      const list = await env.BUCKET.list({prefix,limit:512});
      const results = list.objects.map(o => Number(o.key.slice(prefix.length))).sort((a,b)=>a-b)
        .map(id => ({id,tables:reference(id)}));
      return json({campaign,scope:'exact Boolean reference',rowOrder:'abnz binary ascending, row zero at least significant bit',results});
    }
    if (!['/api/result','/api/controller','/api/composition'].includes(path) || req.method !== 'POST') return json({error:'Unknown route'},404);
    if (req.headers.get('Content-Type') !== 'application/json') return json({error:'JSON required'},415);
    const reader = req.body?.getReader();
    if (!reader) return json({error:'Missing receipt'},400);
    let bytes = [], length = 0;
    while (true) {
      const {done,value} = await reader.read();
      if (done) break;
      length += value.length;
      if (length > (path==='/api/composition'?512:128)) { await reader.cancel(); return json({error:'Receipt too large'},413); }
      bytes.push(...value);
    }
    let receipt;
    try { receipt = JSON.parse(new TextDecoder().decode(Uint8Array.from(bytes))); }
    catch { return json({error:'Invalid JSON'},400); }
    if(path==='/api/composition'){
      const {id,differences}=receipt??{};
      if(!receipt||Object.keys(receipt).sort().join(',')!=='differences,id'||!Number.isInteger(id)||id<0||id>=512||
        !Array.isArray(differences)||differences.length!==16||!compositionReference(id).every((v,i)=>v===differences[i]))
        return json({error:'Composition receipt failed replay'},422);
      const stored=await env.BUCKET.put(compositionPrefix+id,JSON.stringify({id,differences}),{onlyIf:{etagDoesNotMatch:'*'}});
      return json({id,added:stored!==null});
    }
    if (path === '/api/controller') {
      const {id,scores}=receipt??{};
      if (!receipt || Object.keys(receipt).sort().join(',')!=='id,scores' ||
          !Number.isInteger(id)||id<0||id>=64||!Array.isArray(scores)||scores.length!==8||
          !controllerReference(id).every((v,i)=>v===scores[i])) return json({error:'Controller receipt failed replay'},422);
      const stored=await env.BUCKET.put(controllerPrefix+id,JSON.stringify({id,scores}),{onlyIf:{etagDoesNotMatch:'*'}});
      return json({id,added:stored!==null});
    }
    const {id,tables} = receipt ?? {};
    if (!Number.isInteger(id) || id < 0 || id > 255 || !Array.isArray(tables) || tables.length !== 2 ||
        !reference(id).every((v,i)=>v===tables[i])) return json({error:'Receipt failed replay'},422);
    const stored = await env.BUCKET.put(prefix + id,JSON.stringify({id,tables}),{onlyIf:{etagDoesNotMatch:'*'}});
    return json({id,added:stored !== null});
  }
};
