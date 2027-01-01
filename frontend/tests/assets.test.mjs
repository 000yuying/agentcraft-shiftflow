import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {iconNodes,registerUi} from '../ui.js';
import {createSSRApp} from 'vue';
import {renderToString} from 'vue/server-renderer';
const read=name=>readFile(new URL('../'+name,import.meta.url),'utf8');
test('產品與展示不再含文字符號圖示；非品牌 SVG 均為 Lucide',async()=>{
  for(const file of ['ui.js','ui-kit.html','index.html','login.html','404.html','app.js','publish.js']){
    const source=await read(file);
    assert.doesNotMatch(source,/[▦♙✓◷▥⌂⚙▣▯☁◌▤≡⇄◉⌕⚠♧⌁◇⊘⚒▾]/,file);
    for(const [,attrs] of source.matchAll(/<svg\b([^>]*)>/g)){
      if(/viewBox="0 0 48 48"/.test(attrs))continue;
      for(const attr of ['stroke-width="1.8"','stroke="currentColor"','stroke-linecap="round"','stroke-linejoin="round"','aria-hidden="true"'])assert.ok(attrs.includes(attr),`${file}: ${attr}`);
    }
  }
});
test('所有圖示節點經 Vue 輸出且裝飾圖示不取得焦點',async()=>{
  for(const [name,nodes] of Object.entries(iconNodes)){
    const html=await renderToString(registerUi(createSSRApp({template:`<ui-icon name="${name}" />`})));
    assert.match(html,/aria-hidden="true" focusable="false"/);
    for(const node of nodes){assert.ok(html.includes('<'+node.tag));for(const value of Object.values(node.attrs))assert.ok(html.includes(value));}
  }
});
test('Inter 本機 WOFF2、OFL 授權及 font-face 路徑正確',async()=>{
  const css=await read('tokens.css');
  const face=css.match(/@font-face\s*\{([^}]+)\}/)[1];
  assert.match(face,/font-family: "Inter"/);assert.match(face,/font-weight: 100 900/);assert.match(face,/font-display: swap/);assert.match(face,/unicode-range: U\+0000-00FF/);
  const path=face.match(/url\("\.\/(fonts\/[^"\)]+)"\)/)[1];
  const bytes=await readFile(new URL('../'+path,import.meta.url));assert.equal(bytes.subarray(0,4).toString(),'wOF2');
  assert.match(await read('fonts/Inter-LICENSE'),/SIL OPEN FONT LICENSE/);
  assert.match(await read('icons/LICENSE'),/ISC License/);
  assert.match(await read('dev-ui.mjs'),/assets.set\('\/fonts\/inter-latin-wght-normal.woff2','fonts\/inter-latin-wght-normal.woff2'\)/);
  assert.doesNotMatch(css,/https?:\/\//);
});
test('Docker 映像會帶入字型，示範站才不會回 500',async()=>{
  assert.match(await read('../Dockerfile'),/^COPY frontend\/fonts \/app\/frontend\/fonts$/m);
});
