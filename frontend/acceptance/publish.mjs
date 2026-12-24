// SHIFT-S077：店長檢查與發布、員工確認收到的真實前後端流程。會重設工作資料，只能對獨立的示範服務執行。
// 環境變數：SHIFTFLOW_ACCEPT_RESET=1、SHIFTFLOW_URL、SHIFTFLOW_DEMO_PASSWORD；SHIFT_SCREENSHOTS 指定截圖資料夾。
import assert from 'node:assert/strict';
import {mkdir} from 'node:fs/promises';
import {join} from 'node:path';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
assert.equal(process.env.SHIFTFLOW_ACCEPT_RESET,'1','此腳本會重設工作資料，請設定 SHIFTFLOW_ACCEPT_RESET=1');
const url=process.env.SHIFTFLOW_URL, password=process.env.SHIFTFLOW_DEMO_PASSWORD, out=process.env.SHIFT_SCREENSHOTS;
if(out) await mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROME||undefined});
const errors=[];
async function login(username) {
  const context=await browser.newContext({viewport:{width:1440,height:1000},colorScheme:'light'});
  const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>m.type()==='error'&&!/40[0-9]/.test(m.text())&&errors.push(m.text()));
  await page.goto(url+'/login');
  const status=await page.evaluate(async body=>(await fetch('/api/auth/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})).status,{username,password});
  assert.equal(status,200);await page.goto(url+'/');return page;
}
const views=[[1440,'light'],[1440,'dark'],[390,'light'],[390,'dark']];
async function shots(page,name) {
  for(const [width,theme] of views){
    await page.setViewportSize({width,height:width===390?844:1000});await page.emulateMedia({colorScheme:theme});
    await page.evaluate(()=>scrollTo(0,0));
    const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);assert.ok(overflow<=0,`${name} ${width} 水平溢出 ${overflow}`);
    const small=await page.evaluate(()=>[...document.querySelectorAll('.publish-page :is(button,a),.mine-page :is(button,select)')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<44).map(e=>e.textContent));assert.deepEqual(small,[],`${name} 觸控高度不足`);
    // 主要區塊須在畫面內，班別文字不得超出格子；避免內容被排到看不到的地方。
    const hidden=await page.evaluate(()=>[...document.querySelectorAll('.publish-side,.publish-main,.publish-submit,.mine-days li')].filter(e=>{const r=e.getBoundingClientRect();return !r.width||r.left<0||r.right>innerWidth+1;}).map(e=>e.className));assert.deepEqual(hidden,[],`${name} ${width} 區塊超出畫面`);
    const clipped=await page.evaluate(()=>[...document.querySelectorAll('.publish-table .shift')].filter(e=>e.scrollWidth>e.clientWidth+1).length);assert.equal(clipped,0,`${name} ${width} 班別文字超出格子`);
    if(out) await page.screenshot({path:join(out,`${name}-${width}-${theme}.png`),fullPage:true,mask:[page.locator('.identity')],maskColor:'#8a8f9c'});
  }
  await page.setViewportSize({width:1440,height:1000});await page.emulateMedia({colorScheme:'light'});
}
const write=(page,workspace)=>page.evaluate(async workspace=>{const {csrf}=await (await fetch('/api/auth/me')).json();const r=await fetch('/api/workspace?identity=code',{method:'PUT',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({workspace,generate:true})});return {status:r.status,value:await r.json()};},workspace);
try {
  const [manager,viewer]=await Promise.all([login('manager@test.com'),login('viewer@test.com')]);
  // 一般情況：示範班表沒有問題，直接發布。
  await manager.getByRole('link',{name:'檢查並發布'}).click();
  await manager.getByRole('heading',{name:'發布前檢查清單'}).waitFor();
  await manager.getByRole('button',{name:/發布.*通知員工/}).click();
  await manager.getByRole('heading',{name:/第 \d+ 版已發布/}).waitFor();
  await manager.getByText('0 / 1 人已確認收到').waitFor();
  await shots(manager,'published');
  // 員工：只看到自己的班次，確認收到。
  assert.equal(await viewer.getByRole('link',{name:'檢查並發布'}).count(),0);
  await viewer.goto(url+'/#publish');await viewer.getByRole('heading',{level:1,name:/週班表/}).waitFor();
  await viewer.getByRole('navigation',{name:'主要導覽'}).getByRole('link',{name:'我的班表'}).click();
  await viewer.getByText('新發布').waitFor();
  await shots(viewer,'mine');
  await viewer.getByRole('button',{name:'確認收到班表'}).click();
  await viewer.getByRole('button',{name:'已確認收到，店長會看到'}).waitFor();
  await manager.reload();await manager.getByText('1 / 1 人已確認收到').waitFor();
  const {workspace}=await manager.evaluate(async()=>(await fetch('/api/workspace?identity=code')).json());
  // 員工頁停在舊版時按確認：改為載入新版，並請員工再確認一次。
  const release=async(value,version)=>{
    const {value:{result}}=await write(manager,value);assert.equal(result.status,'feasible',result.message);
    await manager.reload();await manager.getByRole('button',{name:/發布新版本並通知員工|先確認/}).waitFor();
    for(const button of await manager.getByRole('button',{name:'我知道了'}).all()) await button.click();
    await manager.getByRole('button',{name:/發布新版本並通知員工/}).click();
    await manager.getByRole('heading',{name:`第 ${version} 版已發布`}).waitFor();
  };
  const raised=n=>({...workspace,workers:workspace.workers.map((w,i)=>i?w:{...w,max:w.max+n})});
  await release(raised(1),2);await viewer.reload();await viewer.getByText('第 2 版').first().waitFor();
  await release(raised(2),3);
  await viewer.getByRole('button',{name:'確認收到班表'}).click();
  await viewer.getByText('班表已更新，請重新確認。').waitFor();await viewer.getByText('第 3 版').first().waitFor();
  await viewer.getByRole('button',{name:'確認收到班表'}).click();await viewer.getByRole('button',{name:'已確認收到，店長會看到'}).waitFor();
  // 店長本人也排班：連結員工資料後，看得到自己的班表；發布後才連結，所以不要求確認。
  assert.equal(await manager.getByRole('link',{name:'我的班表'}).count(),0);
  await manager.evaluate(async()=>{const {csrf,username}=await (await fetch('/api/auth/me')).json();const list=await (await fetch('/api/staff')).json();const person=(list.items??list).find(w=>!w.account_username);const r=await fetch('/api/staff/'+person.code,{method:'PUT',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:JSON.stringify({...person,account_username:username,account_status:'active'})});if(!r.ok)throw Error(await r.text());});
  await manager.reload();await manager.getByRole('link',{name:'我的班表'}).first().click();
  await manager.getByText('不需要在這裡確認').waitFor();await shots(manager,'manager-mine');
  await manager.goto(url+'/#publish');
  // 人力吃緊：三人每天都要上班，一定有人連上七天，不能發布。
  const names=workspace.types.map(t=>t.name), days=[...new Set(Object.keys(workspace.demand).map(k=>k.slice(0,10)))].sort();
  const few=workspace.workers.slice(0,3).map(w=>({...w,max:7}));
  const demand=n=>Object.fromEntries(days.flatMap((d,i)=>names.map(k=>[`${d}_${k}`,n(i,k)])));
  let saved=await write(manager,{...workspace,workers:few,demand:demand((i,k)=>k===names[0]?1:k===names[2]?(i<6?1:0):1)});
  assert.equal(saved.value.result.status,'feasible');
  await manager.reload();await manager.getByText(/還有 \d+ 項必須修正/).waitFor();
  assert.equal(await manager.getByRole('button',{name:/先修正 \d+ 個問題才能發布/}).isDisabled(),true);
  await shots(manager,'blocked');
  // 只需確認：兩人連上六天，逐項按下後才能發布。
  saved=await write(manager,{...workspace,workers:few.map((w,i)=>i?w:{...w,types:[names[0]]}).slice(0,1),demand:demand((i,k)=>k===names[0]&&i<6?1:0)});
  assert.equal(saved.value.result.status,'feasible');
  await manager.reload();await manager.getByRole('button',{name:'先確認 1 個項目'}).waitFor();
  await shots(manager,'confirm');
  await manager.getByRole('button',{name:'我知道了'}).click();
  await manager.getByRole('button',{name:/發布新版本並通知員工/}).click();
  await manager.getByRole('heading',{name:'第 4 版已發布'}).waitFor();
  assert.deepEqual(errors,[]);
  console.log('發布流程驗收通過：發布、員工確認、必須修正、逐項確認、四種畫面');
} finally {await browser.close();}
