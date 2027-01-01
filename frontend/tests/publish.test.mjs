// SHIFT-S031／S051：發布前檢查、逐項確認、發布與員工確認收到。
import test from 'node:test';
import assert from 'node:assert/strict';
import {ref,computed,createSSRApp} from 'vue';
import {renderToString} from 'vue/server-renderer';
import {createPublishPages,compactTime} from '../publish.js';
import {shiftHours,colorForType} from '../schedule-model.js';
const tick=()=>new Promise(r=>setImmediate(r));
const START='2026-12-07',BASE='/api/publications/'+START;
const types=[{name:'早班',time:'07:00–15:00',color:'amber'},{name:'晚班',time:'23:00–07:00',color:'late'}];
const item=(rule,level,extra={})=>({id:rule+':'+(extra.worker_code??'all'),rule,level,title:rule,detail:'說明',worker_code:null,dates:[],...extra});
function draftOf(items,revision='a'.repeat(64),token='b'.repeat(64)) {
  const count=l=>items.filter(i=>i.level===l).length;
  return {week_start:START,latest_version:0,revision,limitations:[],check:{status:'ok',can_publish:!count('block'),counts:{ok:count('ok'),warn:count('warn'),block:count('block')},confirm_token:count('warn')?token:null,items,not_checked:['每月加班時數上限']},
    snapshot:{types,workers:[{code:'E-001',name:'林沐晴'}],result:{assignments:[{shift_id:START+'_早班',date:START,worker_ids:['E-001']}]}}};
}
const published=(draft,version=1)=>({version,revision:draft.revision,published_at:'2026-12-04T08:05:00Z',published_by:'店長',latest_version:version,confirmed_items:draft.check.items.filter(i=>i.level==='warn').map(({id,title,detail})=>({id,title,detail})),snapshot:draft.snapshot,recipients:[{code:'E-001',status:'recorded',read_at:null},{code:'E-002',status:'unavailable',read_at:null}]});
function open(name,routes,props={}) {
  const calls=[];
  const api=async(path,body,method)=>{calls.push({path,body,method});const value=routes[path+(body?' '+(method??'POST'):'')];if(value instanceof Error)throw value;return structuredClone(typeof value==='function'?value(body):value);};
  const component=createPublishPages({ref,computed,api,shiftHours,colorForType})[name];
  const s=component.setup({start:START,localOnly:0,prepare:async()=>true,...props});
  return {s,calls,routes,render:()=>renderToString(createSSRApp({template:component.template,setup:()=>({start:START,localOnly:0,...props,...s})}))};
}
const manager=(items,extra={},props)=>{const draft=draftOf(items);return {draft,...open('publishPage',{[BASE]:{items:[]},[BASE+'/draft?source=workspace']:draft,[BASE+' POST']:()=>published(draft),...extra},props)};};

