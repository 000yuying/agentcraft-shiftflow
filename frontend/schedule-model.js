// 工作資料與 API 轉換保持純函式，不依賴 Vue 或瀏覽器。
export const weekdays = ["一", "二", "三", "四", "五", "六", "日"];
// 色票沿用舊資料值；樣式名稱只由這份白名單產生。
export const shiftColors = [
  { value: "early", label: "藍色" },
  { value: "mid", label: "綠色" },
  { value: "late", label: "紫色" },
  { value: "amber", label: "琥珀色" },
  { value: "rose", label: "玫瑰色" },
];
// 未知顏色僅在顯示時退回藍色，輸入驗證仍拒絕未知值。
export function shiftColor(value) {
  return `shift-${
    shiftColors.find((c) => c.value === value)?.value || "early"
  }`;
}
// 依班別名稱對應顏色，不依名稱含義或排列順序推斷。
export function colorForType(types, name) {
  return shiftColor(types.find((t) => t.name === name)?.color);
}
// 展開連續七天的日期。
export function dates(start) {
  const day = new Date(`${start}T00:00:00Z`);
  return Array.from({ length: 7 }, (_, i) =>
    new Date(day.getTime() + i * 86400000).toISOString().slice(0, 10),
  );
}
// 建立空白工作資料。
export function emptyWorkspace() {
  return { start: "2026-12-07", workers: [], types: [], demand: {} };
}
// 建立不含真實個資的示範週資料。
export function demoWorkspace() {
  const w = emptyWorkspace();
  w.types = [
    { name: "早班", time: "07:00–15:00", color: "amber" },
    { name: "中班", time: "15:00–23:00", color: "mid" },
    { name: "晚班", time: "23:00–07:00", color: "late" },
  ];
  w.workers = [
    "林沐晴",
    "陳星禾",
    "黃以安",
    "張予晨",
    "李書澄",
    "王若竹",
    "吳映彤",
    "劉景川",
    "蔡知夏",
    "楊沛然",
    "許念秋",
    "鄭宇森",
  ].map((name) => ({
    name,
    max: 5,
    types: w.types.map((t) => t.name),
    days: [0, 1, 2, 3, 4, 5, 6],
  }));
  for (const day of dates(w.start))
    for (const t of w.types) w.demand[`${day}_${t.name}`] = 2;
  return w;
}
// 檢查非負整數是否落在允許範圍。
const integer = (v, max) => Number.isInteger(v) && v >= 0 && v <= max;
// 檢查工作資料的欄位與範圍。
export function validate(w) {
  const errors = [];
  if (
    !/^\d{4}-\d{2}-\d{2}$/.test(w.start) ||
    Number.isNaN(Date.parse(w.start)) ||
    new Date(w.start).toISOString().slice(0, 10) !== w.start
  )
    errors.push("請選擇有效的週起始日期。");
  if (w.workers.length < 1 || w.workers.length > 100)
    errors.push("請建立 1～100 位員工。");
  if (w.types.length < 1 || w.types.length > 14)
    errors.push("請建立 1～14 種班別。");
  for (const [items, label, limit] of [
    [w.workers, "員工", 80],
    [w.types, "班別", 69],
  ]) {
    const names = items.map((x) => x.name.trim());
    if (
      names.some((n) => !n || n.length > limit) ||
      new Set(items.map(x => label === "員工" ? (x.code ?? x.name.trim()) : x.name.trim())).size !== names.length
    )
      errors.push(`${label}姓名或名稱不可空白、重複或過長。`);
  }
  for (const t of w.types)
    if (!t.time.trim() || !shiftColors.some((c) => c.value === t.color))
      errors.push("班別時段與色彩必須填寫。");
  for (const p of w.workers)
    if (
      !integer(p.max, 100) ||
      !p.days.every((d) => integer(d, 6)) ||
      !p.types.every((n) => w.types.some((t) => t.name === n))
    )
      errors.push("員工上限須為 0～100 的整數，可用班別與星期須有效。");
  if (Object.values(w.demand).some((n) => !integer(n, 100)))
    errors.push("需求人數須為 0～100 的整數。");
  return [...new Set(errors)];
}
// 將工作資料轉成既有求解契約。
export function toPayload(w) {
  const errors = validate(w);
  if (errors.length) throw Error(errors.join(" "));
  const shifts = dates(w.start).flatMap((date) =>
    w.types.map((t) => ({
      id: `${date}_${t.name.trim()}`,
      date,
      demand: w.demand[`${date}_${t.name}`] ?? 0,
    })),
  );
  return {
    shifts,
    workers: w.workers.map((p) => ({
      id: p.code ?? p.name.trim(),
      max_shifts: Math.min(p.max, shifts.length),
      available: shifts
        .filter(
          (s) =>
            p.types.includes(s.id.slice(11)) &&
            p.days.includes((new Date(s.date).getUTCDay() + 6) % 7),
        )
        .map((s) => s.id),
    })),
  };
}
// 從保存契約重建可顯示的工作資料。
export function fromPayload(p) {
  const w = emptyWorkspace();
  w.start =
    [...p.shifts].sort((a, b) => a.date.localeCompare(b.date))[0]?.date ||
    w.start;
  w.types = [
    ...new Set(
      p.shifts.map((s) =>
        s.id.startsWith(`${s.date}_`) ? s.id.slice(11) : s.id,
      ),
    ),
  ].map((name, i) => ({
    name,
    time: "未提供時段",
    color: ["early", "mid", "late"][i % 3],
  }));
  w.workers = p.workers.map((p) => ({
    name: p.id,
    max: p.max_shifts,
    types: [...new Set(p.available.map((id) => id.slice(11)))],
    days: [
      ...new Set(
        p.available.map(
          (id) => (new Date(id.slice(0, 10)).getUTCDay() + 6) % 7,
        ),
      ),
    ],
  }));
  w.demand = Object.fromEntries(p.shifts.map((s) => [s.id, s.demand]));
  return w;
}
// 顯示身分與求解識別分離，姓名僅供顯示。
// 建立以識別碼比對的員工顯示資訊。
export function workerIdentities(workers) {
  return workers.map((w) => {
    const name = w.name.trim();
    return {
      id: w.code ?? name,
      name,
      code: w.code ?? null,
      role: w.role ?? null,
      dup: workers.filter((p) => p.name.trim() === name).length > 1,
      initial: Array.from(name)[1] ?? Array.from(name)[0] ?? "",
    };
  });
}
// 解析班別時段並計算跨日小時數。
export function shiftHours(time) {
  const m = /^\s*(\d{2}):(\d{2})\s*[–-]\s*(\d{2}):(\d{2})\s*$/.exec(time);
  if (!m) return null;
  const [h, min, eh, em] = m.slice(1).map(Number);
  if (h > 23 || eh > 23 || min > 59 || em > 59) return null;
  const delta = eh * 60 + em - h * 60 - min;
  return (delta < 0 ? delta + 1440 : delta) / 60;
}
// 合併可行求解結果與頁面內暫排。
export function effectiveAssignments(payload, result, manual = []) {
  const base = result?.status === "feasible" ? result.assignments : [];
  return payload.shifts.flatMap((s) => {
    const worker_ids = [
      ...new Set([
        ...base.filter((a) => a.shift_id === s.id).flatMap((a) => a.worker_ids),
        ...manual.filter((a) => a.shift_id === s.id).map((a) => a.worker_id),
      ]),
    ].filter((id) => payload.workers.some((w) => w.id === id));
    return worker_ids.length
      ? [
          {
            shift_id: s.id,
            date: s.date,
            worker_ids,
            manual_ids: manual
              .filter((a) => a.shift_id === s.id)
              .map((a) => a.worker_id),
          },
        ]
      : [];
  });
}
// 將舊結果物件或指派陣列轉為指派清單。
const assignmentsOf = (result) =>
  Array.isArray(result)
    ? result
    : result?.status === "feasible"
    ? result.assignments
    : [];
