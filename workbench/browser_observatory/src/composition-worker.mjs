import {evaluateComposition} from '/composition.mjs';
self.onmessage=({data:id})=>{
  try{const start=performance.now(),receipt=evaluateComposition(id);self.postMessage({receipt,ms:performance.now()-start});}
  catch{self.postMessage({error:'Invalid computation request'});}
};
