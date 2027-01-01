import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createSSRApp, nextTick } from "vue";
import { renderToString } from "vue/server-renderer";
import {
  workerIdentities,
  shiftHours,
  effectiveAssignments,
  coverage,
  shortShifts,
  candidates,
  calendar,
  workloads,
  dailyStaffing,
  slotGrid,
  applyLeaves,
  leavesOn,
  demoWorkspace,
  toPayload,
} from "../schedule-model.js";

const identities = workerIdentities([
  { name: "陳星禾", code: "E-012", role: "正職" },
  { name: "陳星禾", code: "E-026" },
  { name: "黃以安", code: "E-007" },
  { name: "林", code: "E-004" },
]);
const shifts = [
  { id: "2026-12-07_早班", date: "2026-12-07", demand: 2 },
  { id: "2026-12-07_晚班", date: "2026-12-07", demand: 1 },
  { id: "2026-12-08_早班", date: "2026-12-08", demand: 1 },
];
const payload = {
  shifts,
  workers: identities.map((w) => ({
    id: w.id,
    name: w.name,
    max_shifts: 2,
    available: shifts.map((s) => s.id),
  })),
};
const manual = [
  { shift_id: shifts[0].id, worker_id: "E-012" },
  { shift_id: shifts[0].id, worker_id: "E-026" },
];
test("同名員工以不同 id 各自指派，身分標籤、頭像、空編號與職別", () => {
  assert.equal(identities[0].dup, true);
  assert.equal(identities[1].dup, true);
  assert.equal(identities[0].initial, "星");
  assert.equal(identities[3].initial, "林");
  assert.deepEqual(workerIdentities([{ name: " 王 " }])[0], {
    id: "王",
    name: "王",
    code: null,
    role: null,
    dup: false,
    initial: "王",
  });
  const a = effectiveAssignments(
    payload,
    { status: "infeasible", assignments: [] },
    manual,
  );
  assert.deepEqual(a[0].worker_ids, ["E-012", "E-026"]);
  assert.equal(calendar(payload, a)[0].cells[0][0].name, "早班");
  assert.equal(calendar(payload, a)[1].cells[0][0].name, "早班");
  assert.equal(calendar(payload, a)[2].cells[0].length, 0);
  assert.equal(workloads(payload, a).filter((w) => w.assigned === 1).length, 2);
});
test("時段解析包含跨日、分鐘、非法時間與破折號", () => {
  for (const [time, h] of [
    ["23:00–07:00", 8],
    ["07:30-15:00", 7.5],
    [" 09:00 – 17:00 ", 8],
    ["00:00–00:00", 0],
    ["24:00-07:00", null],
    ["12:60-13:00", null],
    ["未提供時段", null],
    ["9:00-17:00", null],
  ])
    assert.equal(shiftHours(time), h);
});
test("僅合併可行結果與暫排，不重複 id、不變更輸入；覆蓋率依足額班次計算", () => {
  const result = {
    status: "feasible",
    assignments: [
      { shift_id: shifts[0].id, date: shifts[0].date, worker_ids: ["E-012"] },
    ],
  };
  const snapshot = JSON.stringify(result);
  const base = effectiveAssignments(payload, result, []);
  assert.deepEqual(coverage(payload, base), {
    covered: 0,
    total: 3,
    percent: 0,
    slotsAssigned: 1,
    slotsDemand: 4,
  });
  const a = effectiveAssignments(payload, result, manual);
  assert.equal(a[0].worker_ids.length, 2);
  assert.equal(coverage(payload, a).percent, 33);
  assert.equal(shortShifts(payload, a)[0].id, shifts[1].id);
  assert.equal(dailyStaffing(payload, a)[0].short, false);
  assert.equal(JSON.stringify(result), snapshot);
  assert.equal(
    effectiveAssignments(payload, { ...result, status: "unknown" }, []).length,
    0,
  );
  assert.equal(coverage({ shifts: [], workers: [] }, []).percent, null);
});
test("候選排除單日已排、每週滿額、零上限、不可上班及請假者，依班數與姓名排序", () => {
  const a = effectiveAssignments(payload, null, [
    manual[0],
    { shift_id: shifts[2].id, worker_id: "E-026" },
  ]);
  const p = structuredClone(payload);
  p.workers[1].max_shifts = 1;
  p.workers[3].max_shifts = 0;
  assert.deepEqual(candidates(p, a, shifts[1].id), [
    { id: "E-007", assigned: 0, max: 2, remaining: 1, best: true },
  ]);
  p.workers[2].available = [];
  assert.deepEqual(candidates(p, a, shifts[1].id), []);
  const sorted = candidates(payload, [], shifts[0].id);
  assert.equal(sorted[0].best, true);
  assert.equal(sorted.filter((w) => w.best).length, 1);
  const fewer = candidates(payload, a, shifts[2].id);
  assert.equal(fewer[0].assigned, 0);
  assert.deepEqual(
    candidates(
      payload,
      [],
      shifts[0].id,
      identities.map((w) => ({
        worker_id: w.id,
        date: shifts[0].date,
        status: "pending",
        kind: "事假",
      })),
    ),
    [],
  );
  assert.deepEqual(candidates(payload, [], "missing"), []);
});
test("時段檢視列出多人、同名與暫排，空位數即時更新", () => {
  const a = effectiveAssignments(payload, null, manual);
  const grid = slotGrid(payload, a, identities);
  assert.equal(grid.length, 2);
  assert.equal(grid[0].cells[0].assigned, 2);
  assert.equal(grid[0].cells[0].missing, 0);
  assert.deepEqual(
    grid[0].cells[0].workers.map((w) => [w.id, w.dup, w.manual]),
    [
      ["E-012", true, true],
      ["E-026", true, true],
    ],
  );
  assert.equal(grid[1].cells[0].missing, 1);
});
test("已核准請假移出所有當日指派及暫排，待審保留、缺額與覆蓋率更新", () => {
  const a = effectiveAssignments(payload, null, [
    ...manual,
    { shift_id: shifts[1].id, worker_id: "E-012" },
  ]);
  const leaves = [
    {
      worker_id: "E-012",
      date: shifts[0].date,
      kind: "特休",
      status: "approved",
    },
    {
      worker_id: "E-026",
      date: shifts[0].date,
      kind: "病假",
      status: "pending",
    },
  ];
  const snapshot = JSON.stringify(a),
    updated = applyLeaves(payload, a, leaves);
  assert.deepEqual(updated.removed, [
    { shift_id: shifts[0].id, worker_id: "E-012", kind: "特休" },
    { shift_id: shifts[1].id, worker_id: "E-012", kind: "特休" },
  ]);
  assert.deepEqual(updated.assignments[0].worker_ids, ["E-026"]);
  assert.equal(coverage(payload, updated.assignments).covered, 0);
  assert.equal(shortShifts(payload, updated.assignments)[0].missing, 1);
  assert.equal(calendar(payload, updated.assignments)[0].cells[0].length, 0);
  assert.equal(
    slotGrid(payload, updated.assignments, identities)[0].cells[0].missing,
    1,
  );
  assert.equal(JSON.stringify(a), snapshot);
  assert.equal(leavesOn(leaves, shifts[0].date).length, 2);
});