test('有必須修正的項目時不能發布，並標出班次與修正入口',async()=>{
  const t=manager([item('coverage','ok'),item('rest_day','block',{worker_code:'E-001',dates:[START]})]);await tick();
  assert.equal(t.s.ready.value,false);assert.equal(t.s.submitLabel.value,'先修正 1 個問題才能發布');
  await t.s.publish();assert.equal(t.calls.filter(c=>c.body).length,0);
  const html=await t.render();assert.match(html,/publish-block/);assert.match(html,/href="#workers"[^>]*>調整班數/);assert.match(html,/系統沒有檢查/);
});
test('建議項目須逐項確認，發布帶回確認碼後顯示收件狀態',async()=>{
  const warn=item('rest_interval','warn',{worker_code:'E-001',dates:[START]});
  const t=manager([item('coverage','ok'),warn]);await tick();
  assert.equal(t.s.submitLabel.value,'先確認 1 個項目');t.s.toggle(warn);assert.equal(t.s.ready.value,true);
  t.s.toggle(warn);assert.equal(t.s.ready.value,false);t.s.toggle(warn);
  await t.s.publish();
  assert.deepEqual(t.calls.at(-1).body,{source:'workspace',revision:t.draft.revision,expected_version:0,confirm_token:'b'.repeat(64)});
  assert.equal(t.s.published.value,true);
  const html=await t.render();assert.match(html,/第 1 版已發布/);assert.match(html,/0 \/ 1 人已確認收到/);assert.match(html,/1 人沒有連結帳號/);assert.doesNotMatch(html,/發布並通知員工/);
});
test('沒有需確認的項目時不帶確認碼；發布後草稿再改會提示未發布',async()=>{
  const t=manager([item('coverage','ok')]);await tick();await t.s.publish();
  assert.equal('confirm_token' in t.calls.at(-1).body,false);
  t.routes[BASE]={items:[published(t.draft)]};t.routes[BASE+'/draft?source=workspace']=draftOf([item('coverage','ok')],'c'.repeat(64));
  await t.s.load();assert.equal(t.s.published.value,false);assert.equal(t.s.submitLabel.value,'發布新版本並通知員工');assert.match(await t.render(),/草稿有新的修改尚未發布/);
});
test('發布被拒時重新檢查，內容不同就作廢先前確認並保留錯誤說明',async()=>{
  const warn=item('rest_interval','warn',{worker_code:'E-001'});
  const t=manager([warn],{[BASE+' POST']:Error('有需要確認的項目')});await tick();t.s.toggle(warn);
  t.routes[BASE+'/draft?source=workspace']=draftOf([warn,item('leave_full','warn',{worker_code:'E-001'})],undefined,'d'.repeat(64));
  await t.s.publish();assert.equal(t.s.message.value,'有需要確認的項目');assert.equal(t.s.pending.value.length,2);assert.equal(t.s.publishing.value,false);
});
test('資料尚未儲存或沒有可行班表時不顯示清單，並可重試',async()=>{
  const unsaved=manager([item('coverage','ok')],{},{prepare:async()=>false});await tick();
  assert.match(unsaved.s.failure.value,/尚未儲存/);assert.equal(unsaved.calls.length,0);
  const t=manager([],{[BASE+'/draft?source=workspace']:Error('班表尚未產生可行結果，請重新產生並保存。')},{localOnly:2});await tick();
  const html=await t.render();assert.match(html,/尚未產生可行結果/);assert.match(html,/重新檢查/);assert.match(html,/不會一起發布/);assert.doesNotMatch(html,/發布前檢查清單/);
});
const note=(id,week,version,read_at=null)=>({id,week_start:week,version,read_at,published_at:'2026-12-04T08:05:00Z',title:'班表已發布',channel:'in_app'});
const inbox=(items,weeks=[...new Set(items.map(n=>n.week_start))])=>({items,weeks});
const own=(week,version,shifts=[{id:week+'_晚班',date:week}])=>({week_start:week,version,published_at:'2026-12-04T08:05:00Z',code:'E-001',shifts,types,limitations:[]});
test('員工看到最新發布的本人班次、時數與跨日提示，確認後更新狀態',async()=>{
  const t=open('minePage',{'/api/notifications':inbox([note(3,START,2),note(1,START,1)]),[BASE+'/mine']:own(START,2),'/api/notifications/3/read PUT':note(3,START,2,'2026-12-04T09:00:00Z')});await tick();await tick();
  assert.equal(t.s.hours.value,8);let html=await t.render();
  assert.match(html,/12\/07 – 12\/13 · 1 班 8 小時/);assert.match(html,/隔日下班/);assert.match(html,/新發布/);assert.equal((html.match(/>休</g)||[]).length,6);
  await t.s.acknowledge();html=await t.render();assert.match(html,/已確認收到，店長會看到/);assert.doesNotMatch(html,/新發布/);
  const before=t.calls.length;await t.s.acknowledge();assert.equal(t.calls.length,before);
});
test('多週可切換；沒有發布、未連結帳號與班別時段不明都有清楚說明',async()=>{
  const next='2026-12-14';
  const t=open('minePage',{'/api/notifications':inbox([note(2,next,1),note(1,START,1)]),[`/api/publications/${next}/mine`]:own(next,1,[]),[BASE+'/mine']:{...own(START,1),types:[]}});await tick();await tick();
  assert.equal(t.s.week.value,next);assert.equal(t.s.hours.value,0);await t.s.load(START);assert.equal(t.s.record.value.week_start,START);assert.equal(t.s.hours.value,null);assert.match(await t.render(),/時段未設定/);
  const empty=open('minePage',{'/api/notifications':inbox([])});await tick();assert.match(await empty.render(),/還沒有發布給你的班表/);
  const unlinked=open('minePage',{'/api/notifications':Error('帳號尚未明確連結員工。')});await tick();assert.match(await unlinked.render(),/請店長到「員工」頁設定/);
});
test('窄格只縮寫整點時段',()=>{
  assert.equal(compactTime('23:00–07:00'),'23–07');assert.equal(compactTime('07:30–15:30'),'07:30–15:30');assert.equal(compactTime('看情況'),'看情況');assert.equal(compactTime(undefined),undefined);
});
test('確認收到失敗時保留按鈕並顯示原因',async()=>{
  const t=open('minePage',{'/api/notifications':inbox([note(3,START,1)]),[BASE+'/mine']:own(START,1),'/api/notifications/3/read PUT':Error('連線中斷')});await tick();await tick();
  await t.s.acknowledge();assert.equal(t.s.message.value,'連線中斷');assert.equal(t.s.saving.value,false);assert.match(await t.render(),/確認收到班表/);
});
test('發布後出現新的請假衝突時不顯示為通過；內容沒變則不再提醒',async()=>{
  const warn=item('rest_interval','warn',{worker_code:'E-001'}),first=draftOf([warn]);
  const t=manager([warn],{[BASE]:{items:[published(first)]}});await tick();
  assert.equal(t.s.published.value,true);assert.equal(t.s.alerts.value,0);assert.match(t.s.statusText.value,/員工可以查看/);
  t.routes[BASE+'/draft?source=workspace']=draftOf([warn,item('leave_full','block',{worker_code:'E-001',dates:[START]})]);await t.s.load();
  assert.equal(t.s.published.value,true);assert.equal(t.s.alerts.value,1);assert.match(t.s.statusText.value,/發布後有 1 項狀況/);
  const html=await t.render();assert.match(html,/回週班表/);assert.match(html,/再發布一次新版本/);assert.match(html,/1 \/ 2 通過/);
});
test('其中一項警示消失後，先前確認過的其他警示不會變成新狀況',async()=>{
  const kept=item('rest_interval','warn',{worker_code:'E-001'}),gone=item('leave_pending','warn',{worker_code:'E-002'}),t=manager([kept,gone],{[BASE]:{items:[published(draftOf([kept,gone]))]}});await tick();
  t.routes[BASE+'/draft?source=workspace']=draftOf([kept],undefined,'f'.repeat(64));await t.s.load();
  assert.equal(t.s.published.value,true);assert.equal(t.s.alerts.value,0);
  t.routes[BASE+'/draft?source=workspace']=draftOf([{...kept,detail:'內容不同'}],undefined,'f'.repeat(64));await t.s.load();assert.equal(t.s.alerts.value,1);
});
test('確認舊版時已被移出那一週：說明是哪一週，不顯示成別週的訊息',async()=>{
  const next='2026-12-14';
  const t=open('minePage',{'/api/notifications':inbox([note(1,START,1)]),[BASE+'/mine']:own(START,1),[`/api/publications/${next}/mine`]:own(next,1),'/api/notifications/1/read PUT':()=>{t.routes['/api/notifications']=inbox([note(1,START,1)],[next]);throw Error('班表已更新，請重新確認。');}});await tick();await tick();
  await t.s.acknowledge();assert.equal(t.s.week.value,next);assert.match(t.s.message.value,/12\/07 – 12\/13 的班表已更新，那一週已經沒有排你的班/);
});
test('發布成功但沒收到回應時，不留下錯誤訊息',async()=>{
  const t=manager([item('coverage','ok')]);await tick();
  t.routes[BASE+' POST']=()=>{t.routes[BASE]={items:[published(t.draft)]};throw Error('連線中斷');};
  await t.s.publish();assert.equal(t.s.published.value,true);assert.equal(t.s.message.value,'');
});
test('重送拿回舊版時，改為顯示目前最新版',async()=>{
  const t=manager([item('coverage','ok')]);await tick();
  const newer=published(draftOf([item('coverage','ok')],'e'.repeat(64)),2);
  t.routes[BASE+' POST']=()=>({...published(t.draft),latest_version:2});t.routes[BASE]={items:[newer]};
  await t.s.publish();assert.equal(t.s.latest.value.version,2);assert.equal(t.s.published.value,false);
});
test('員工確認時已有新版：重新載入並請員工再確認',async()=>{
  const t=open('minePage',{'/api/notifications':inbox([note(1,START,1)]),[BASE+'/mine']:own(START,1),'/api/notifications/1/read PUT':()=>{t.routes['/api/notifications']=inbox([note(3,START,2),note(1,START,1)]);t.routes[BASE+'/mine']=own(START,2);throw Error('班表已更新，請重新確認。');}});await tick();await tick();
  await t.s.acknowledge();assert.equal(t.s.record.value.version,2);assert.equal(t.s.message.value,'班表已更新，請重新確認。');assert.match(await t.render(),/確認收到班表/);
});
test('發布後才連結帳號：沒有通知也看得到班表，但不顯示確認按鈕',async()=>{
  const t=open('minePage',{'/api/notifications':inbox([],[START]),[BASE+'/mine']:own(START,1)});await tick();await tick();
  const html=await t.render();assert.match(html,/12\/07 – 12\/13 · 1 班/);assert.match(html,/不需要在這裡確認/);assert.doesNotMatch(html,/確認收到班表/);
});