// 依實際指派統計足額班次與人次。
export function coverage(payload, assignments) {
  const slotsDemand = payload.shifts.reduce((n, s) => n + s.demand, 0);
  const slotsAssigned = assignments.reduce(
    (n, a) => n + a.worker_ids.length,
    0,
  );
  const required = payload.shifts.filter((s) => s.demand > 0);
  const covered = required.filter(
    (s) =>
      assignments
        .filter((a) => a.shift_id === s.id)
        .reduce((n, a) => n + a.worker_ids.length, 0) >= s.demand,
  ).length;
  return {
    covered,
    total: required.length,
    percent: required.length
      ? Math.round((covered / required.length) * 100)
      : null,
    slotsAssigned,
    slotsDemand,
  };
}
// 列出實際指派仍不足的班次。
export function shortShifts(payload, assignments) {
  return dailyStaffing(payload, assignments)
    .filter((s) => s.short)
    .map((s) => ({
      id: s.id,
      date: s.date,
      name: s.name,
      demand: s.demand,
      assigned: s.assigned,
      missing: s.demand - s.assigned,
    }))
    .sort((a, b) => a.date.localeCompare(b.date));
}
// 篩選未請假且符合排班限制的補人人選。
export function candidates(payload, assignments, shiftId, leaves = []) {
  const shift = payload.shifts.find((s) => s.id === shiftId);
  if (!shift) return [];
  return payload.workers
    .map((w) => ({
      id: w.id,
      assigned: assignments.filter((a) => a.worker_ids.includes(w.id)).length,
      max: w.max_shifts,
    }))
    .filter(
      (w) =>
        !leaves.some((l) => l.date === shift.date && l.worker_id === w.id) &&
        payload.workers
          .find((p) => p.id === w.id)
          .available.includes(shiftId) &&
        w.max > 0 &&
        w.assigned < w.max &&
        !assignments.some(
          (a) => a.date === shift.date && a.worker_ids.includes(w.id),
        ),
    )
    .sort(
      (a, b) =>
        a.assigned - b.assigned ||
        (payload.workers.find((w) => w.id === a.id).name ?? a.id).localeCompare(
          payload.workers.find((w) => w.id === b.id).name ?? b.id,
          "zh-Hant",
        ),
    )
    .map((w, i) => ({
      ...w,
      remaining: w.max - w.assigned - 1,
      ...(i === 0 ? { best: true } : {}),
    }));
}
// 同時接受舊結果物件與已合併的指派陣列。
export function calendar(payload, result) {
  const assignments = assignmentsOf(result);
  return payload.workers.map((p) => ({
    id: p.id,
    name: p.id,
    cells: (payload.shifts.length ? dates(payload.shifts[0].date) : []).map(
      (date) =>
        assignments
          .filter((a) => a.date === date && a.worker_ids.includes(p.id))
          .map((a) => ({
            id: a.shift_id,
            name: a.shift_id.startsWith(`${date}_`)
              ? a.shift_id.slice(11)
              : a.shift_id,
          })),
    ),
  }));
}
// 列出單班可用人數不足的可能原因。
export function diagnostics(payload, result) {
  if (result?.status === "feasible") return [];
  return payload.shifts.flatMap((s) => {
    const available = payload.workers.filter(
      (p) => p.max_shifts > 0 && p.available.includes(s.id),
    ).length;
    return available < s.demand
      ? [{ ...s, available, missing: s.demand - available }]
      : [];
  });
}
// 彙整人次、需求及可行結果。
export function summary(payload, result) {
  const a = assignmentsOf(result),
    c = coverage(payload, a);
  return {
    assigned: c.slotsAssigned,
    coverage: c.percent ?? 0,
    unfilled: Array.isArray(result)
      ? shortShifts(payload, a).length
      : result?.status === "feasible"
      ? 0
      : diagnostics(payload, result).length,
    workers: payload.workers.length,
    demand: c.slotsDemand,
  };
}