// 不啟動服務：執行真實 setup、Vue SSR 樣板及操作，HTTP 僅記錄既有契約。
export async function loadApp(role = "manager", onlyOne = false, options = {}) {
  const html = await readFile(
    new URL("../index.html", import.meta.url),
    "utf8",
  );
  const template = html
    .split('<div id="app" v-cloak>')[1]
    .split('<script type="module"')[0]
    .replace(/<\/div>\s*$/, "");
  const listeners = {},
    calls = [];
  const workspace = demoWorkspace();
  if (options.codeIdentity) {
    workspace.workers.forEach((p,i) => { p.code = 'E-' + String(i+1).padStart(3,'0'); });
    workspace.workers[1].name = workspace.workers[0].name;
  }
  if (onlyOne) {
    for (const key of Object.keys(workspace.demand)) workspace.demand[key] = 0;
    workspace.demand["2026-12-07_早班"] = 1;
  }
  globalThis.document = {
    querySelector: () => ({ innerHTML: template }),
    documentElement: { dataset: { theme: "light" } },
  };
  globalThis.matchMedia = () => ({ matches: false, addEventListener() {} });
  globalThis.addEventListener = (name, fn) => (listeners[name] ??= []).push(fn);
  globalThis.location = { hash: "#schedule", replace() {} };
  globalThis.localStorage = {
    getItem() {
      return null;
    },
    setItem() {},
  };
  globalThis.confirm = () => true;
  Object.defineProperty(globalThis, "navigator", { configurable: true, value: { onLine: options.online !== false } });
  globalThis.fetch = async (path, requestOptions) => {
    calls.push({ path, options: requestOptions });
    if (path.startsWith("/api/workspace") && options.failLoad) throw Error("讀取失敗");
    return {
      ok: true,
      json: async () =>
        path === "/api/auth/me"
          ? { role, csrf: "test" }
          : { workspace, result: { status: "infeasible", assignments: [] } },
    };
  };
  let src = await readFile(new URL("../app.js", import.meta.url), "utf8");
  src = src
    .replace(
      'from "/vue.js"',
      `from ${JSON.stringify(
        new URL("../node_modules/vue/index.mjs", import.meta.url).href,
      )}`,
    )
    .replace(
      'from "/schedule-model.js"',
      `from ${JSON.stringify(
        new URL("../schedule-model.js", import.meta.url).href,
      )}`,
    )
    .replace(
      'import { toggleTheme } from "/theme.js";',
      "const toggleTheme=()=>{};",
    )
    .replace(
      'import { loadDemo, showDemoBanner } from "/demo.js";',
      "const loadDemo=async()=>null,showDemoBanner=()=>{};",
    )
    .replace('from "/publish.js"', `from ${JSON.stringify(new URL("../publish.js", import.meta.url).href)}`);
  src =
    src.slice(0, src.indexOf("if (identityResponse?.ok) {")) +
    "\nexport {workspaceApp};\n//" +
    role +
    onlyOne;
  const { workspaceApp } = await import(
    "data:text/javascript;base64," + Buffer.from(src).toString("base64")
  );
  const state = await workspaceApp.setup();
  return {
    state,
    calls,
    listeners,
    render: () =>
      renderToString(createSSRApp({ template, components: {StaffPage: {template:"<section>員工資料</section>"}}, setup: () => state })),
  };
}
test("真實 Vue 樣板呈現缺額、抽屜與暫排，操作不發出儲存請求並還原焦點", async () => {
  const { state: s, calls, render, listeners } = await loadApp();
  let html = await render();
  assert.match(html, /未排班次/);
  assert.match(html, /找人補班/);
  let focused = "";
  s.panelTitle.value = {
    focus() {
      focused = "title";
    },
  };
  s.scheduleMessage.value = {
    focus() {
      focused = "message";
    },
  };
  await s.openCandidates(s.shortages.value[0].id, {
    currentTarget: { isConnected: false },
  });
  assert.equal(focused, "title");
  html = await render();
  assert.match(html, /role="dialog"/);
  assert.match(html, /最適合/);
  const before = calls.length;
  await s.assignPerson(s.people.value[0]);
  assert.equal(focused, "message");
  assert.equal(s.selected.value, null);
  assert.equal(s.manual.value.length, 1);
  assert.equal(s.staffing.value[0].assigned, 1);
  assert.equal(calls.length, before);
  html = await render();
  assert.match(html, /· 暫排/);
  assert.match(s.notice.value, /尚未儲存到伺服器/);
  s.narrow.value = true;
  await s.openCandidates(s.shortages.value[0].id);
  html = await render();
  assert.match(html, /role="dialog" aria-modal="true"/);
  for (const listener of listeners.keydown)
    listener({ key: "Escape", preventDefault() {} });
  await nextTick();
  assert.equal(s.selected.value, null);
  s.view.value = "slots";
  html = await render();
  assert.match(html, /各時段排班人員/);
  assert.match(html, /補人/);
  assert.match(html, /請假/);
  s.leaveForm.value = {
    worker_id: s.workspace.value.workers[0].name,
    date: s.days.value[0],
    kind: "特休",
    status: "approved",
  };
  s.saveLeave();
  s.leaveForm.value = { ...s.leaves.value[0] };
  s.saveLeave();
  assert.match(s.error.value, /只能登記一筆/);
  assert.equal(calls.length, before);
});
test("檢視者顯示缺額與請假但沒有補人或編輯控制", async () => {
  const { state: s, render } = await loadApp("viewer");
  s.view.value = "slots";
  const html = await render();
  assert.match(html, /缺 1 人/);
  assert.doesNotMatch(
    [...html.matchAll(/<button\b[^>]*>[\s\S]*?<\/button>/g)].join(""),
    /找人補班|＋ 補人|＋ 請假|重新產生班表/,
  );
  await s.openCandidates(s.shortages.value[0].id);
  assert.equal(s.selected.value, null);
});

