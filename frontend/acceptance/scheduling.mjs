const { chromium } = await import(
  process.env.PLAYWRIGHT_MODULE || "playwright"
);
import assert from "node:assert/strict";
const base = process.env.SHIFTFLOW_BASE_URL || "http://127.0.0.1:8015";
const browser = await chromium.launch({ headless: true });
try {
  for (const viewport of [
    { width: 1440, height: 1000 },
    { width: 390, height: 844 },
    { width: 768, height: 1000 },
  ]) {
    const context = await browser.newContext({ viewport }),
      page = await context.newPage(),
      errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(base);
    await page
      .getByLabel("帳號", { exact: true })
      .fill(process.env.SHIFTFLOW_TEST_USERNAME);
    await page
      .getByLabel("密碼", { exact: true })
      .fill(process.env.SHIFTFLOW_TEST_PASSWORD);
    await page.getByRole("button", { name: "登入", exact: true }).click();
    await page.waitForURL(base + "/");
    await page.goto(base + "/#dashboard");
    await page
      .getByRole("button", { name: "載入示範資料", exact: true })
      .click();
    await page.getByRole("button", { name: "產生班表", exact: true }).click();
    await page.goto(base + "/#schedule");
    await page.locator(".calendar tbody tr").first().waitFor();
    assert.equal(await page.locator(".calendar tbody tr").count(), 12);
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      `${viewport.width}px：週班表 不應有整頁水平溢出`,
    );
    assert.ok((await page.locator(".calendar .shift").count()) > 0);
    assert.equal(await page.locator('.legend .color-chip').count(), 3);
    assert.match(await page.locator('.legend').textContent(), /早班 · 07:00–15:00/);
    for (const dark of [false, true]) {
      await page.evaluate((dark) => document.documentElement.dataset.theme = dark ? "dark" : "light", dark);
      const colors = await page.locator('.calendar .shift').evaluateAll((nodes) =>
        Object.fromEntries(nodes.map((node) => [node.textContent.trim(), getComputedStyle(node).backgroundColor])));
      assert.equal(new Set(Object.values(colors)).size, 3);
      assert.ok(Object.values(colors).every((c) => c !== 'rgba(0, 0, 0, 0)'));
    }
    const name = await page.locator(".calendar tbody th").first().textContent();
    await page.getByLabel("搜尋員工", { exact: true }).fill(name.trim());
    assert.equal(await page.locator(".calendar tbody tr").count(), 1);
    await page.getByLabel("搜尋員工", { exact: true }).fill("");
    await page.goto(base + "/#dashboard");
    await page
      .getByRole("heading", { name: "每日人力", exact: true })
      .waitFor();
    assert.equal(await page.locator(".calendar").count(), 0);
    assert.equal(await page.locator(".workloads li").count(), 12);
    assert.ok(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      `${viewport.width}px：儀表板 不應有整頁水平溢出`,
    );
    await page.getByRole("link", { name: "查看完整週班表" }).click();
    if (viewport.width < 640) {
      await page.getByRole("button", { name: "切換導覽選單" }).click();
      assert.equal(
        await page.evaluate(() =>
          document.querySelector("aside").contains(document.activeElement),
        ),
        true,
      );
      await page.keyboard.press("Escape");
      assert.equal(await page.locator("aside.open").count(), 0);
    } else {
      assert.equal(await page.locator("aside").isVisible(), true);
    }
    await page.getByRole("button", { name: "保存班表", exact: true }).click();
    await page.getByText("班表與工作資料已保存。", { exact: true }).waitFor();
    await page.reload();
    await page.locator(".calendar tbody tr").first().waitFor();
    assert.equal(await page.locator(".calendar tbody tr").count(), 12);
    await page.goto(base + "/#types");
    await page.getByRole('button', { name: '編輯', exact: true }).first().click();
    assert.equal(await page.getByRole('radio').count(), 5);
    const blue = page.getByRole('radio', { name: '藍色', exact: true });
    await blue.focus();
    await page.keyboard.press('ArrowRight');
    assert.equal(await page.getByRole('radio', { name: '綠色', exact: true }).isChecked(), true);
    await page.getByRole('radio', { name: '玫瑰色', exact: true }).check();
    await page.getByRole('button', { name: '儲存班別', exact: true }).click();
    assert.equal(await page.locator('tbody .shift-rose').count(), 1);
    await page.getByRole('button', { name: '產生班表', exact: true }).click();
    await page.goto(base + "/#schedule");
    await page.locator('.calendar .shift-rose').first().waitFor();
    assert.match(await page.locator('.legend .shift-rose').textContent(), /早班/);
    await page.goto(base + "/#demand");
    await page
      .getByLabel("2026-12-07 早班 需求人數", { exact: true })
      .fill("13");
    await page.getByRole("button", { name: "產生班表", exact: true }).click();
    await page.getByRole("alert").waitFor();
    await page.goto(base + "/#schedule");
    await page.getByText("可能原因", { exact: true }).waitFor();
    await page.getByText(/需求 13 人，可用 12 人，缺 1 人/).waitFor();
    assert.equal(
      await page
        .getByRole("button", { name: "保存班表", exact: true })
        .isDisabled(),
      true,
    );
    assert.equal(await page.locator(".calendar").count(), 0);
    assert.equal(
      await page.evaluate(
        () => document.documentElement.scrollWidth > innerWidth,
      ),
      false,
    );
    assert.deepEqual(errors, []);
    await context.close();
  }
  console.log("桌機、平板與手機排班流程通過。");
} finally {
  await browser.close();
}
