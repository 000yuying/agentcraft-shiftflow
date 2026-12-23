import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
const read = name => readFile(new URL('../'+name, import.meta.url), 'utf8');
const script = html => html.match(/<script type="module">([\s\S]*?)<\/script>/)?.[1];
async function action(file, referrer='', length=1) {
  const calls=[]; let click;
  vm.runInNewContext(script(await read(file)), {
    URL, document:{referrer,querySelector:()=>({addEventListener:(_,fn)=>{click=fn;}})},
    history:{length,back:()=>calls.push('back')},
    location:{origin:'https://shiftflow.test',assign:p=>calls.push(p),reload:()=>calls.push('reload')},
  });
  click(); return calls;
}
test('404 返回：同源前頁才返回，直接進入、跨站與無效來源回班表',async()=>{
  assert.deepEqual(await action('404.html','https://shiftflow.test/workers',2),['back']);
  for(const ref of ['', 'https://outside.test/', 'invalid']) assert.deepEqual(await action('404.html',ref,2),['/']);
  assert.deepEqual(await action('404.html','https://shiftflow.test/',1),['/']);
});
test('500 重試僅重新載入頁面，不重送寫入',async()=>{
  assert.deepEqual(await action('500.html'),['reload']);
});
test('四頁具標題、絕對路徑與安全返回，缺少資料不宣稱成功',async()=>{
  for(const file of ['404.html','500.html','403.html','maintenance.html']) {
    const html=await read(file);
    assert.match(html, /lang="zh-Hant-TW"/);
    assert.match(html, /aria-labelledby="error-title"/);
    for(const asset of ['/tokens.css','/app.css','/theme.js'])assert.ok(html.includes('"'+asset+'"'));
    assert.match(html,/href="\/"/);
    assert.doesNotMatch(html,/EV-\d|40%|04:00|HQ-002|已收到通知|資料也沒有遺失|fetch\(/);
    assert.equal((html.match(/<h1\b/g)||[]).length,1);
  }
  assert.match(await read('403.html'),/disabled aria-describedby="unavailable">申請權限/);
  const maintenance=await read('maintenance.html');
  assert.match(maintenance,/disabled aria-describedby="unavailable">查看維護公告/);
  assert.match(maintenance,/disabled aria-describedby="unavailable">查看已下載的班表/);
});
