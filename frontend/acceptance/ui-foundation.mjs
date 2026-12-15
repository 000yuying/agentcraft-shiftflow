// 以瀏覽器 HTML parser 載入原始展示頁，再由 Vue 讀取 in-DOM 範本。
// 使用現有 Playwright；不啟動後端、不寫入業務資料。
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = new URL('../',import.meta.url);
const browser = await chromium.launch({headless:true});
try {
  for (const width of [1440,390]) for (const theme of ['light','dark']) {
    const page = await browser.newPage({viewport:{width,height:900}});
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.route('http://shiftflow.test/**',async route=>{
      const path=new URL(route.request().url()).pathname.slice(1);
      const assets={'ui-kit.html':'text/html','ui-kit.js':'text/javascript','ui.js':'text/javascript','theme.js':'text/javascript','tokens.css':'text/css','ui.css':'text/css','vue.js':'text/javascript'};
      if(!assets[path])return route.abort();
      const file=path==='vue.js'?'node_modules/vue/dist/vue.esm-browser.prod.js':path;
      await route.fulfill({body:await readFile(new URL(file,root)),contentType:assets[path]});
    });
    await page.goto(`http://shiftflow.test/ui-kit.html?theme=${theme}`);
    await page.waitForSelector('#kit:not([v-cloak])');
    for(const [selector,count] of Object.entries({'.ui-field':12,'input[type="search"]':6,'.ui-tabs':12,'.ui-avatar':12,'.ui-card':6,'.ui-table':6,'.ui-dialog':6,'.ui-sidebar':6,'.ui-topbar':6,'.ui-mobile-nav':12,'.ui-state:not(.ui-banner)':48,'.ui-banner':48,'.ui-badge':35})) {
      assert.equal(await page.locator(selector).count(),count,`${width}/${theme} ${selector}`);
    }
    assert.equal(await page.locator('ui-input,ui-tabs,ui-avatar,ui-table,ui-sidebar,ui-mobile-nav,ui-state').count(),0);
    const sidebar=page.locator('.ui-sidebar').first();
    if(width===390){
      assert.equal(await sidebar.isVisible(),false);
      await page.locator('.ui-sidebar-toggle').first().click();
      assert.equal(await sidebar.isVisible(),true);
    }
    assert.deepEqual(await sidebar.locator('nav button').allTextContents(),['▦週班表','♙員工','✓申請審核','◷假勤','▥工時報表','⌂多店總覽','⚙設定']);
    const tabs=page.locator('.ui-tabs').first();
    await tabs.locator('button').first().focus();
    await page.keyboard.press('End');
    assert.equal(await tabs.locator('button').last().getAttribute('aria-pressed'),'true');
    const trigger=page.getByRole('button',{name:'開啟對話框'}).first();
    await trigger.click();
    const dialog=page.locator('dialog').first();
    assert.equal(await dialog.evaluate(d=>d.open),true);
    const box=await dialog.boundingBox();
    assert.ok(Math.abs(box.y+box.height/2-450)<2,'對話框垂直置中');
    assert.equal(await dialog.getByRole('button').count(),2);
    await page.keyboard.press('Tab');
    assert.equal(await dialog.evaluate(d=>d.contains(document.activeElement)),true);
    await page.keyboard.press('Escape');
    assert.equal(await trigger.evaluate(d=>d===document.activeElement),true);
    await trigger.click();
    await dialog.getByRole('button',{name:'重新登入'}).click();
    assert.equal(await dialog.evaluate(d=>d.open),false);
    assert.equal(await page.locator('p[role="status"]').textContent(),'展示重新登入');
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,'頁面不溢位');
    const mobile=page.locator('.ui-mobile-nav button').first();
    assert.equal(await mobile.evaluate(d=>getComputedStyle(d).flexDirection),'column');
    const disabled=page.locator('[data-preview="disabled"] .ui-tabs button[aria-pressed="true"]').first();
    assert.equal(await disabled.isDisabled(),true);
    assert.deepEqual(errors,[]);
    console.log(`通過 ${width}px／${theme}：HTML 解析、全部元件、7 項導覽、手機收合、鍵盤、雙按鈕對話框置中與焦點、無水平溢位`);
    await page.close();
  }
} finally {await browser.close();}
