// 獨立開發入口：正式 FastAPI 不提供展示頁及新元件檔案。
import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
const assets = new Map(['ui-kit.html','ui-kit.js','ui.js','ui.css','tokens.css','theme.js'].map(name=>['/'+name,name]));
assets.set('/fonts/inter-latin-wght-normal.woff2','fonts/inter-latin-wght-normal.woff2');
assets.set('/vue.js','node_modules/vue/dist/vue.esm-browser.prod.js');
const types = {woff2:'font/woff2',html:'text/html; charset=utf-8',js:'text/javascript',css:'text/css'};
createServer(async(req,res)=>{
  const path = new URL(req.url,'http://localhost').pathname;
  const file = assets.get(path==='/'?'/ui-kit.html':path);
  if(!file){res.writeHead(404);res.end('找不到檔案');return;}
  try {const body=await readFile(new URL(file,import.meta.url));res.writeHead(200,{'Content-Type':types[file.split('.').at(-1)],'Cache-Control':'no-store'});res.end(body);}
  catch {res.writeHead(500);res.end('無法讀取開發資產');}
}).listen(8167,'127.0.0.1',()=>process.stdout.write('基礎元件展示：http://127.0.0.1:8167/ui-kit.html\n'));
