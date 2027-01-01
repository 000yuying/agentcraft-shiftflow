// SHIFT-S066：隔離的虛構 API；不啟動後端、不讀寫產品資料。
import {readFile, mkdtemp, mkdir} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import assert from 'node:assert/strict';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
// SHIFT_SCREENSHOTS 指定輸出資料夾（例如 docs/images/SHIFT-S066）；未指定時寫到系統暫存。
const artifacts = process.env.SHIFT_SCREENSHOTS || await mkdtemp(join(tmpdir(), 'shift-s066-'));
await mkdir(artifacts, {recursive:true});
const {demoWorkspace} = await import('../schedule-model.js');
const browser = await chromium.launch({headless:true, channel:process.env.PLAYWRIGHT_CHANNEL || undefined});
const root = new URL('../', import.meta.url);
try {
  for (const width of [1440,390]) for (const theme of ['light','dark']) for (const role of ['manager','viewer']) {
    const context = await browser.newContext({viewport:{width,height:1000},colorScheme:theme});
    const page = await context.newPage(), errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    let finishIdentity, finishWorkspace, finishStaff, fail=false, authFail=false, stored=null, readGate=null, reading;
    // 截圖遮住帳號區塊。
    const shot = (name, options={}) => page.screenshot({path:join(artifacts,`${width}-${theme}-${name}.png`), mask:[page.locator('.identity')], maskColor:'#8a8f9c', ...options});
    const identityGate = new Promise(resolve=>finishIdentity=resolve);
    const workspaceGate = new Promise(resolve=>finishWorkspace=resolve);
    const staffGate = new Promise(resolve=>finishStaff=resolve);
    await context.route('**/*',async route=>{
      const path = new URL(route.request().url()).pathname;
      if (path==='/api/demo') return route.fulfill({status:404,json:{}});
      if (path==='/api/auth/me') {
        await identityGate;
        if(authFail) return route.abort('internetdisconnected');
        return route.fulfill({json:{role,username:'測試帳號',csrf:'test'}});
      }
      if (path==='/api/workspace') {
        await workspaceGate;
        if(readGate && route.request().method()==='GET') {reading();await readGate;}
        return route.fulfill(fail?{status:503,json:{error:'測試讀取失敗'}}:{json:{workspace:stored,result:null}});
      }
      if (path==='/api/staff') {await staffGate;return route.fulfill({json:{items:[]}});}
      if (path==='/api/staff/options') return route.fulfill({json:{roles:[],skills:[],stores:[],skill_levels:[]}});
      if (path==='/api/availability/windows/current') return route.fulfill({json:{week_start:null,deadline:null,open:false}});
      if(path.startsWith('/api/')) return route.fulfill({status:404,json:{}});
      const file = path==='/'?'index.html':path==='/vue.js'?'node_modules/vue/dist/vue.esm-browser.prod.js':path.slice(1);
      if (!['index.html','node_modules/vue/dist/vue.esm-browser.prod.js','app.js','schedule-model.js','theme.js','demo.js','publish.js','app.css','tokens.css','fonts/inter-latin-wght-normal.woff2'].includes(file)) return route.fulfill({status:404,body:''});
      await route.fulfill({body:await readFile(new URL(file,root)),contentType:file.endsWith('.js')?'text/javascript':file.endsWith('.css')?'text/css':file.endsWith('.woff2')?'font/woff2':'text/html'});
    });
    await page.goto('http://shiftflow.test/',{waitUntil:'domcontentloaded'});
    await page.locator('#initial-loading .state-skeleton').waitFor();
    if(role==='manager') await shot('loading');
    finishIdentity();
    await page.locator('#app .state-skeleton').waitFor();
    await page.emulateMedia({reducedMotion:'reduce'});
    assert.equal(await page.locator('#app .skeleton-grid i:visible').first().evaluate(el=>getComputedStyle(el).animationName),'none');
    // 還原動態偏好，截圖呈現一般使用者看到的畫面。
    await page.emulateMedia({reducedMotion:'no-preference'});
    fail=true; finishWorkspace();
    await page.getByText('這次無法讀取工作資料，不代表資料已遺失，請重試。',{exact:true}).waitFor();
    assert.equal(await page.locator('.state-empty').count(),0);
    fail=false;
    await page.getByRole('button',{name:'重新載入工作資料',exact:true}).click();
    await page.locator('.state-empty').waitFor();
    if(role==='viewer') {
      assert.equal(await page.getByRole('button',{name:'複製上週班表',exact:true}).count(),0);
      await page.getByRole('link',{name:'填寫可上班時段',exact:true}).waitFor();
    } else assert.ok(await page.getByRole('button',{name:'複製上週班表',exact:true}).isDisabled());
    await shot(`${role}-empty`,{fullPage:true});
    await page.evaluate(()=>dispatchEvent(new Event('offline')));
    const banner = page.locator('.connection-state');
    await banner.waitFor();
    assert.ok((await banner.boundingBox()).height<=(width===390?110:80),'離線提示維持一至兩行');
    await shot(`${role}-offline`);
    authFail=true;
    await page.getByRole('button',{name:'重新連線',exact:true}).click();
    await page.getByText('尚未完成重新連線：',{exact:false}).waitFor();
    authFail=false;
    stored=demoWorkspace();
    await page.getByRole('button',{name:'重新連線',exact:true}).focus();
    await page.keyboard.press('Enter');
    await page.getByText('班表有更新，已顯示最新內容',{exact:true}).waitFor();
    assert.ok(await page.evaluate(()=>document.activeElement.classList.contains('connection-action')),'焦點留在提示按鈕');
    assert.equal(await page.getByRole('button',{name:'重新連線',exact:true}).count(),0);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'頁面不水平溢出');
    const touch = await page.locator('.connection-action').boundingBox();
    assert.ok(touch.height>=44 && touch.width>=44);
    await shot(`${role}-reconnected`);
    await page.keyboard.press('Enter');
    await banner.waitFor({state:'detached'});
    if(role==='manager') {
      await page.evaluate(()=>location.hash='#workers');
      await page.locator('.staff-loading').waitFor();
      finishStaff();
      await page.getByRole('button',{name:'新增第一位員工',exact:true}).waitFor();
      // 等待最新班表期間繼續輸入：保留表單並提示，再次確認後才套用。
      await page.evaluate(()=>location.hash='#types');
      await page.getByRole('button',{name:'新增班別',exact:true}).first().click();
      const typeName = page.locator('#type-form input').first();
      await typeName.fill('確認前');
      await page.evaluate(()=>dispatchEvent(new Event('offline')));
      await page.evaluate(()=>dispatchEvent(new Event('online')));
      const reload = page.getByRole('button',{name:'重新載入最新班表',exact:true});
      await reload.waitFor();
      stored={...demoWorkspace(),types:demoWorkspace().types.map((t,i)=>i?t:{...t,time:'06:00–14:00'})};
      let release, asked=0;
      page.on('dialog',dialog=>{asked++;return dialog.accept();});
      readGate = new Promise(resolve=>release=resolve);
      const started = new Promise(resolve=>reading=resolve);
      await reload.click();
      await started;
      await typeName.fill('等待期間輸入');
      readGate=null; release();
      await page.getByText('讀取期間有新的修改，已保留本頁內容，班表尚未更新',{exact:false}).waitFor();
      assert.equal(await typeName.inputValue(),'等待期間輸入');
      assert.equal(await page.getByText('06:00–14:00').count(),0);
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'保留提示不水平溢出');
      await shot('manager-reload-kept');
      await reload.click();
      await page.getByText('06:00–14:00').first().waitFor();
      assert.equal(await page.locator('#type-form').count(),0);
      assert.equal(asked,2,'每次覆蓋都重新確認');
      stored={...demoWorkspace(),types:[],workers:[],demand:{}};
      await page.reload({waitUntil:'domcontentloaded'});
      for(const hash of ['types','demand']) {
        await page.evaluate(hash=>location.hash='#'+hash,hash);
        await page.locator('.state-empty:visible').waitFor();
        assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),hash+' 頁面不水平溢出');
      }
    }
    assert.deepEqual(errors,[]);
    console.log(`${width} ${theme} ${role} 通過`);
    await context.close();
  }
  // app.js 沒有載入成功時，15 秒後提供重新載入。
  const page = await browser.newPage();
  await page.route('**/*',async route=>{
    const path = new URL(route.request().url()).pathname;
    const file = {'/':'index.html','/app.css':'app.css','/tokens.css':'tokens.css'}[path];
    if(!file) return route.abort();
    await route.fulfill({body:await readFile(new URL(file,root)),contentType:file.endsWith('.css')?'text/css':'text/html'});
  });
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.goto('http://shiftflow.test/');
  const retry = page.getByRole('link',{name:'重新載入',exact:true});
  assert.equal(await retry.isVisible(),false);
  await retry.waitFor({state:'visible',timeout:20000});
  console.log('載入逾時提示 通過');
} finally {await browser.close();}
console.log(`截圖：${artifacts}`);
