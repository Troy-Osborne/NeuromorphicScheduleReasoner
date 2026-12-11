// Public exact reference experiment: no personal inputs or private code.
export const SHARDS=512;
export function evaluateComposition(id) {
  if (!Number.isInteger(id)||id<0||id>=SHARDS) throw new Error('Invalid shard');
  const shared=id>=256,g=(id>>4)&15,h=id&15;
  const gate=(code,x,y)=>(code>>(2*x+y))&1;
  const differences=Array(16).fill(0);
  for(let row=0;row<32;row++){
    const a=(row>>4)&1,b=(row>>3)&1,n=(row>>2)&1,z=(row>>1)&1,q=row&1;
    const left=gate(h,gate(g,a|b,n),shared?n:z);
    const right=gate(h,gate(g,a^b,n),shared?n:z);
    for(let k=0;k<16;k++){
      if(gate(k,left,shared?n:q)!==gate(k,right,shared?n:q))
        differences[k]=(differences[k]|(1<<row))>>>0;
    }
  }
  return {id,differences};
}
export function sessionOptions(duty,shards,minutes){
  if(![5,15,30].includes(duty)||![8,16,32,64].includes(shards)||![1,5,15].includes(minutes))
    throw new Error('Invalid session limits');
  return {duty,shards,minutes};
}
export function delayFor(ms,duty){
  if(!Number.isFinite(ms)||ms<0||![5,15,30].includes(duty))throw new Error('Invalid duty cycle');
  return Math.max(250,Math.ceil(ms*(100-duty)/duty));
}