test("最後一個缺額暫排後立即達到百分之百，觸發按鈕消失時焦點回到已排滿提示", async () => {
  const { state: s, render, listeners, calls } = await loadApp("manager", true);
  let focused = false;
  s.scheduleMessage.value = {
    focus() {
      focused = true;
    },
  };
  await s.openCandidates(s.shortages.value[0].id, {
    currentTarget: { isConnected: false },
  });
  await s.assignPerson(s.people.value[0]);
  assert.equal(s.cover.value.percent, 100);
  assert.equal(s.shortages.value.length, 0);
  assert.equal(focused, true);
  const html = await render();
  assert.match(html, /本週班表已排滿/);
  assert.equal([...html.matchAll(/已把 /g)].length, 1);
  assert.match(html, /role="status" class="sr-only"/);
  assert.match(html, /class="manual-note">暫排只存在/);
  assert.doesNotMatch(html, /class="gap-slot"/);
  let prevented = false;
  listeners.beforeunload[0]({
    preventDefault() {
      prevented = true;
    },
  });
  assert.equal(prevented, true);
  const count = calls.length;
  globalThis.confirm = () => false;
  await s.solve();
  assert.equal(s.manual.value.length, 1);
  assert.equal(calls.length, count);
});
test("規格 token 值、定案 Logo、無網路字型與語意表頭", async () => {
  const css = await readFile(new URL("../tokens.css", import.meta.url), "utf8");
  const styles = await readFile(new URL("../app.css", import.meta.url), "utf8");
  const index = await readFile(
    new URL("../index.html", import.meta.url),
    "utf8",
  );
  const login = await readFile(
    new URL("../login.html", import.meta.url),
    "utf8",
  );
  const spec = await readFile(
    new URL(
      "../../docs/design/SHIFT-S015-frontend-redesign.md",
      import.meta.url,
    ),
    "utf8",
  );
  for (const line of spec.split("\n").filter((l) => l.startsWith("| `--ac-"))) {
    const cols = line.split("|"),
      names = [...cols[1].matchAll(/`(--ac-[\w-]+)`/g)].map((m) => m[1]);
    // SHIFT-S067 以 foundation.md 的新版設計統計覆寫這三組舊值。
    if (!names.length || names.some(name => ['--ac-border','--ac-warning','--ac-logo-m1','--ac-logo-m2','--ac-logo-m3'].includes(name))) continue;
    for (const theme of [0, 1]) {
      const colors = cols[3 + theme]?.match(/#[a-f\d]{6,8}/gi) ?? [];
      for (const color of colors)
        assert.ok(css.includes(color), `${names[0]} ${color}`);
    }
  }
  for (const page of [index, login]) {
    assert.match(page, /var\(--ac-logo-m3\)/);
    assert.match(page, /rx="2.75"/);
    assert.doesNotMatch(page, /fonts.googleapis|https?:\/\//);
  }
  assert.match(index, /<th scope="row"/);
  assert.match(index, /<th[^>]+scope="col"/);
  assert.match(
    styles,
    /\.segments \.short\s*\{\s*background:\s*var\(--ac-danger\)/,
  );
  assert.equal(demoWorkspace().types[0].color, "amber");
});

test("可行結果套用請假後列出實際缺額與原因，補滿後才顯示成功", async () => {
  const { state: s, render } = await loadApp("manager", true);
  const shift = toPayload(s.workspace.value).shifts.find((item) => item.demand);
  const worker = toPayload(s.workspace.value).workers[0];
  s.result.value = {
    status: "feasible",
    assignments: [
      { shift_id: shift.id, date: shift.date, worker_ids: [worker.id] },
    ],
  };
  assert.match(await render(), /所有需求均已完整滿足/);
  s.leaves.value = [
    {
      worker_id: worker.id,
      date: shift.date,
      kind: "特休",
      status: "approved",
    },
  ];
  let html = await render();
  assert.doesNotMatch(html, /所有需求均已完整滿足/);
  assert.match(html, /12\/07 週一 早班：需求 1 人，已排 0 人，缺 1 人/);
  assert.ok(html.includes("（" + worker.id + "請假）"));
  await s.openCandidates(shift.id);
  await s.assignPerson(s.people.value[0]);
  html = await render();
  assert.match(html, /所有需求均已完整滿足/);
  assert.equal([...html.matchAll(/已把 /g)].length, 1);
  assert.match(html, /role="status" class="sr-only"/);
  assert.match(html, /class="manual-note">暫排只存在/);
});

test("無解與逾時保留診斷，暫排後仍依實際缺額列出已排人數", async () => {
  const { state: s, render } = await loadApp();
  for (const status of ["infeasible", "unknown"]) {
    s.result.value = { status, assignments: [] };
    await s.openCandidates(s.shortages.value[0].id);
    await s.assignPerson(s.people.value[0]);
    const html = await render();
    assert.doesNotMatch(html, /所有需求均已完整滿足/);
    assert.match(html, /請到員工頁增加可上班的人員/);
    assert.match(html, /各班可用人數足夠/);
    assert.match(html, /已排 1 人，缺 1 人/);
    s.manual.value = [];
  }
});

test("修改工作資料保留請假，刪除員工僅清除該員工請假，離頁與登出皆確認", async () => {
  const { state: s, listeners, calls, render } = await loadApp();
  const [first, second] = toPayload(s.workspace.value).workers;
  s.leaves.value = [first, second].map((worker) => ({
    worker_id: worker.id,
    date: s.days.value[0],
    kind: "特休",
    status: "approved",
  }));
  s.workspace.value.demand[s.days.value[0] + "_早班"] = 3;
  s.workspace.value.types[0].time = "08:00–16:00";
  s.workspace.value.workers[0].max = 4;
  assert.equal(s.leaves.value.length, 2);
  s.workspace.value.workers.splice(1, 1);
  assert.deepEqual(
    s.leaves.value.map((leave) => leave.worker_id),
    [first.id],
  );
  // 清空自動儲存佇列，確認只有請假時也會阻擋離頁與登出。
  await s.retrySave();
  assert.equal(s.manual.value.length, 0);
  let prevented = false;
  listeners.beforeunload[0]({
    preventDefault() {
      prevented = true;
    },
  });
  assert.equal(prevented, true);
  const count = calls.length;
  globalThis.confirm = () => false;
  await s.logout();
  assert.equal(calls.length, count);
  await s.solve();
  assert.equal(s.leaves.value.length, 1);
  s.view.value = "slots";
  assert.match(
    await render(),
    /請假資料目前只存在這個頁面，尚未儲存到伺服器；重新整理後會清除。重新產生班表後仍會套用。/,
  );
});

test("手機姓名單行截斷、工時可換行，標題與管理表格套用手機修正", async () => {
  const { render } = await loadApp();
  const html = await render();
  assert.match(html, /class="worker-text"><b title="/);
  assert.match(html, /<small title="[^"]+ 小時/);
  const css = await readFile(new URL("../app.css", import.meta.url), "utf8");
  const mobile = css.split("@media (max-width:639px)")[1].split("@media")[0];
  assert.match(mobile, /\.avatar \{ display:none/);
  assert.match(mobile, /height:58px; flex-wrap:nowrap/);
  assert.match(mobile, /white-space:nowrap; text-overflow:ellipsis/);
  assert.match(
    mobile,
    /\.slot-calendar \.slot-cell, \.slot-calendar \.leave-cell/,
  );
  const corrections = css.split("/* 手機版比對修正 */")[1];
  assert.match(corrections, /\.login-help \{ margin-top:12px; \}/);
  const overrides = corrections.split("@media (max-width:639px)")[1];
  assert.match(overrides, /\.title-status \{ flex-basis:100%/);
  assert.match(overrides, /\.search \{ flex:1 1 auto; min-width:0/);
  assert.match(overrides, /\.primary \{ flex-basis:100%; min-height:48px; border-radius:14px/);
  assert.match(overrides, /\.worker-identity \{ height:auto; min-height:58px/);
  assert.match(overrides, /\.worker-text small \{ white-space:normal; overflow:visible; text-overflow:clip/);
  assert.match(overrides, /--ac-mobile-slot:104px/);
  assert.match(overrides, /\.slot-type small \{ white-space:nowrap; font-size:12px/);
  assert.match(overrides, /\.workers-table td:nth-child\(3\) \{ white-space:normal; overflow-wrap:anywhere/);
  assert.match(overrides, /\.types-table button \{ min-width:44px; min-height:44px/);
  const template = await readFile(new URL("../index.html", import.meta.url), "utf8");
  assert.match(template, /<staff-page/);
  assert.match(template, /<table class="types-table">/);
});

test("手機工時與班數分段保持完整，姓名欄與請假表頭保留足夠寬度", async () => {
  const { render } = await loadApp();
  const html = await render();
  assert.match(html, /<small title="([^"]+)"><!--\[-->/);
  assert.match(html, /class="worker-summary-part">\d+ 小時<\/span>/);
  assert.match(html, /class="worker-summary-part">\d+／\d+ 班<\/span>/);
  const css = await readFile(new URL("../app.css", import.meta.url), "utf8");
  const mobile = css.split("/* 手機版比對修正 */")[1].split("@media (max-width:639px)")[1];
  assert.match(mobile, /\.calendar \.worker-summary-part \{ white-space:nowrap; \}/);
  assert.match(mobile, /\.workers-table th:first-child \{ width:64px; \}/);
  assert.match(mobile, /\.slot-calendar \.leave-row th \{ padding-inline:8px!important;/);
});


test("載入失敗時四頁與兩種角色只呈現單一失敗卡，重試期間停用並於成功後恢復", async () => {
  for (const role of ["manager", "viewer"]) {
    const options = { failLoad: true };
    const { state: s, render } = await loadApp(role, false, options);
    for (const page of ["schedule", "workers", "types", "demand"]) {
      s.page.value = page;
      const html = await render();
      const main = html.split('<main id="main"')[1].split('</main>')[0];
      assert.match(main, /不代表資料已遺失/);
      assert.equal([...main.matchAll(/role="alert"/g)].length, 1);
      assert.doesNotMatch(main, /還沒有|<form|<fieldset|載入示範資料|人力不足|新增/);
      assert.doesNotMatch(html, /✓ 已儲存/);
    }
    let finish;
    globalThis.fetch = () => new Promise((resolve) => { finish = resolve; });
    const retry = s.loadWorkspace();
    assert.match(await render(), /disabled aria-busy="true">正在重新載入…/);
    finish({ ok: true, json: async () => ({ workspace: null, result: null }) });
    await retry;
    assert.equal(s.loaded.value, true);
    assert.equal(s.error.value, "");
    assert.match(await render(), /<fieldset/);
  }
});

test("離線初值與事件更新提示，恢復連線只在保存成功後顯示已儲存", async () => {
  const { state: s, render, listeners, calls } = await loadApp("manager", false, { online: false });
  assert.equal(s.saveStatus.value, "目前離線");
  // 沒有任何修改時不宣稱有未儲存內容。
  assert.match(await render(), /目前離線/);
  assert.doesNotMatch(await render(), /尚未儲存|請勿關閉/);
  s.workspace.value.workers[0].max = 4;
  assert.equal(s.saveStatus.value, "離線，尚未儲存");
  assert.match(await render(), /班表修改尚未儲存，恢復連線後會自動儲存/);
  await s.retrySave();
  assert.equal(calls.filter((c) => c.options?.method === "PUT").length, 0);
  let finish;
  globalThis.fetch = async (path) => path === "/api/auth/me" ? {ok:true,json:async()=>({})} : new Promise((resolve) => { finish = resolve; });
  const reconnect = listeners.online[0]();
  while (!finish) await new Promise(resolve => setImmediate(resolve));
  assert.equal(s.saveStatus.value, "儲存中…");
  assert.doesNotMatch(await render(), /目前離線/);
  finish({ ok: false, json: async () => ({}) });
  await reconnect;
  assert.equal(s.saveStatus.value, "儲存失敗，重試");
  globalThis.fetch = async () => ({ ok: true, json: async () => ({}) });
  await listeners.online[0]();
  assert.equal(s.saveStatus.value, "已儲存");
  listeners.offline[0]();
  assert.equal(s.saveStatus.value, "目前離線");
  assert.doesNotMatch(await render(), /✓ 已儲存/);
  const viewer = await loadApp("viewer", false, { online: false });
  assert.match(await viewer.render(), /目前離線｜顯示 .*\d{2}:\d{2} 的資料/);
  await viewer.listeners.online[0]();
  assert.doesNotMatch(await viewer.render(), /目前離線/);
});


test("404 頁沿用品牌、絕對資產路徑、外觀偏好與指定導覽文案", async () => {
  const html = await readFile(new URL("../404.html", import.meta.url), "utf8");
  const login = await readFile(new URL("../login.html", import.meta.url), "utf8");
  assert.ok(html.includes(login.match(/<p class="brand">.*<\/p>/)[0]));
  for (const asset of ["/tokens.css", "/app.css", "/theme.js"]) assert.ok(html.includes('"' + asset + '"'));
  for (const text of ["找不到這個頁面", "連結可能打錯，或頁面已經移除。可以回到本週班表，或從選單重新進入。", "回上一頁", "錯誤代碼 404"]) assert.ok(html.includes(text));
  assert.match(html, /href="\/">回到本週班表/);
  assert.match(html, /history.back\(\)/);
  const css = (await readFile(new URL("../app.css", import.meta.url), "utf8")).split("/* 不存在的頁面")[1];
  assert.match(css, /min-height:44px; min-width:44px/);
  assert.doesNotMatch(css, /#[0-9a-f]{3,8}\b|rgba?\(/i);
});


test("重新連線失敗不宣稱同步，保留頁面編輯；成功不覆蓋暫排", async () => {
  const {state:s, listeners, render} = await loadApp("manager", false, {online:false});
  s.manual.value = [{shift_id:"local",worker_id:"local"}];
  globalThis.fetch = async () => {throw Error("離線");};
  await listeners.online[0]();
  assert.equal(s.online.value,false);
  assert.match(s.connectionMessage.value,/尚未完成重新連線/);
  assert.equal(s.manual.value.length,1);
  globalThis.fetch = async () => ({ok:true,json:async()=>({})});
  await s.reconnect();
  assert.equal(s.online.value,true);
  assert.equal(s.manual.value.length,1);
  assert.match(await render(),/暫排與請假只留在本頁/);
});

test("重新連線拒絕過期登入且阻擋重複請求", async () => {
  const {state:s} = await loadApp();
  let finish, calls=0;
  globalThis.fetch = () => {calls++;return new Promise(resolve=>finish=resolve);};
  const first=s.reconnect();
  await s.reconnect();
  assert.equal(calls,1);
  finish({status:401,ok:false,json:async()=>({})});
  await first;
  assert.match(s.connectionMessage.value,/登入已過期/);
  assert.equal(s.reconnecting.value,false);
});


test("載入骨架保留版面並提供狀態語意，空班表不承諾缺少的服務", async () => {
  const html=await readFile(new URL('../index.html',import.meta.url),'utf8');
  const skeleton=html.split('<div id="initial-loading">')[1].split('<template id="staff-template">')[0].replace(/<\/div>\s*$/,'');
  // 兩段載入共用同一外框（側欄、頂列、內容），且程式載入失敗時有不靠腳本的重新載入。
  for (const part of [/class="shell"/,/class="sidebar"/,/<header/,/<main>/,/class="loading-timeout"[^]*href="">重新載入/]) assert.match(skeleton,part);
  const output=await renderToString(createSSRApp({template:skeleton}));
  assert.match(output,/role="status" aria-busy="true"/);
  assert.match(output,/aria-hidden="true"/);
  assert.match(output,/正在載入班表與工作資料/);
  for(const role of ['manager','viewer']) {
    const {state:s,render}=await loadApp(role);
    s.result.value=null;
    assert.ok(s.lastSync.value);
    const content=await render();
    if(role==='viewer') {
      assert.doesNotMatch(content,/複製上週班表/);
      assert.match(content,/class="button-link primary" href="#availability">填寫可上班時段/);
      assert.match(content,/先告訴店長你哪些時段可以上班/);
    } else {
      const empty=content.split('state-empty')[1];
      assert.match(empty,/class="primary"[^>]*>產生班表/);
      assert.match(empty,/disabled>複製上週班表/);
      assert.match(empty,/複製上週班表尚未開放/);
    }
  }
});

// 依路徑回應的假伺服器；auth 失敗次數與班表內容可調整。
function fakeServer(role, initial) {
  const server = {workspace: initial, result: null, authFailures: 0, puts: [], gets: 0};
  globalThis.fetch = async (path, options) => {
    if (path === "/api/auth/me") {
      if (server.authFailures-- > 0) throw Error("連不上");
      return {ok: true, json: async () => ({role, csrf: "test"})};
    }
    if (options?.method === "PUT") server.puts.push(JSON.parse(options.body));
    else server.gets++;
    return {ok: true, json: async () => ({workspace: structuredClone(server.workspace), result: server.result})};
  };
  return server;
}
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise(resolve => setImmediate(resolve)); };

test("網路恢復後第一個請求失敗，會自動重試並補存，不需手動操作", async (t) => {
  const {state: s, listeners} = await loadApp();
  t.mock.timers.enable({apis: ["setTimeout"]});
  const server = fakeServer("manager", JSON.parse(JSON.stringify(s.workspace.value)));
  listeners.offline[0]();
  s.workspace.value.workers[0].max = 4;
  server.authFailures = 1;
  await listeners.online[0]();
  assert.equal(s.online.value, false);
  assert.equal(server.puts.length, 0);
  t.mock.timers.tick(5000);
  await settle();
  assert.equal(s.online.value, true);
  assert.equal(server.puts.length, 1);
  assert.equal(server.puts[0].workspace.workers[0].max, 4);
  assert.equal(s.saveStatus.value, "已儲存");
});

test("重連途中再次收到 online 事件，結束後會再試一次", async () => {
  const {state: s, listeners} = await loadApp();
  let auth = 0, fail;
  globalThis.fetch = (path) => {
    if (path === "/api/auth/me" && ++auth === 1) return new Promise((_, reject) => { fail = reject; });
    return Promise.resolve({ok: true, json: async () => ({workspace: JSON.parse(JSON.stringify(s.workspace.value)), result: null})});
  };
  listeners.offline[0]();
  const first = listeners.online[0]();
  listeners.online[0]();
  fail(Error("連不上"));
  await first;
  assert.equal(auth, 2);
  assert.equal(s.online.value, true);
});

test("重連後沒有未儲存內容會重新讀取班表，成功提示不留離線說明", async () => {
  for (const role of ["viewer", "manager"]) {
    const {state: s, listeners, render} = await loadApp(role);
    const next = JSON.parse(JSON.stringify(s.workspace.value));
    next.workers[0].name = "更新後員工";
    const server = fakeServer(role, next);
    listeners.offline[0]();
    await listeners.online[0]();
    assert.equal(s.workspace.value.workers[0].name, "更新後員工");
    assert.equal(server.puts.length, 0);
    const html = await render();
    assert.match(html, /已重新連線/);
    assert.match(html, /班表有更新/);
    assert.doesNotMatch(html, /尚未儲存|尚未送出|請勿關閉|重新連線<\/button>|重新載入最新班表/);
    assert.match(html, />關閉<\/button>/);
    s.dismissConnection();
    assert.doesNotMatch(await render(), /connection-state/);
  }
});

test("有暫排或未送出草稿時不覆蓋，點名未送出內容並可手動重新載入", async () => {
  const {state: s, listeners, render} = await loadApp();
  const next = JSON.parse(JSON.stringify(s.workspace.value));
  next.workers[0].name = "更新後員工";
  const server = fakeServer("manager", next);
  s.manual.value = [{shift_id: "local", worker_id: "local"}];
  s.staffDirty.value = true;
  s.availabilityDirty.value = true;
  listeners.offline[0]();
  let html = await render();
  assert.match(html, /員工資料尚未送出，恢復連線後請按「儲存」/);
  assert.match(html, /報班尚未送出/);
  await listeners.online[0]();
  assert.notEqual(s.workspace.value.workers[0].name, "更新後員工");
  assert.equal(server.gets, 0);
  assert.equal(s.manual.value.length, 1);
  html = await render();
  assert.match(html, /員工資料尚未送出，請按「儲存」/);
  assert.match(html, /重新載入最新班表/);
  globalThis.confirm = () => false;
  await s.reloadLatest();
  assert.equal(s.manual.value.length, 1);
  globalThis.confirm = () => true;
  await s.reloadLatest();
  assert.equal(s.workspace.value.workers[0].name, "更新後員工");
  assert.equal(s.manual.value.length, 0);
  assert.equal(server.puts.length, 0);
});

test("重連按鈕以 aria-disabled 保留焦點，不使用停用屬性", async () => {
  const {state: s, render} = await loadApp("manager", false, {online: false});
  s.reconnecting.value = true;
  const button = (await render()).match(/<button class="connection-action"[^>]*>/)[0];
  assert.match(button, /aria-disabled="true"/);
  assert.doesNotMatch(button, / disabled/);
});

test("確認連線途中又斷線，較晚的回應不宣稱已重新連線", async () => {
  const {state: s, listeners} = await loadApp();
  let finish;
  globalThis.fetch = () => new Promise((resolve) => { finish = resolve; });
  const pending = s.reconnect();
  listeners.offline[0]();
  finish({ok: true, json: async () => ({})});
  await pending;
  assert.equal(s.online.value, false);
  assert.match(s.connectionMessage.value, /尚未完成重新連線/);
  listeners.offline[0](); // 停止每 5 秒的自動重試，避免計時器讓測試程序無法結束
});

// 讓「重新載入最新班表」停在等待伺服器回應，回傳放行函式。
async function pendingReload(role = "manager") {
  const app = await loadApp(role);
  const {state: s, listeners} = app;
  const next = JSON.parse(JSON.stringify(s.workspace.value));
  next.workers[0].name = "更新後員工";
  const server = fakeServer(role, next);
  s.manual.value = [{shift_id: "舊暫排", worker_id: "舊"}];
  listeners.offline[0]();
  await listeners.online[0]();
  assert.equal(s.canReload.value, true);
  const respond = globalThis.fetch;
  let release;
  const gate = new Promise((resolve) => { release = resolve; });
  globalThis.fetch = async (path, options) => {
    // 回應內容在送出當下就決定，之後才送達。
    const response = await respond(path, options);
    if (!options?.method) await gate;
    return response;
  };
  let asked = 0;
  globalThis.confirm = () => { asked++; return true; };
  const done = s.reloadLatest();
  await settle();
  assert.equal(asked, 1);
  return {...app, s, server, finish: async () => { release(); await done; }, asked: () => asked};
}

test("等待最新班表期間的新編輯不被覆蓋，並提示保留本頁", async () => {
  const {s, render, finish} = await pendingReload();
  s.workspace.value.workers[0].max = 3;
  await finish();
  assert.notEqual(s.workspace.value.workers[0].name, "更新後員工");
  assert.equal(s.workspace.value.workers[0].max, 3);
  assert.equal(s.reconnecting.value, false);
  const html = await render();
  assert.match(html, /讀取期間有新的修改，已保留本頁內容/);
  assert.match(html, /重新載入最新班表/);
});

test("等待期間編輯已自動儲存完成，較早的回應仍不可覆蓋", async () => {
  const {s, server, finish} = await pendingReload();
  s.workspace.value.workers[0].max = 3;
  assert.equal(await s.retrySave(), true);
  assert.equal(server.puts.length, 1);
  await finish();
  assert.equal(s.workspace.value.workers[0].max, 3);
  assert.notEqual(s.workspace.value.workers[0].name, "更新後員工");
});

test("等待期間新增的暫排、請假與表單都保留，再次載入要重新確認", async () => {
  for (const change of [
    (s) => s.manual.value.push({shift_id: "新暫排", worker_id: "新"}),
    (s) => { s.leaves.value = [{worker_id: "新", date: "2026-12-07", kind: "特休", status: "pending"}]; },
    (s) => { s.typeForm.value = {name: "新班別", start: "07:00", end: "15:00", color: "amber"}; },
  ]) {
    const {s, finish, asked} = await pendingReload();
    change(s);
    const local = JSON.stringify([s.manual.value, s.leaves.value, s.typeForm.value]);
    await finish();
    assert.equal(JSON.stringify([s.manual.value, s.leaves.value, s.typeForm.value]), local);
    assert.notEqual(s.workspace.value.workers[0].name, "更新後員工");
    // 先前的確認不沿用；再次確認後才會清除。
    globalThis.confirm = () => false;
    await s.reloadLatest();
    assert.equal(JSON.stringify([s.manual.value, s.leaves.value, s.typeForm.value]), local);
    let again = 0;
    globalThis.confirm = () => { again++; return true; };
    await s.reloadLatest();
    assert.equal(asked(), 1);
    assert.equal(again, 1);
    assert.equal(s.workspace.value.workers[0].name, "更新後員工");
    assert.equal(s.manual.value.length, 0);
    assert.equal(s.typeForm.value, null);
  }
});

test("等待期間沒有新的修改，確認後照常套用並清除暫排", async () => {
  const {s, finish} = await pendingReload();
  await finish();
  assert.equal(s.workspace.value.workers[0].name, "更新後員工");
  assert.equal(s.manual.value.length, 0);
  assert.match(s.connectionDetail.value, /班表有更新/);
});

test("自動重新讀取期間的編輯即使已儲存，也不被較早的回應覆蓋", async () => {
  const {state: s, listeners} = await loadApp();
  const next = JSON.parse(JSON.stringify(s.workspace.value));
  next.workers[0].name = "更新後員工";
  fakeServer("manager", next);
  const respond = globalThis.fetch;
  let release;
  const gate = new Promise((resolve) => { release = resolve; });
  globalThis.fetch = async (path, options) => {
    const response = await respond(path, options);
    if (path.startsWith("/api/workspace") && !options?.method) await gate;
    return response;
  };
  listeners.offline[0]();
  const pending = listeners.online[0]();
  await settle();
  s.workspace.value.workers[0].max = 3;
  assert.equal(await s.retrySave(), true);
  release();
  await pending;
  assert.equal(s.workspace.value.workers[0].max, 3);
  assert.notEqual(s.workspace.value.workers[0].name, "更新後員工");
});

test("重新載入前補存期間的新修改也不在確認範圍；讀取失敗時保留表單", async () => {
  const {state: s, listeners} = await loadApp();
  const next = JSON.parse(JSON.stringify(s.workspace.value));
  next.workers[0].name = "更新後員工";
  fakeServer("manager", next);
  s.manual.value = [{shift_id: "舊暫排", worker_id: "舊"}];
  listeners.offline[0]();
  await listeners.online[0]();
  const respond = globalThis.fetch;
  let release;
  const gate = new Promise((resolve) => { release = resolve; });
  globalThis.fetch = async (path, options) => {
    if (options?.method === "PUT") await gate;
    return respond(path, options);
  };
  s.workspace.value.workers[0].max = 3;
  const pending = s.reloadLatest();
  await settle();
  s.manual.value = [{shift_id: "新暫排", worker_id: "新"}];
  release();
  await pending;
  assert.equal(s.manual.value.length, 1);
  assert.notEqual(s.workspace.value.workers[0].name, "更新後員工");
  s.typeForm.value = {name: "填到一半", time: "", color: "amber"};
  globalThis.fetch = async () => { throw Error("離線"); };
  try { await s.reloadLatest(); } finally { globalThis.fetch = respond; }
  assert.equal(s.typeForm.value.name, "填到一半");
  assert.match(s.connectionDetail.value, /最新班表讀取失敗/);
});

test("伺服器資料沒有變更時，確認重新載入仍清除暫排；取消、失敗或期間又改暫排則保留", async () => {
  const {state: s, listeners, render} = await loadApp();
  const server = fakeServer("manager", JSON.parse(JSON.stringify(s.workspace.value)));
  server.result = JSON.parse(JSON.stringify(s.result.value));
  const respond = globalThis.fetch;
  s.manual.value = [{shift_id: "暫排", worker_id: "甲"}];
  listeners.offline[0]();
  await listeners.online[0]();
  assert.equal(s.canReload.value, true);

  globalThis.confirm = () => false;
  await s.reloadLatest();
  assert.equal(s.manual.value.length, 1);

  globalThis.confirm = () => true;
  globalThis.fetch = async () => { throw Error("離線"); };
  try { await s.reloadLatest(); } finally { globalThis.fetch = respond; }
  assert.equal(s.manual.value.length, 1);
  assert.equal(s.canReload.value, true);

  const pending = s.reloadLatest();
  s.manual.value.push({shift_id: "新暫排", worker_id: "乙"});
  await pending;
  assert.equal(s.manual.value.length, 2);
  assert.equal(s.canReload.value, true);

  await s.reloadLatest();
  assert.equal(s.manual.value.length, 0);
  assert.equal(s.canReload.value, false);
  assert.equal(server.puts.length, 0);
  assert.doesNotMatch(await render(), /暫排與請假只留在本頁/);
});

test("重新載入班表途中斷線又恢復，不論成功、失敗或保留本頁，結束後都會重新連線一次", async () => {
  for (const outcome of ["成功", "失敗", "保留本頁"]) {
    const {state: s, listeners} = await loadApp();
    const next = JSON.parse(JSON.stringify(s.workspace.value));
    next.workers[0].name = "更新後員工";
    const fake = fakeServer("manager", next);
    s.manual.value = [{shift_id: "暫排", worker_id: "甲"}];
    listeners.offline[0]();
    await listeners.online[0]();
    assert.equal(s.canReload.value, true, outcome);
    const respond = globalThis.fetch;
    let auth = 0, reads = 0, release;
    const gate = new Promise((resolve) => { release = resolve; });
    globalThis.fetch = async (path, options) => {
      if (path === "/api/auth/me") auth++;
      else if (!options?.method && ++reads === 1) {
        await gate;
        if (outcome === "失敗") throw Error("連線中斷");
      }
      return respond(path, options);
    };
    globalThis.confirm = () => true;
    const pending = s.reloadLatest();
    await settle();
    listeners.offline[0]();
    listeners.online[0]();
    listeners.online[0]();
    assert.equal(auth, 0, outcome);
    if (outcome === "保留本頁") s.manual.value.push({shift_id: "新暫排", worker_id: "乙"});
    release();
    await pending;
    await settle();
    assert.equal(s.online.value, true, outcome);
    assert.equal(s.reconnecting.value, false, outcome);
    assert.equal(auth, 1, `${outcome}：排隊的恢復事件只處理一次`);
    assert.equal(s.manual.value.length, {成功: 0, 失敗: 1, 保留本頁: 2}[outcome], outcome);
    // 恢復後的修改可以照常自動儲存。
    s.workspace.value.workers[0].max = 3;
    assert.equal(await s.retrySave(), true, outcome);
    assert.equal(s.saveStatus.value, "已儲存", outcome);
    assert.ok(fake.puts.some((put) => put.workspace.workers[0].max === 3), outcome);
  }
});

test("重新載入途中恢復後又斷線，不在離線時重試；取消確認時恢復事件照常處理", async () => {
  const {state: s, listeners} = await loadApp();
  fakeServer("manager", JSON.parse(JSON.stringify(s.workspace.value)));
  s.manual.value = [{shift_id: "暫排", worker_id: "甲"}];
  listeners.offline[0]();
  await listeners.online[0]();
  const respond = globalThis.fetch;
  let auth = 0, release;
  const gate = new Promise((resolve) => { release = resolve; });
  globalThis.fetch = async (path, options) => {
    if (path === "/api/auth/me") auth++;
    else await gate;
    return respond(path, options);
  };
  globalThis.confirm = () => false;
  await s.reloadLatest();
  assert.equal(auth, 0);
  listeners.offline[0]();
  await listeners.online[0]();
  assert.equal(auth, 1);
  assert.equal(s.online.value, true);

  globalThis.confirm = () => true;
  const pending = s.reloadLatest();
  await settle();
  listeners.offline[0]();
  listeners.online[0]();
  listeners.offline[0]();
  release();
  await pending;
  assert.equal(auth, 1);
  assert.equal(s.online.value, false);
  await listeners.online[0]();
  assert.equal(auth, 2);
  assert.equal(s.online.value, true);
});
