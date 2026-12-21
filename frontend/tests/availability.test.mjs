import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {ref,computed,watch,reactive,nextTick,createSSRApp} from 'vue';
import {renderToString} from 'vue/server-renderer';
const source=await readFile(new URL('../app.js',import.meta.url),'utf8');
const code=source.slice(source.indexOf('const availabilityPage ='),source.indexOf('const workspaceApp ='));
const week='2026-12-23'; // 星期三；不得假定星期一。
const initial=()=>({week_start:week,deadline:'2099-12-20T23:59:00+08:00',open:true,code:'E-001',submitted:false,slots:[]});
async function setup(target=week) {
  const props=reactive({}),calls=[];
  let value=target ? {...initial(),week_start:target} : {week_start:null,deadline:null,open:false},failure='',deferred;
  const api=async(path,body,method)=>{
    calls.push({path,body,method});
    if(deferred){const promise=deferred;deferred=null;return promise;}
    if(failure) throw Error(failure);
    if(body) value={...value,submitted:true,slots:body.slots};
    return structuredClone(path==='/api/availability/windows/current' ? {week_start:value.week_start,deadline:value.deadline,open:value.open} : value);
  };
  const component=new Function('ref','computed','watch','api',code+';return availabilityPage;')(ref,computed,watch,api);
  const s=component.setup(props);await nextTick();await new Promise(resolve=>setImmediate(resolve));
  return {s,props,calls,component,fail:v=>failure=v,set:v=>value=v,defer(){let release;deferred=new Promise(r=>release=r);return release;},render:()=>renderToString(createSSRApp({template:component.template,setup:()=>({...props,...s})}))};
}
test('查詢開放週、無開放週顯示空狀態，任意起始星期產生七日及無障礙按鈕',async()=>{
  const empty=await setup('');assert.deepEqual(empty.calls.map(c=>c.path),['/api/availability/windows/current']);assert.match(await empty.render(),/目前沒有開放報班的週/);assert.equal(empty.s.record.value,null);
  const t=await setup();assert.equal(t.s.days.value[0].weekday,'三');assert.equal(t.s.days.value.at(-1).date,'2026-12-29');
  assert.deepEqual(t.calls.map(c=>c.path),['/api/availability/windows/current','/api/availability/'+week+'/me']);
  const html=await t.render();assert.equal((html.match(/aria-pressed="false"/g)||[]).length,21);assert.match(html,/2026-12-23 週三 早/);assert.match(html,/空白＝不可/);
});
test('勾選與取消、21 格整週送出及空清單確認，僅 PUT 本人 slots',async()=>{
  const t=await setup(),s=t.s;
  s.toggle(week,'early');s.toggle(week,'early');assert.equal(s.slots.value.length,0);
  for(const d of s.days.value)for(const p of s.periods)s.toggle(d.date,p.id);
  assert.equal(s.dirty.value,true);await s.save();const put=t.calls.find(c=>c.method==='PUT');assert.equal(put.path,'/api/availability/'+week+'/me');assert.equal(put.body.slots.length,21);assert.deepEqual(Object.keys(put.body),['slots']);assert.equal(s.dirty.value,false);assert.match(s.message.value,/已送出/);
  for(const d of s.days.value)for(const p of s.periods)s.toggle(d.date,p.id);
  globalThis.confirm=()=>false;await s.save();assert.equal(t.calls.filter(c=>c.method==='PUT').length,1);
  globalThis.confirm=()=>true;await s.save();assert.deepEqual(t.calls.at(-1).body,{slots:[]});assert.equal(s.record.value.submitted,true);
});
test('讀取失敗不顯示空清單，重試恢復；送出失敗保留草稿並可重送',async()=>{
  const t=await setup(),s=t.s;t.fail('未連結員工帳號');await s.load();assert.equal(s.record.value,null);assert.match(await t.render(),/未連結員工帳號/);
  t.fail('');await s.load();s.toggle(week,'late');t.fail('連線中斷');await s.save();assert.equal(s.slots.value.length,1);assert.equal(s.dirty.value,true);assert.equal(s.record.value.submitted,false);assert.equal(s.message.value,'');
  t.fail('');await s.save();assert.equal(s.dirty.value,false);
});
test('未開放、未設期限、截止當下均鎖定，送出前再次核對時間',async()=>{
  const t=await setup(),s=t.s;
  for(const state of [{open:false},{deadline:null},{deadline:new Date().toISOString()}]){
    t.set({...initial(),...state});await s.load();s.toggle(week,'early');assert.equal(s.slots.value.length,0);const before=t.calls.length;await s.save();assert.equal(t.calls.length,before);
  }
  t.set(initial());await s.load();s.toggle(week,'early');s.record.value.deadline=new Date().toISOString();await s.save();assert.equal(s.dirty.value,true);assert.equal(t.calls.at(-1).method,undefined);
});
test('重新查詢目標週，過期查詢不覆蓋新週；非法日期不查本人',async()=>{
  const t=await setup();const release=t.defer();const pending=t.s.load();
  t.set({...initial(),week_start:'2026-12-24'});await t.s.load();
  release(initial());await pending;
  assert.equal(t.s.record.value.week_start,'2026-12-24');
  const count=t.calls.length;t.set({...initial(),week_start:'2026-02-30'});await t.s.load();
  assert.equal(t.calls.length,count+1);assert.match(t.s.failure.value,/日期格式/);assert.equal(t.s.record.value,null);
});
test('目標週查詢失敗顯示錯誤而非空狀態，重試重新選週',async()=>{
  const t=await setup();t.fail('無法取得開放週');await t.s.load();
  const html=await t.render();assert.match(html,/無法取得開放週/);assert.doesNotMatch(html,/目前沒有開放報班的週/);
  t.fail('');t.set({...initial(),week_start:'2026-12-25'});await t.s.load();
  assert.equal(t.s.week.value,'2026-12-25');assert.equal(t.calls.at(-1).path,'/api/availability/2026-12-25/me');
});
test('送出中阻止重複寫入與格子變更',async()=>{
  const t=await setup();t.s.toggle(week,'early');const release=t.defer();const pending=t.s.save();
  t.s.toggle(week,'late');await t.s.save();assert.equal(t.s.slots.value.length,1);assert.equal(t.calls.filter(c=>c.method==='PUT').length,1);
  release({...initial(),submitted:true,slots:[{date:week,period:'early'}]});await pending;assert.equal(t.s.dirty.value,false);
});

