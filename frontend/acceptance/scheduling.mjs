// 僅使用獨立測試資料庫：此流程會清空並取代共用工作區。
import assert from "node:assert/strict";
import { acceptanceBaseUrl } from "./local-config.mjs";
const { chromium } = await import(
  process.env.PLAYWRIGHT_MODULE || "playwright"
);
assert.equal(
  process.env.SHIFTFLOW_ACCEPT_RESET,
  "1",
  "請在獨立測試服務設定 SHIFTFLOW_ACCEPT_RESET=1，允許重設測試工作區",
);
for (const key of [
  "SHIFTFLOW_TEST_USERNAME",
  "SHIFTFLOW_TEST_PASSWORD",
  "SHIFTFLOW_VIEWER_USERNAME",
  "SHIFTFLOW_VIEWER_PASSWORD",
])
  assert.ok(process.env[key], `缺少 ${key}`);
const base = acceptanceBaseUrl();
const browser = await chromium.launch({
  headless: true,
  ...(process.env.SHIFTFLOW_CHROMIUM_EXECUTABLE
    ? { executablePath: process.env.SHIFTFLOW_CHROMIUM_EXECUTABLE }
    : {}),
});
async function login(page, viewer = false) {
  await page.goto(base + "/login");
  await page
    .getByLabel("帳號", { exact: true })
    .fill(
      process.env[
        viewer ? "SHIFTFLOW_VIEWER_USERNAME" : "SHIFTFLOW_TEST_USERNAME"
      ],
    );
  await page
    .getByLabel("密碼", { exact: true })
    .fill(
      process.env[
        viewer ? "SHIFTFLOW_VIEWER_PASSWORD" : "SHIFTFLOW_TEST_PASSWORD"
      ],
    );
  await page.getByRole("button", { name: "登入", exact: true }).click();
  await page.waitForURL(base + "/");
  await page
    .getByRole("heading", { name: /週班表/ })
    .first()
    .waitFor();
}
async function stored(page) {
  await page.waitForFunction(() =>
    [...document.querySelectorAll("[role=status]")].some(
      (n) => n.textContent.trim() === "✓ 已儲存",
    ),
  );
}
async function noOverflow(page) {
  assert.ok(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
    "整頁不應水平溢出",
  );
}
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
    await login(page);
    // 測試服務的工作區歸零，不刪除帳號或既有 schedules。
    assert.equal(
      await page.evaluate(async () => {
        const me = await (await fetch("/api/auth/me")).json();
        return (
          await fetch("/api/workspace", {
            method: "PUT",
            headers: {
              "Content-Type": "application/json",
              "X-CSRF-Token": me.csrf,
            },
            body: JSON.stringify({
              workspace: {
                start: "2026-12-07",
                workers: [],
                types: [],
                demand: {},
              },
            }),
          })
        ).status;
      }),
      200,
    );
    // 工作區由 API 歸零後重新載入，避免沿用登入時已載入的舊資料。
    await page.reload();
    await page.goto(base + "/#dashboard");
    await page.waitForURL(base + "/#schedule");
    await page
      .getByRole("heading", { name: "還沒有員工", exact: true })
      .waitFor();
    for (const [route, text] of [
      ["workers", "還沒有員工"],
      ["types", "還沒有班別"],
      ["demand", "還沒有班別，請先新增班別再填寫需求"],
    ]) {
      await page.goto(base + "/#" + route);
      await page.getByRole("heading", { name: text, exact: true }).waitFor();
      assert.equal(
        await page
          .getByRole("button", { name: "產生班表", exact: true })
          .count(),
        0,
      );
      await noOverflow(page);
    }
    await page.goto(base + "/#schedule");
    await page
      .getByRole("button", { name: "載入示範資料", exact: true })
      .click();
    await stored(page);
    await page.getByRole("button", { name: "產生班表", exact: true }).click();
    await page.getByText("班表已產生並自動儲存。", { exact: true }).waitFor();
    assert.equal(await page.locator(".calendar tbody tr").count(), 12);
    await page.reload();
    await page.locator(".calendar tbody tr").first().waitFor();
    assert.equal(await page.locator(".calendar tbody tr").count(), 12);
    assert.equal(
      await page.getByRole("button", { name: "保存班表", exact: true }).count(),
      0,
    );
    await noOverflow(page);
    await page.goto(base + "/#workers");
    await page
      .getByRole("button", { name: "編輯員工 林沐晴", exact: true })
      .click();
    await page.getByLabel("姓名", { exact: true }).fill("測試員工甲");
    await page.getByRole("button", { name: "儲存員工", exact: true }).click();
    await stored(page);
    await page.reload();
    await page
      .getByRole("rowheader", { name: "測試員工甲", exact: true })
      .waitFor();
    await page.goto(base + "/#types");
    await page
      .getByRole("button", { name: "編輯", exact: true })
      .first()
      .click();
    assert.equal(await page.getByRole("radio").count(), 5);
    await page.getByRole("radio", { name: "藍色", exact: true }).focus();
    await page.keyboard.press("ArrowRight");
    assert.ok(
      await page.getByRole("radio", { name: "綠色", exact: true }).isChecked(),
    );
    await page.getByRole("radio", { name: "玫瑰色", exact: true }).check();
    await page.getByRole("button", { name: "儲存班別", exact: true }).click();
    await stored(page);
    await page.goto(base + "/#schedule");
    await page.getByRole("button", { name: "產生班表", exact: true }).click();
    await page.locator(".calendar .shift-rose").first().waitFor();
    for (const dark of [false, true]) {
      await page.evaluate(
        (dark) =>
          (document.documentElement.dataset.theme = dark ? "dark" : "light"),
        dark,
      );
      const colors = await page
        .locator(".calendar .shift")
        .evaluateAll((nodes) =>
          Object.fromEntries(
            nodes.map((n) => [
              n.textContent.trim(),
              getComputedStyle(n).backgroundColor,
            ]),
          ),
        );
      assert.equal(new Set(Object.values(colors)).size, 3);
      assert.ok(Object.values(colors).every((c) => c !== "rgba(0, 0, 0, 0)"));
    }
    const viewerContext = await browser.newContext({ viewport }),
      viewer = await viewerContext.newPage();
    viewer.on("pageerror", (e) => errors.push(e.message));
    await login(viewer, true);
    await viewer.locator(".calendar .shift-rose").first().waitFor();
    assert.equal(await viewer.locator(".calendar tbody tr").count(), 12);
    assert.match(
      await viewer.locator(".legend .shift-rose").textContent(),
      /早班 07:00–15:00/,
    );
    for (const name of ["產生班表", "載入示範資料", "保存班表"])
      assert.equal(
        await viewer.getByRole("button", { name, exact: true }).count(),
        0,
      );
    await noOverflow(viewer);
    await viewerContext.close();
    await page.goto(base + "/#demand");
    await page
      .getByLabel("2026-12-07 早班 需求人數", { exact: true })
      .fill("13");
    await stored(page);
    await page.goto(base + "/#schedule");
    await page.getByRole("button", { name: "產生班表", exact: true }).click();
    await page.getByRole("alert").waitFor();
    await page.getByText(/需求 13 人，可用 12 人，缺 1 人/).waitFor();
    assert.equal(await page.locator(".calendar").count(), 1);
    await noOverflow(page);
    if (viewport.width < 1024) {
      await page.getByRole("button", { name: "切換導覽選單" }).click();
      assert.ok(
        await page.evaluate(() =>
          document.querySelector("aside").contains(document.activeElement),
        ),
      );
      await page.keyboard.press("Escape");
      assert.equal(await page.locator("aside.open").count(), 0);
    }
    assert.deepEqual(errors, []);
    await context.close();
  }
  console.log(
    "桌機、平板與手機：空狀態、自動保存、重新載入、色票、檢視者與無解引導通過。",
  );
} finally {
  await browser.close();
}