// 計算每日各班的已排人數、需求及缺額。
export function dailyStaffing(payload, result) {
  return payload.shifts.map((shift) => {
    const assigned = assignmentsOf(result)
      .filter((a) => a.shift_id === shift.id)
      .reduce((n, a) => n + a.worker_ids.length, 0);
    return {
      ...shift,
      name: shift.id.slice(11),
      assigned,
      short: assigned < shift.demand,
    };
  });
}
// 計算每位員工本週班數，並依班數由多到少排列。
export function workloads(payload, result) {
  return payload.workers
    .map((worker) => {
      const assigned = assignmentsOf(result).filter((a) =>
        a.worker_ids.includes(worker.id),
      ).length;
      return {
        name: worker.id,
        assigned,
        max: worker.max_shifts,
        full: assigned >= worker.max_shifts,
      };
    })
    .sort(
      (a, b) =>
        b.assigned - a.assigned || a.name.localeCompare(b.name, "zh-Hant"),
    );
}

// 找出建立班表前的下一步；空工作區也可先保存。
export function workspaceStep(w) {
  if (!w.workers.length)
    return { page: "workers", text: "還沒有員工", action: "新增第一位員工" };
  if (!w.types.length)
    return { page: "types", text: "還沒有班別", action: "新增第一個班別" };
  if (!Object.values(w.demand).some((n) => n > 0))
    return { page: "demand", text: "還沒有填寫人力需求", action: "填寫需求" };
  return null;
}

