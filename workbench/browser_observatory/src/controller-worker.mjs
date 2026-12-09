import {tune} from '/controller.mjs';
self.onmessage = ({data:id}) => {
  try { self.postMessage({id,scores:tune(id)}); }
  catch { self.postMessage({error:'Invalid controller task'}); }
};
