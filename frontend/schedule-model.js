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
    { name: "早班", time: "07:00–15:00", color: "early" },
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
      new Set(names).size !== names.length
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
      id: p.name.trim(),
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
// 將可行結果轉成員工日期格。
export function calendar(payload, result) {
  return payload.workers.map((p) => ({
    name: p.id,
    cells: dates(payload.shifts[0].date).map((date) =>
      result?.status === "feasible"
        ? result.assignments
            .filter((a) => a.date === date && a.worker_ids.includes(p.id))
            .map((a) => ({
              id: a.shift_id,
              name: a.shift_id.startsWith(`${date}_`)
                ? a.shift_id.slice(11)
                : a.shift_id,
            }))
        : [],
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
  const assigned =
    result?.status === "feasible"
      ? result.assignments.reduce((n, a) => n + a.worker_ids.length, 0)
      : 0;
  const demand = payload.shifts.reduce((n, s) => n + s.demand, 0);
  return {
    assigned,
    coverage: result?.status === "feasible" ? 100 : 0,
    unfilled:
      result?.status === "feasible" ? 0 : diagnostics(payload, result).length,
    workers: payload.workers.length,
    demand,
  };
}

// 計算每日各班的已排人數、需求及缺額。
export function dailyStaffing(payload, result) {
  return payload.shifts.map((shift) => {
    const assigned =
      result?.status === "feasible"
        ? result.assignments
            .filter((a) => a.shift_id === shift.id)
            .reduce((n, a) => n + a.worker_ids.length, 0)
        : 0;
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
      const assigned =
        result?.status === "feasible"
          ? result.assignments.filter((a) => a.worker_ids.includes(worker.id))
              .length
          : 0;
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