test('報班淺深色文字 token 對比至少 4.5，時段觸控至少 44px',async()=>{
  const css=await readFile(new URL('../tokens.css',import.meta.url),'utf8');
  const colors=[...css.matchAll(/--ac-(surface|text|muted|amber|amber-bg|mid|mid-bg|late|late-bg|primary|on-primary):\s*(#[0-9a-f]{6})/gi)];
  const themes=[{},{}];for(const key of new Set(colors.map(c=>c[1]))){const values=colors.filter(c=>c[1]===key);themes[0][key]=values[0][2];themes[1][key]=values[1][2];}
  const lum=hex=>hex.slice(1).match(/../g).map(c=>parseInt(c,16)/255).map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4).reduce((n,c,i)=>n+c*[.2126,.7152,.0722][i],0);
  for(const theme of themes)for(const [fg,bg] of [['text','surface'],['muted','surface'],['amber','amber-bg'],['mid','mid-bg'],['late','late-bg'],['on-primary','primary']]){const a=lum(theme[fg]),b=lum(theme[bg]);assert.ok((Math.max(a,b)+.05)/(Math.min(a,b)+.05)>=4.5,fg+'/'+bg);}
  const styles=await readFile(new URL('../app.css',import.meta.url),'utf8');assert.match(styles,/\.availability-day button \{[^}]*min-height: var\(--ac-touch\)/);assert.match(css,/--ac-touch: 44px/);
});


test('週區間與截止一行顯示，保留原始時差的日期時間且省略秒與微秒',async()=>{
  const t=await setup('2026-12-27');
  for(const [deadline,label] of [
    ['2026-12-30T00:06:34.029000+08:00','週三 00:06 前送出'],
    ['2026-12-30 17:06:34.029000+00:00','週三 17:06 前送出'],
    ['2027-01-01T23:59:00+08:00','週五 23:59 前送出'],
  ]){
    t.set({...initial(),week_start:'2026-12-27',deadline});await t.s.load();
    const html=await t.render();
    assert.match(html.replace(/<!--.*?-->/g,''),new RegExp('12/27 – 01/02 · '+label));
    assert.doesNotMatch(html,/截止時間：|34\.029000|23:59:00|00:06:34/);
    t.s.now.value=Date.parse(deadline)+1;
    assert.match(await t.render(),/本週報班已截止或關閉，無法修改/);
  }
});

test('早班選取與圖例沿用週班表的琥珀 token',async()=>{
  const css=await readFile(new URL('../app.css',import.meta.url),'utf8');
  assert.match(css,/\.availability-day button\[aria-pressed=true\]\.early,\.availability-legend\.early \{ background: var\(--ac-amber-bg\); color: var\(--ac-amber\); \}/);
  const model=await readFile(new URL('../schedule-model.js',import.meta.url),'utf8');
  assert.match(model,/name: "早班", time: "07:00–15:00", color: "amber"/);
});