// 僅伺服器未建立工作區時提供舊資料匯入選項。
export function legacyWorkspace(server, raw) {
  if (server !== null || !raw) return null;
  try {
    const value = JSON.parse(raw);
    toPayload(value);
    return value;
  } catch {
    return null;
  }
}

// 合併連續修改並依序寫入，失敗保留最新快照供手動重試。
export function createAutosave(send, changed, delay = 800) {
  let version = 0,
    saved = 0,
    latest,
    timer,
    running;
  const dirty = () => saved !== version;
  async function flush() {
    clearTimeout(timer);
    if (running) {
      await running;
      return dirty() ? flush() : true;
    }
    if (!dirty()) return true;
    const current = version,
      snapshot = latest;
    changed("儲存中…");
    running = (async () => {
      try {
        await send(snapshot);
        saved = current;
        return true;
      } catch {
        changed("儲存失敗，重試");
        return false;
      }
    })();
    const ok = await running;
    running = null;
    if (ok && dirty()) return flush();
    if (ok) changed("已儲存");
    return ok;
  }
  return {
    dirty,
    flush,
    mark(value) {
      latest = JSON.parse(JSON.stringify(value));
      version++;
      clearTimeout(timer);
      changed("儲存中…");
      timer = setTimeout(flush, delay);
    },
  };
}

// leaves: [{ worker_id: "E-007", date: "2026-12-11", kind: "特休", status: "approved" }]
// kind 為特休／事假／病假／其他，status 為 approved（已核准）或 pending（待審）。
// 取得指定日期的請假清單。
export function leavesOn(leaves, date) {
  return leaves.filter((l) => l.date === date);
}
// 從指派移除已核准請假者並記錄原因。
export function applyLeaves(payload, assignments, leaves) {
  const removed = [];
  const updated = assignments.map((a) => ({
    ...a,
    worker_ids: a.worker_ids.filter((id) => {
      const leave = leaves.find(
        (l) =>
          l.worker_id === id && l.date === a.date && l.status === "approved",
      );
      if (leave)
        removed.push({ shift_id: a.shift_id, worker_id: id, kind: leave.kind });
      return !leave;
    }),
  }));
  return { assignments: updated, removed };
}
// 組合班別與日期的多人時段班表。
export function slotGrid(payload, assignments, identities) {
  const types = [...new Set(payload.shifts.map((s) => s.id.slice(11)))];
  return types.map((type) => ({
    type,
    cells: payload.shifts
      .filter((s) => s.id.slice(11) === type)
      .map((s) => {
        const matching = assignments.filter((a) => a.shift_id === s.id);
        const ids = [...new Set(matching.flatMap((a) => a.worker_ids))];
        return {
          shiftId: s.id,
          date: s.date,
          demand: s.demand,
          assigned: ids.length,
          missing: Math.max(0, s.demand - ids.length),
          workers: ids.map((id) => ({
            ...identities.find((w) => w.id === id),
            id,
            manual: matching.some((a) => a.manual_ids?.includes(id)),
          })),
        };
      }),
  }));
}
