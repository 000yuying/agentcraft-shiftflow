const {chromium} = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true});
try{for(const viewport of [{width:1440,height:1000},{width:390,height:844}]){
 const context=await browser.newContext({viewport});const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:8015/');
 await page.getByLabel('帳號',{exact:true}).fill(process.env.SHIFTFLOW_TEST_USERNAME);
 await page.getByLabel('密碼',{exact:true}).fill(process.env.SHIFTFLOW_TEST_PASSWORD);
 await page.getByRole('button',{name:'登入',exact:true}).click();
 await page.waitForURL('http://127.0.0.1:8015/');
 await page.getByRole('button',{name:'產生班表',exact:true}).click();await page.locator('tbody tr').first().waitFor();assert.equal(await page.locator('tbody tr').count(),2);
 await page.getByRole('button',{name:'保存排班需求'}).click();await page.getByRole('status').waitFor();
 await page.reload();await page.getByRole('button',{name:'載入已保存需求'}).click();await page.locator('tbody tr').first().waitFor();assert.equal(await page.locator('tbody tr').count(),2);
 await page.getByLabel('人員與可用班別').fill('worker-a,0,day-1 day-2');assert.equal(await page.locator('tbody tr').count(),0);
 await page.getByRole('button',{name:'產生班表',exact:true}).click();await page.getByText('未產生可保存的班表').waitFor();assert.equal(await page.getByRole('button',{name:'保存排班需求'}).isDisabled(),true);
 await page.getByLabel('班別需求').fill('bad-date,not-a-date,1');await page.getByRole('button',{name:'產生班表',exact:true}).click();await page.getByRole('alert').waitFor();
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);assert.deepEqual(errors,[]);await context.close();
}console.log('2 desktop/mobile scheduling journeys passed: solve, save/reload, infeasible, invalid, no overflow.');}finally{await browser.close();}
