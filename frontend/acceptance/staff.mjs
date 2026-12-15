// 以虛構 API 驗證畫面，不讀取或寫入產品資料庫。
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
import {readFile,mkdir,mkdtemp} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {fileURLToPath} from 'node:url';
import assert from 'node:assert/strict';
const dir=fileURLToPath(new URL('../',import.meta.url));
const artifacts=process.env.SHIFTFLOW_ARTIFACT_DIR || await mkdtemp(join(tmpdir(),'shift-s037-'));
const {demoWorkspace}=await import(dir+'/schedule-model.js');
const w=demoWorkspace();w.workers.forEach((p,i)=>p.code='E-'+String(i+1).padStart(3,'0'));w.workers[1].name=w.workers[0].name;
let items=w.workers.map((p,i)=>({...p,role:i?'正職':'店長',employment_type:i>8?'兼職':'正職',skills:{收銀:'可帶人',咖啡:'學習中'},home_store:'信義店',available_stores:['信義店','大安店'],hired_on:'2026-12-07',phone:'0900000'+String(i).padStart(3,'0'),email:null,emergency_contact:null,emergency_phone:null,documents:[{name:'食品衛生講習 8 小時',kind:'certificate',status:'valid',valid_until:'2027-05-01',signed_on:null},{name:'夜間工作同意書（22:00–06:00）',kind:'consent',status:'unsigned',valid_until:null,signed_on:null}],account_status:i===11?'invited':i===10?'disabled':'unlinked',account_username:null,last_login_at:null,notification_channels:[],weekly_hours_limit:40,monthly_overtime_limit:46,active:true}));
const opts={roles:['店長','副店長','正職','兼職','工讀'],skills:['收銀','咖啡','外場','開店','關店','夜班','廚房','教育訓練'],skill_levels:['未具備','學習中','可獨立','可帶人'],stores:['信義店','大安店','板橋店','中壢店','台中公益店']};
const browser=await chromium.launch({headless:true});
await mkdir(artifacts,{recursive:true});
try{for(const width of [1440,1024,768,390])for(const theme of ['light','dark']){
 const context=await browser.newContext({viewport:{width,height:1000},colorScheme:theme}), page=await context.newPage(), errors=[];
 page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='warning')errors.push(m.text())});
 await context.route('**/*',async r=>{const path=new URL(r.request().url()).pathname;
 if(path==='/api/auth/me')return r.fulfill({json:{role:'manager',username:'測試管理者',csrf:'test'}});
 if(path==='/api/workspace')return r.fulfill({json:{workspace:w,result:{status:'infeasible',assignments:[]}}});
 if(path==='/api/staff/options')return r.fulfill({json:opts});
 if(path==='/api/staff')return r.fulfill({json:{items,total:items.length}});
 if(path.endsWith('/history'))return r.fulfill({json:{items:[{id:1,at:'2026-12-07T10:22:00Z',actor:'測試管理者',fields:['skills'],changes:{skills:{before:{收銀:'可獨立'},after:{收銀:'可帶人'}}}}]}});
 if(path.startsWith('/api/staff/')){const code=path.split('/').at(-1);if(r.request().method()==='PUT'){const d=r.request().postDataJSON();items=items.map(p=>p.code===code?d:p);return r.fulfill({json:d})}return r.fulfill({json:items.find(p=>p.code===code)})}
 if(path==='/api/demo')return r.fulfill({status:404,body:'{}'});
 const file=path==='/'?'index.html':path==='/vue.js'?'node_modules/vue/dist/vue.esm-browser.prod.js':path.slice(1);
 await r.fulfill({body:await readFile(dir+'/'+file),contentType:file.endsWith('.css')?'text/css':file.endsWith('.js')?'text/javascript':'text/html'});
 });
 await page.goto('http://shiftflow.test/#workers');await page.locator('.staff-person').first().waitFor();
 assert.doesNotMatch(await page.locator('.staff-page').textContent(),/SF-\d+|C-\d+|示範狀態/);
 assert.equal(await page.locator('footer').count(),0);
 assert.ok(await page.locator('.staff-filters').evaluate(el=>el.scrollWidth<=el.clientWidth),'篩選完整顯示');
 const filterBoxes=await page.locator('.staff-filters button').evaluateAll(els=>els.map(el=>({top:el.getBoundingClientRect().top,height:el.getBoundingClientRect().height})));
 assert.ok(filterBoxes.every(box=>box.top===filterBoxes[0].top&&box.height>=44),'五個篩選同列且可觸控');
 await page.locator('.staff-search').fill('沒有這位員工');await page.getByRole('button',{name:'清除搜尋與篩選',exact:true}).click();
 for(const [label,notice] of [['邀請中', '目前僅記錄狀態'],['已停用','此員工帳號已停用']]){
  await page.getByRole('button',{name:label+' 1',exact:true}).click();await page.locator('.staff-person').first().click();
  await page.locator('.staff-account-notice').filter({hasText:notice}).waitFor();
  if(width<=1023)await page.getByRole('button',{name:'返回員工列表',exact:false}).click();
 }
 await page.getByRole('button',{name:'全部 12',exact:true}).click();
 await page.screenshot({path:`${artifacts}/${width}-${theme}-list.png`,fullPage:true});
 await page.locator('.staff-person').first().click();await page.locator('.staff-skills').waitFor();
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`${width} overflow`);
 assert.doesNotMatch(await page.locator('.staff-history').textContent(),/更新：|查看設定異動/);
 assert.ok(await page.locator('.staff-history time').evaluate(el=>el.getBoundingClientRect().height<30),'日期時間同列');
 for(const acquired of [false,true]){
  const colors=await page.locator(acquired?'.staff-skill-acquired':'.staff-skill button:not(.staff-skill-acquired)').first().evaluate(el=>({bg:getComputedStyle(el).backgroundColor,fg:getComputedStyle(el).color}));
  const expected=await page.locator('.staff-skills').evaluate((el,acquired)=>{const probe=document.createElement('span');probe.style.backgroundColor=acquired?'var(--ac-staff-selected)':'var(--ac-surface)';probe.style.color=acquired?'var(--ac-brand-text)':'var(--ac-text)';el.append(probe);const value={bg:getComputedStyle(probe).backgroundColor,fg:getComputedStyle(probe).color};probe.remove();return value},acquired);
  assert.deepEqual(colors,expected);
 }
 await page.locator('.staff-skill button').first().click();
 await page.screenshot({path:`${artifacts}/${width}-${theme}-skills.png`,fullPage:true});
 await page.getByRole('tab',{name:'基本資料',exact:true}).click();await page.screenshot({path:`${artifacts}/${width}-${theme}-basic.png`,fullPage:true});
 await page.getByRole('tab',{name:'門市與薪資',exact:true}).click();assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`${width} store overflow`);
 await page.screenshot({path:`${artifacts}/${width}-${theme}-store.png`,fullPage:true});
 await page.locator(width<=1023?'.staff-mobile-save':'.staff-heading-actions .primary').click();await page.locator('.staff-page').getByText('✓ 已儲存',{exact:true}).waitFor();
 await page.getByRole('tab',{name:'門市與薪資',exact:true}).focus();await page.keyboard.press('Home');
 assert.equal(await page.getByRole('tab',{name:'職別與技能',exact:true}).getAttribute('aria-selected'),'true');
 await page.keyboard.press('End');assert.equal(await page.getByRole('tab',{name:'門市與薪資',exact:true}).getAttribute('aria-selected'),'true');
 assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),`${width} after save overflow`);
 if(width<=1023){
  await page.getByRole('button',{name:'返回員工列表',exact:false}).click();
  assert.equal(await page.evaluate(()=>document.activeElement.dataset.staffCode),'E-001');
  const more=page.locator('.staff-bottom-nav button').last();await more.click();await page.keyboard.press('Escape');
  assert.ok(await more.evaluate(button=>document.activeElement===button));
 }
 assert.deepEqual(errors,[]);console.log(width,theme,'通過');await context.close();
}}finally{await browser.close()}

console.log('截圖位置：'+artifacts);
