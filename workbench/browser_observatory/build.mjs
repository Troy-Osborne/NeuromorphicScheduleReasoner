import {readFile,writeFile,mkdir} from 'node:fs/promises';
const assets = {};
for (const [path,file,type] of [['/','index.html','text/html; charset=utf-8'],['/ui.mjs','ui.mjs','text/javascript'],['/client.mjs','client.mjs','text/javascript'],['/controller.mjs','controller.mjs','text/javascript'],['/controller-worker.mjs','controller-worker.mjs','text/javascript'],['/controller-ui.mjs','controller-ui.mjs','text/javascript']]) {
  assets[path] = [type,await readFile('src/'+file,'utf8')];
}
await mkdir('dist/server',{recursive:true});
await writeFile('dist/server/index.js','const assets = '+JSON.stringify(assets)+';\n'+await readFile('src/server.mjs','utf8'));
