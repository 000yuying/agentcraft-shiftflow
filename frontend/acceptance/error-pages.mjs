// 使用派工環境既有 Playwright；攔截靜態檔案，不啟動後端、不寫入業務資料。
import assert from 'node:assert/strict';
import {readFile, mkdir} from 'node:fs/promises';
const {chromium}=await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root=new URL('../',import.meta.url);
const output=process.env.SHIFT_ERROR_SCREENSHOTS;
if(output)await mkdir(output,{recursive:true});
const browser=await chromium.launch({headless:true});
const pages={'404.html':'找不到這個頁面','500.html':'系統暫時出了問題','403.html':'你沒有權限查看這個頁面','maintenance.html':'系統維護中'};
try {
  for(const width of [1440,1024,768,390]) for(const theme of ['light','dark']) {
    const context=await browser.newContext({viewport:{width,height:900},colorScheme:theme});
    await context.addInitScript(t=>localStorage.setItem('shiftflow-theme',t),theme);
    const errors=[];
    const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));
    await context.route('http://shiftflow.test/**',async route=>{
      const path=new URL(route.request().url()).pathname;
      assert.equal(route.request().method(),'GET','驗收不得送出寫入請求');
      // fulfill 的 HTML 標頭明確指定 UTF-8，避免 Chromium 將中文入口解碼成亂碼。
      if(path==='/' || path==='/return-source')return route.fulfill({contentType:'text/html; charset=utf-8',body:'<!doctype html><html lang="zh-Hant-TW"><meta charset="utf-8"><title>班表測試入口</title><a href="/404.html">錯誤頁</a></html>'});
      const files={...Object.fromEntries(Object.keys(pages).map(p=>['/'+p,[p,'text/html; charset=utf-8']])),
        '/deep/missing':['404.html','text/html; charset=utf-8'], '/tokens.css':['tokens.css','text/css'],
        '/app.css':['app.css','text/css'],'/theme.js':['theme.js','text/javascript'],
        '/fonts/inter-latin-wght-normal.woff2':['fonts/inter-latin-wght-normal.woff2','font/woff2']};
      if(!files[path])throw new Error('非預期請求：'+path);
      const [file,contentType]=files[path];
      await route.fulfill({body:await readFile(new URL(file,root)),contentType,status:path==='/deep/missing'?404:200});
    });
    for(const [file,title] of Object.entries(pages)) {
      await page.goto('http://shiftflow.test/'+file);
      await page.getByRole('heading',{name:title,exact:true}).waitFor();
      await page.waitForFunction(t=>document.documentElement.dataset.theme===t,theme);
      await page.evaluate(()=>document.fonts.ready);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
      for(const control of await page.locator('.error-actions a, .error-actions button').all()) {
        if(!await control.isVisible())continue;
        const box=await control.boundingBox(); assert.ok(box.width>=44 && box.height>=(width<=600?52:44));
        if(await control.isDisabled()) {
          assert.equal(await control.getAttribute('aria-describedby'),'unavailable');
          assert.ok((await page.locator('#unavailable').innerText()).trim());
          assert.equal(await page.locator('#unavailable').isVisible(),true);
        }
      }
      // 以瀏覽器實際計算色彩，驗證主要文字、說明及按鈕的對比。
      const ratios=await page.evaluate(()=>{
        const luminance=s=>{const values=s.match(/[\d.]+/g).slice(0,3).map(Number).map(n=>{n/=255;return n<=.04045?n/12.92:((n+.055)/1.055)**2.4});return values.reduce((a,n,i)=>a+n*[.2126,.7152,.0722][i],0)};
        return [...document.querySelectorAll('h1,.error-message p,.error-code,.error-actions a,.error-actions button')].filter(e=>e.getClientRects().length).map(e=>{
          let p=e,bg;while(p){bg=getComputedStyle(p).backgroundColor;if(!bg.endsWith(', 0)')&&bg!=='transparent')break;p=p.parentElement;}
          const f=luminance(getComputedStyle(e).color),b=luminance(bg);return {text:e.textContent,ratio:(Math.max(f,b)+.05)/(Math.min(f,b)+.05)};
        });
      });
      for(const {text,ratio} of ratios)assert.ok(ratio>=4.5,`${text}：${ratio}`);
      for(const control of await page.locator('.error-actions a, .error-actions button:not(:disabled)').all()) {
        if(!await control.isVisible())continue;
        await page.keyboard.press('Tab');
        assert.equal(await control.evaluate(e=>document.activeElement===e),true,'Tab 順序須略過停用按鈕');
        assert.equal(await control.evaluate(e=>{const s=getComputedStyle(e);return e.matches(':focus-visible') && s.outlineStyle!=='none' && parseFloat(s.outlineWidth)>0;}),true,'鍵盤焦點須可見');
      }
      if(output)await page.screenshot({path:`${output}/${file}-${width}-${theme}.png`,fullPage:true});
      if(file==='500.html') {
        const navigation=page.waitForEvent('load');await page.getByRole('button',{name:'重新整理'}).click();await navigation;
        assert.equal(new URL(page.url()).pathname,'/500.html');
        await page.getByRole('heading',{name:title,exact:true}).waitFor();
      }
      await page.locator('.error-actions a').first().click();await page.waitForURL('http://shiftflow.test/');
    }
    // 新分頁直接進入：沒有 referrer／可返回的站內前頁。
    const direct=await context.newPage();
    direct.on('pageerror',e=>errors.push(e.message));
    const missing=await direct.goto('http://shiftflow.test/deep/missing');
    assert.equal(missing.status(),404);
    assert.equal(await direct.evaluate(()=>document.referrer),'');
    await direct.getByRole('button',{name:'回上一頁'}).click();
    await direct.waitForURL('http://shiftflow.test/',{waitUntil:'load'});
    await direct.close();
    // 站外來源不得 history.back；即使同分頁已有歷史也回首頁。
    await page.goto('http://shiftflow.test/deep/missing',{referer:'https://outside.test/'});
    assert.equal(await page.evaluate(()=>document.referrer),'https://outside.test/');
    await page.getByRole('button',{name:'回上一頁'}).click();
    await page.waitForURL('http://shiftflow.test/',{waitUntil:'load'});
    // 來源刻意使用非首頁，才能辨別 history.back 與一律導向 /。
    await page.goto('http://shiftflow.test/return-source');
    assert.equal(await page.evaluate(()=>document.characterSet),'UTF-8');
    await page.getByRole('link',{name:'錯誤頁',exact:true}).click();
    await page.waitForURL('http://shiftflow.test/404.html',{waitUntil:'load'});
    assert.equal(await page.evaluate(()=>document.referrer),'http://shiftflow.test/return-source');
    await page.getByRole('button',{name:'回上一頁'}).click();
    await page.waitForURL('http://shiftflow.test/return-source',{waitUntil:'load'});
    await page.getByRole('link',{name:'錯誤頁',exact:true}).waitFor();
    assert.deepEqual(errors,[]);
    console.log(`通過 ${width}px／${theme}：四頁、觸控、對比、鍵盤、返回、重試、無溢位`);
    await context.close();
  }
} finally {await browser.close();}
