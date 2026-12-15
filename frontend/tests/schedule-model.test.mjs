import { test } from "node:test";
import assert from "node:assert/strict";
import {
  demoWorkspace,
  toPayload,
  calendar,
  summary,
  diagnostics,
  validate,
  fromPayload,
} from "../schedule-model.js";
test("示範工作資料與自我描述的識別", () => {
  const w = demoWorkspace(),
    p = toPayload(w);
  assert.equal(w.workers.length, 12);
  assert.equal(w.types.length, 3);
  assert.equal(p.shifts.length, 21);
  assert.equal(p.shifts[0].id, "2026-12-07_早班");
  assert.equal(p.workers[0].id, w.workers[0].name);
  assert.equal(p.workers[0].available.length, 21);
  w.workers[0].types = ["早班"];
  w.workers[0].days = [0];
  w.workers[0].max = 100;
  const worker = toPayload(w).workers[0];
  assert.deepEqual(worker.available, ["2026-12-07_早班"]);
  assert.equal(worker.max_shifts, 21);
  assert.equal(fromPayload(p).workers.length, 12);
});
test("結果轉換、摘要與可行覆蓋率", () => {
  const p = toPayload(demoWorkspace());
  const result = {
    status: "feasible",
    assignments: p.shifts.map((s) => ({
      shift_id: s.id,
      date: s.date,
      worker_ids: [p.workers[0].id, p.workers[1].id],
    })),
  };
  assert.equal(calendar(p, result)[0].cells[0][0].name, "早班");
  assert.deepEqual(summary(p, result), {
    assigned: 42,
    coverage: 100,
    unfilled: 0,
    workers: 12,
    demand: 42,
  });
  assert.deepEqual(diagnostics(p, result), []);
  assert.equal(
    calendar(p, { status: "infeasible", assignments: result.assignments })[0]
      .cells[0].length,
    0,
  );
});
test("不可行診斷僅列出單班人數不足", () => {
  const p = toPayload(demoWorkspace());
  p.shifts[0].demand = 13;
  const r = { status: "infeasible", assignments: [] };
  assert.equal(diagnostics(p, r)[0].missing, 1);
  assert.equal(summary(p, r).assigned, 0);
  assert.equal(summary(p, r).coverage, 0);
  assert.equal(summary(p, r).unfilled, 1);
});
test("拒絕重複、負數、空白與非法日期", () => {
  for (const change of [
    (w) => (w.workers[1].name = w.workers[0].name),
    (w) => (w.workers[0].name = " "),
    (w) => (w.workers[0].max = -1),
    (w) => (w.demand["2026-12-07_早班"] = -1),
    (w) => (w.types[0].name = ""),
    (w) => (w.start = "2026-02-30"),
  ]) {
    const w = demoWorkspace();
    change(w);
    assert.ok(validate(w).length);
    assert.throws(() => toPayload(w));
  }
});

// 以少量明確指派核對每日缺額與工作量排序。
test("每日人力與本週工作量包含上限及文字狀態所需資訊", async () => {
  const { dailyStaffing, workloads } = await import("../schedule-model.js");
  const p = toPayload(demoWorkspace());
  p.workers[1].max_shifts = 1;
  const r = {
    status: "feasible",
    assignments: [
      {
        shift_id: p.shifts[0].id,
        date: p.shifts[0].date,
        worker_ids: [p.workers[1].id],
      },
      {
        shift_id: p.shifts[3].id,
        date: p.shifts[3].date,
        worker_ids: [p.workers[1].id, p.workers[0].id],
      },
    ],
  };
  assert.equal(dailyStaffing(p, r)[0].assigned, 1);
  assert.equal(dailyStaffing(p, r)[0].short, true);
  assert.equal(dailyStaffing(p, r)[3].short, false);
  const sorted = workloads(p, r);
  assert.deepEqual(sorted[0], {
    name: p.workers[1].id,
    assigned: 2,
    max: 1,
    full: true,
  });
  assert.equal(sorted[1].assigned, 1);
  assert.equal(
    workloads(p, null).every((w) => w.assigned === 0),
    true,
  );
  assert.equal(
    dailyStaffing(p, { status: "infeasible", assignments: r.assignments })[0]
      .assigned,
    0,
  );
});

test("五種顏色、舊值與自訂班名維持一致對應", async () => {
  const { shiftColors, shiftColor, colorForType } = await import("../schedule-model.js");
  const w = demoWorkspace();
  assert.deepEqual(shiftColors.slice(0, 3).map((c) => c.value), ["early", "mid", "late"]);
  for (const { value } of shiftColors) {
    w.types[0].color = value;
    assert.deepEqual(validate(w), []);
    assert.equal(shiftColor(value), `shift-${value}`);
    assert.equal(colorForType(w.types, "早班"), `shift-${value}`);
    assert.equal(JSON.parse(JSON.stringify(w)).types[0].color, value);
  }
  assert.equal(colorForType([{ name: "支援", color: "late" }], "支援"), "shift-late");
  w.types[0].color = "unknown";
  assert.ok(validate(w).length);
  assert.throws(() => toPayload(w));
  assert.equal(shiftColor("unknown"), "shift-early");
  assert.equal(colorForType([], "不存在"), "shift-early");
});

test("深淺色五種班別文字與底色均達 WCAG AA", async () => {
  const { readFile } = await import("node:fs/promises");
  const css = await readFile(new URL("../tokens.css", import.meta.url), "utf8");
  const themes = { light: {}, dark: {} };
  for (const block of css.matchAll(/:root([^{}]*)\{([^}]+)\}/g)) {
    for (const token of block[2].matchAll(/(--[\w-]+):\s*(#[\da-f]{6});/gi)) {
      if (!block[1].includes("dark")) themes.light[token[1]] = token[2];
      else themes.dark[token[1]] = token[2];
    }
  }
  const luminance = (hex) => {
    const rgb = hex.slice(1).match(/../g).map((v) => {
      const n = parseInt(v, 16) / 255;
      return n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4;
    });
    return rgb[0] * 0.2126 + rgb[1] * 0.7152 + rgb[2] * 0.0722;
  };
  for (const [theme, overrides] of Object.entries(themes)) {
    const tokens = { ...themes.light, ...overrides };
    for (const [name, ink] of [
      ["early", "early"],
      ["mid", "mid"],
      ["late", "late"],
      ["amber", "amber"],
      ["rose", "rose"],
    ]) {
      const values = [tokens[`--ac-${name}-bg`], tokens[`--ac-${ink}`]].map(luminance).sort((a, b) => b - a);
      const ratio = (values[0] + 0.05) / (values[1] + 0.05);
      assert.ok(ratio >= 4.5, `${theme} ${name}: ${ratio.toFixed(2)}:1`);
    }
  }
});
