import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {ref,computed,nextTick,watch,createSSRApp} from 'vue';
import {renderToString} from 'vue/server-renderer';
import {loadApp} from './redesign.test.mjs';
import {demoWorkspace,toPayload,validate} from '../schedule-model.js';
const html=await readFile(new URL('../index.html',import.meta.url),'utf8');
const template=html.split('<template id="staff-template">')[1].split('</template>')[0];
const src=await readFile(new URL('../app.js',import.meta.url),'utf8');
const componentSource=src.slice(src.indexOf('const staffPage ='),src.indexOf('const workspaceApp ='));
const options={roles:['店長','副店長','正職','兼職','工讀'],skills:['收銀','咖啡','外場','開店','關店','夜班','廚房','教育訓練'],stores:['信義店','大安店'],skill_levels:['未具備','學習中','可獨立','可帶人']};
function person(code,name='同名員工') { return {code,name,max:5,types:[],days:[0],role:'正職',employment_type:'正職',skills:{收銀:'可獨立'},documents:[],available_stores:['信義店'],home_store:'信義店',account_status:'unlinked',phone:'0900000123',email:null,hired_on:null,emergency_contact:null,emergency_phone:null,account_username:null,notification_channels:[],weekly_hours_limit:null,monthly_overtime_limit:null,active:true}; }
async function setup() {
 const records=[person('E-001'),person('E-002'),{...person('E-003','邀請員工'),account_status:'invited',employment_type:'兼職'}];
 const calls=[], listeners={}, pending=new Map();let fail=false,prepared=true,refreshed=0;
 globalThis.document={querySelector:()=>({innerHTML:template,focus(){},scrollIntoView(){},querySelector(){return null;}})};
 globalThis.matchMedia=()=>({matches:true});globalThis.confirm=()=>true;
 globalThis.addEventListener=(name,fn)=>{listeners[name]=fn};
 const api=async(path,body,method)=>{calls.push({path,body,method});if(pending.has(path)){const result=pending.get(path);pending.delete(path);return result;}if(fail)throw Error('測試：連線中斷');if(path.endsWith('/options'))return options;if(path.endsWith('/history'))return {items:[{id:1,at:'2026-12-07T10:00:00Z',actor:'測試管理者',fields:['role'],changes:{role:{before:null,after:'正職'}}}]};if(body){const value={...body,code:body.code||'E-004'};const i=records.findIndex(p=>p.code===value.code);if(i<0)records.push(value);else records[i]=value;return structuredClone(value);}if(path==='/api/staff')return {items:structuredClone(records),total:records.length};return structuredClone(records.find(p=>path.endsWith('/'+p.code)));};
 const component=new Function('ref','computed','nextTick','api','watch',componentSource+';return staffPage;')(ref,computed,nextTick,api,watch);
 const props={workspace:demoWorkspace(),prepare:async()=>prepared,refresh:async()=>{refreshed++},logout(){}};
 const s=component.setup(props);await s.load();
 return {s,calls,listeners,records,defer(path){let release;pending.set(path,new Promise(resolve=>{release=resolve}));return release},fail(value){fail=value},prepare(value){prepared=value},get refreshed(){return refreshed},render:()=>renderToString(createSSRApp({template,setup:()=>({...props,...s})}))};
}
test('固定編號使同名者各自求解、指派與候選，不再以姓名識別',()=>{const w=demoWorkspace();w.workers[0].code='E-001';w.workers[1].code='E-002';w.workers[1].name=w.workers[0].name;assert.deepEqual(validate(w),[]);assert.deepEqual(toPayload(w).workers.slice(0,2).map(p=>p.id),['E-001','E-002']);w.workers[1].code='E-001';assert.ok(validate(w).length);});
test('姓名、編號與手機末三碼搜尋；篩選數量及同名清單獨立',async()=>{const {s}=await setup();assert.equal(s.count('全部'),3);assert.equal(s.count('邀請中'),1);assert.equal(s.duplicates(s.items.value[0]).length,1);s.query.value='e-002';assert.equal(s.filtered.value[0].code,'E-002');s.query.value='123';assert.equal(s.filtered.value.length,3);s.query.value='0123';assert.equal(s.filtered.value.length,0);s.query.value='';s.filter.value='邀請中';assert.equal(s.filtered.value[0].code,'E-003');});
test('真實 Vue 員工樣板包含三分頁、文件、熟練度、薪資限制與歷史',async()=>{const t=await setup();await t.s.pick(t.s.items.value[0]);const output=await t.render();for(const label of ['職別與技能','基本資料','門市與薪資','證照與文件','技能與熟練度','異動紀錄','有同名員工','E-002','月薪','時薪','每週工時上限','每月加班上限','尚未開放'])assert.ok(output.includes(label),label);assert.equal(t.s.date('2026-12-07'),'12/07');assert.equal(t.s.historyItems.value.length,1);});
test('技能四級循環與門市主店一致；完整 PUT 不漏掉聯絡及排班欄位',async()=>{const t=await setup(),s=t.s;await s.pick(s.items.value[0]);s.bump('收銀');assert.equal(s.draft.value.skills.收銀,'可帶人');s.bump('收銀');assert.equal(s.draft.value.skills.收銀,'未具備');s.bump('收銀');s.bump('收銀');assert.equal(s.draft.value.skills.收銀,'可獨立');s.toggleStore('信義店');assert.equal(s.draft.value.home_store,null);s.storeName.value='大安店';s.addStore();await s.save();const put=t.calls.find(c=>c.method==='PUT');assert.equal(put.path,'/api/staff/E-001');assert.equal(put.body.phone,'0900000123');assert.deepEqual(put.body.days,[0]);assert.equal('salary' in put.body,false);assert.equal(s.dirty.value,false);assert.equal(t.refreshed,1);});
test('新增同名員工 POST、編號由回應取得，不在前端配發',async()=>{const t=await setup();await t.s.add();t.s.draft.value.name='同名員工';await t.s.save();const call=t.calls.find(c=>c.method==='POST');assert.equal(call.path,'/api/staff');assert.equal(call.body.code,undefined);assert.equal(t.s.draft.value.code,'E-004');assert.equal(t.s.items.value.length,4);});
test('儲存失敗與工作區未存妥均保留編輯；拒絕離開及重試',async()=>{const t=await setup(),s=t.s;await s.pick(s.items.value[0]);s.draft.value.name='尚未儲存';t.fail(true);await s.save();assert.equal(s.draft.value.name,'尚未儲存');assert.equal(s.dirty.value,true);assert.match(s.failure.value,/連線中斷/);t.fail(false);t.prepare(false);await s.save();assert.match(s.failure.value,/工作資料尚未儲存/);globalThis.confirm=()=>false;await s.pick(s.items.value[1]);assert.equal(s.draft.value.code,'E-001');let prevented=false;t.listeners.beforeunload({preventDefault(){prevented=true}});assert.equal(prevented,true);t.prepare(true);await s.save();assert.equal(s.dirty.value,false);});
test('停用失敗不先修改草稿狀態；停用與恢復必須完成儲存',async()=>{const t=await setup(),s=t.s;await s.pick(s.items.value[0]);t.fail(true);await s.save(true);assert.equal(s.draft.value.account_status,'unlinked');t.fail(false);await s.save(true);assert.equal(s.draft.value.account_status,'disabled');await s.save(true);assert.equal(s.draft.value.account_status,'active');});
test('員工樣板與底部導覽不提供檢視者管理者資料 API',()=>{assert.match(html,/page==='workers'&&!manager/);assert.match(html,/員工自助資料尚未開放/);assert.match(html,/手機底部導覽/);assert.match(html,/staff-unavailable" disabled/);assert.match(src,/components: \{StaffPage: staffPage\}/);});

test('真實工作台讀寫與求解使用固定編號，同名者的停排、請假與班表分開',async()=>{
  const {state:s,calls,render}=await loadApp('manager',false,{codeIdentity:true});
  assert.equal(calls.find(c=>c.path.startsWith('/api/workspace')).path,'/api/workspace?identity=code');
  s.staffRecords.value=[{code:'E-001',active:false,role:'店長'},{code:'E-002',active:true,role:'正職'}];
  const shift=s.shortages.value[0];await s.openCandidates(shift.id);
  assert.equal(s.people.value.some(p=>p.id==='E-001'),false);
  assert.equal(s.people.value.some(p=>p.id==='E-002'),true);
  const p=s.people.value.find(p=>p.id==='E-002');await s.assignPerson(p);
  assert.deepEqual(s.manual.value.map(a=>a.worker_id),['E-002']);
  s.leaves.value=[{worker_id:'E-001',date:s.days.value[0],kind:'特休',status:'approved'}];
  assert.equal(s.rows.value.find(p=>p.code==='E-002').cells[0].length,1);
  assert.equal(s.identities.value[0].role,'店長');
  assert.match(await render(),/E-002/);
  s.workspace.value.workers[1].max=4;await s.retrySave();
  const write=calls.findLast(c=>c.options?.method==='PUT');
  assert.equal(write.path,'/api/workspace?identity=code');
  assert.equal(JSON.parse(write.options.body).workspace.workers[1].code,'E-002');
});
test('深淺色員工文字、提示、頭像與技能按鈕對比至少 4.5:1',async()=>{
  const css=await readFile(new URL('../tokens.css',import.meta.url),'utf8');
  const themes={light:{},dark:{}};
  for(const block of css.matchAll(/:root([^{}]*)\{([^}]+)\}/g))for(const match of block[2].matchAll(/(--[\w-]+):\s*(#[\da-f]{6});/gi))themes[block[1].includes('dark')?'dark':'light'][match[1]]=match[2];
  const luminance=hex=>{const rgb=hex.slice(1).match(/../g).map(v=>{const n=parseInt(v,16)/255;return n<=0.04045?n/12.92:((n+.055)/1.055)**2.4});return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722};
  for(const theme of ['light','dark']){const t={...themes.light,...themes[theme]};for(const [fg,bg] of [['text','bg'],['text','surface'],['muted','bg'],['muted','surface'],['text','staff-field'],['muted','staff-field'],['muted','track'],['brand-text','staff-selected'],['brand-text','staff-avatar'],['on-primary','primary'],['amber','amber-bg'],['success','success-bg'],['danger','danger-bg']]){const [hi,lo]=[t['--ac-'+fg],t['--ac-'+bg]].map(luminance).sort((a,b)=>b-a);assert.ok((hi+.05)/(lo+.05)>=4.5,theme+' '+fg+'/'+bg);}}
});


test('停用列表與詳細狀態依 API；邀請狀態不宣稱已發送',async()=>{
 const t=await setup();t.records[1].account_status='disabled';await t.s.load();
 t.s.filter.value='已停用';assert.equal(t.s.count('已停用'),1);assert.deepEqual(t.s.filtered.value.map(p=>p.code),['E-002']);
 await t.s.pick(t.s.filtered.value[0]);let output=await t.render();assert.match(output,/此員工帳號已停用/);assert.match(output,/恢復帳號/);
 t.s.filter.value='邀請中';await t.s.pick(t.s.filtered.value[0]);output=await t.render();assert.match(output,/尚未提供邀請發送/);
});
test('搜尋無結果、空名單與載入失敗有不同提示',async()=>{
 const t=await setup();t.s.query.value='不存在';assert.match(await t.render(),/清除搜尋與篩選/);
 t.records.splice(0);await t.s.back();await t.s.load();assert.match(await t.render(),/新增第一位員工/);
 t.fail(true);await t.s.load();const output=await t.render();assert.match(output,/連線中斷/);assert.doesNotMatch(output,/還沒有員工|新增第一位員工/);
});
test('快速選取及返回不讓較晚完成的回應覆蓋目前資料',async()=>{
 const t=await setup(),s=t.s;const release=t.defer('/api/staff/E-001');const first=s.pick(s.items.value[0]);
 await s.pick(s.items.value[1]);release(person('E-001'));await first;assert.equal(s.draft.value.code,'E-002');assert.equal(s.detailLoading.value,false);
 const releaseAgain=t.defer('/api/staff/E-001');const late=s.pick(s.items.value[0]);await s.back();releaseAgain(person('E-001'));await late;
 assert.equal(s.draft.value,null);assert.equal(s.mobileDetail.value,false);assert.equal(s.detailLoading.value,false);
});
test('手機詳情切換預設技能分頁；新增聚焦基本資料；分頁鍵盤循環',async()=>{
 const t=await setup(),s=t.s;s.tab.value='基本資料';await s.pick(s.items.value[1]);assert.equal(s.mobileDetail.value,true);assert.equal(s.tab.value,'職別與技能');
 let focused=0;const event={target:{parentNode:{querySelector(){return {focus(){focused++}}}}}};
 await s.moveTab(event,-1);assert.equal(s.tab.value,'門市與薪資');await s.moveTab(event,'first');assert.equal(s.tab.value,'職別與技能');await s.moveTab(event,'last');assert.equal(s.tab.value,'門市與薪資');assert.equal(focused,3);
 await s.back();await s.add();assert.equal(s.tab.value,'基本資料');assert.equal(s.documentDate('2027-05-01'),'2027/05/01');
});
test('跨分頁無效欄位會先切換至該欄位，不送出 PUT',async()=>{
 const t=await setup();let focused=false;
 globalThis.document={querySelector:()=>({checkValidity:()=>false,querySelector:()=>({closest:()=>({id:'staff-panel-基本資料'}),focus(){focused=true},reportValidity(){}})})};
 await t.s.save();assert.equal(t.s.tab.value,'基本資料');assert.equal(focused,true);assert.equal(t.calls.some(c=>c.method==='PUT'),false);
});
test('產品員工樣板無設計註記；員工間距與顏色取自 token',async()=>{
 assert.doesNotMatch(template,/SF-\d+|C-\d+|示範狀態|style=/);
 const css=(await readFile(new URL('../app.css',import.meta.url),'utf8')).split('/* SHIFT-S037：')[1];
 for(const declaration of css.matchAll(/(?:padding(?:-\w+)?|margin(?:-\w+)?|gap|inset|bottom|border-radius)\s*:([^;}]+)/g))assert.doesNotMatch(declaration[1],/\d+px/);
 assert.doesNotMatch(css,/#[0-9a-f]{3,8}\b/i);
 assert.match(css,/#staff-form\{max-width:none;margin:0;display:block\}/);
});
