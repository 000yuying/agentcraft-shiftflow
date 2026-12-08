import { createApp, ref, computed, watch, nextTick } from "/vue.js";
import {
  shiftColors,
  shiftColor,
  colorForType,
  emptyWorkspace,
  demoWorkspace,
  dates,
  weekdays,
  toPayload,
  fromPayload,
  calendar,
  summary,
  diagnostics,
  dailyStaffing,
  workloads,
} from "/schedule-model.js";
import { toggleTheme } from "/theme.js";
const identityResponse = await fetch("/api/auth/me");
if (!identityResponse.ok) location.replace("/login");
const identity = identityResponse.ok ? await identityResponse.json() : {};
// 傳送帶有工作階段驗證的請求並處理錯誤。
async function api(path, body) {
  const response = await fetch(
    path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": identity.csrf,
          },
          body: JSON.stringify(body),
          signal: AbortSignal.timeout(10000),
        },
  );
  if (response.status === 401) location.replace("/login");
  const value = await response.json();
  if (!response.ok) throw Error(value.error || "操作失敗，請稍後再試。");
  return value;
}
const workspaceApp = {
  template: document.querySelector("#app").innerHTML,
  // 建立工作台狀態、衍生資料與操作。
  async setup() {
    const manager = identity.role === "manager",
      workspace = ref(emptyWorkspace()),
      result = ref(null),
      error = ref(""),
      notice = ref(""),
      busy = ref(false),
      slow = ref(false),
      menu = ref(false);
    const pages = {
      dashboard: "儀表板",
      schedule: "週班表",
      workers: "員工",
      types: "班別",
      demand: "需求",
    };
    const search = ref("");
    const dark = ref(document.documentElement.dataset.theme === "dark");
    // 系統外觀變動後同步切換鈕的無障礙狀態。
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
      dark.value = document.documentElement.dataset.theme === "dark";
    });
    // 切換外觀並更新按鈕狀態。
    function changeTheme() {
      toggleTheme();
      dark.value = document.documentElement.dataset.theme === "dark";
    }
    const drawer = ref(null),
      menuButton = ref(null);
    // 關閉抽屜並還原焦點。
    function closeMenu() {
      menu.value = false;
      menuButton.value?.focus();
    }
    // 開啟抽屜並移入導覽焦點。
    async function openMenu() {
      menu.value = true;
      await nextTick();
      drawer.value?.querySelector("a")?.focus();
    }
    addEventListener("keydown", (event) => {
      if (!menu.value) return;
      if (event.key === "Escape") closeMenu();
      if (event.key === "Tab") {
        const nodes = [...drawer.value.querySelectorAll("a,button")];
        const first = nodes[0],
          last = nodes.at(-1);
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first.focus();
        }
      }
    });
    const page = ref("schedule");
    // 依網址切換頁面並收起抽屜。
    function route() {
      page.value = Object.hasOwn(pages, location.hash.slice(1))
        ? location.hash.slice(1)
        : "schedule";
      if (menu.value) closeMenu();
    }
    route();
    addEventListener("hashchange", route);
    let solvedPayload = null;
    watch(
      workspace,
      () => {
        result.value = null;
        solvedPayload = null;
        notice.value = "";
      },
      { deep: true, flush: "sync" },
    );
    const days = computed(() => {
      try {
        return dates(workspace.value.start);
      } catch {
        return [];
      }
    });
    const payload = computed(() => {
      try {
        return toPayload(workspace.value);
      } catch {
        return {
          shifts: [],
          workers: workspace.value.workers.map((w) => ({
            id: w.name,
            max_shifts: 0,
            available: [],
          })),
        };
      }
    });
    const workload = computed(() => workloads(payload.value, result.value));
    const staffing = computed(() => dailyStaffing(payload.value, result.value));
    const filteredWorkers = computed(() =>
      workspace.value.workers
        .map((p, i) => ({ ...p, index: i }))
        .filter((p) => p.name.includes(search.value.trim())),
    );
    const rows = computed(() =>
      payload.value.shifts.length
        ? calendar(payload.value, result.value)
            .filter((row) => row.name.includes(search.value.trim()))
            .map((row) => ({
              ...row,
              ...workload.value.find((w) => w.name === row.name),
            }))
        : [],
    );
    const stats = computed(() => summary(payload.value, result.value));
    const missing = computed(() => diagnostics(payload.value, result.value));
    const title = computed(() =>
      page.value === "schedule"
        ? `${days.value[0]?.slice(5).replace("-", "/")}－${days.value[6]
            ?.slice(5)
            .replace("-", "/")} 週班表`
        : pages[page.value],
    );
    // 載入合成示範資料。
    function demo() {
      workspace.value = demoWorkspace();
      error.value = "";
      notice.value = "示範資料已載入，請產生班表。";
    }
    // 驗證需求並產生可行班表。
    async function solve() {
      if (busy.value) return;
      error.value = "";
      notice.value = "";
      result.value = null;
      solvedPayload = null;
      busy.value = true;
      const timer = setTimeout(() => (slow.value = true), 300);
      try {
        const p = toPayload(workspace.value);
        result.value = await api("/api/schedules/solve", p);
        solvedPayload = p;
        if (result.value.status !== "feasible")
          error.value = result.value.message;
        else notice.value = "班表已產生，需求已完整滿足。";
      } catch (e) {
        error.value = e.message || "連線失敗，請稍後再試。";
      } finally {
        clearTimeout(timer);
        slow.value = false;
        busy.value = false;
      }
    }
    // 保存目前可行結果與工作資料。
    async function save() {
      if (result.value?.status !== "feasible" || !solvedPayload) return;
      try {
        const snapshot = JSON.stringify(workspace.value);
        const savingPayload = solvedPayload;
        await api("/api/schedules/save", savingPayload);
        localStorage.setItem("shiftflow-workspace-v2", snapshot);
        notice.value =
          solvedPayload === savingPayload
            ? "班表與工作資料已保存。"
            : "先前的可行班表已保存；目前修改仍須重新求解。";
      } catch (e) {
        error.value = e.message || "無法保存，請確認瀏覽器儲存空間。";
      }
    }
    // 還原本機資料並重新求解。
    async function restore() {
      try {
        const raw = localStorage.getItem("shiftflow-workspace-v2");
        if (!raw) throw Error("找不到已保存的工作資料。");
        const data = JSON.parse(raw);
        toPayload(data);
        workspace.value = data;
        await solve();
      } catch (e) {
        error.value = e.message;
      }
    }
    // 撤銷工作階段並回到登入頁。
    async function logout() {
      try {
        await api("/api/auth/logout", {});
        location.replace("/login");
      } catch (e) {
        error.value = e.message;
      }
    }
    const workerForm = ref(null),
      typeForm = ref(null),
      workerEditIndex = ref(-1),
      typeEditIndex = ref(-1);
    // 準備新增或編輯員工表單。
    function editWorker(index = -1) {
      workerEditIndex.value = index;
      workerForm.value =
        index < 0
          ? {
              name: "",
              max: 5,
              types: workspace.value.types.map((t) => t.name),
              days: [0, 1, 2, 3, 4, 5, 6],
            }
          : JSON.parse(JSON.stringify(workspace.value.workers[index]));
    }
    // 驗證並儲存員工資料。
    function submitWorker() {
      const p = workerForm.value;
      if (
        !p.name.trim() ||
        p.name.trim().length > 80 ||
        workspace.value.workers.some(
          (w, i) =>
            i !== workerEditIndex.value && w.name.trim() === p.name.trim(),
        ) ||
        !Number.isInteger(p.max) ||
        p.max < 0 ||
        p.max > 100
      ) {
        error.value = "姓名須唯一且為 1～80 字，班數上限須為 0～100 整數。";
        return;
      }
      p.name = p.name.trim();
      if (workerEditIndex.value < 0) workspace.value.workers.push(p);
      else workspace.value.workers[workerEditIndex.value] = p;
      workerForm.value = null;
      error.value = "";
    }
    // 準備新增或編輯班別表單。
    function editType(index = -1) {
      typeEditIndex.value = index;
      typeForm.value =
        index < 0
          ? { name: "", time: "", color: "early" }
          : { ...workspace.value.types[index] };
    }
    // 儲存班別並同步員工與需求引用。
    function submitType() {
      const t = typeForm.value;
      if (
        !t.name.trim() ||
        t.name.trim().length > 69 ||
        !t.time.trim() ||
        !shiftColors.some((c) => c.value === t.color) ||
        workspace.value.types.some(
          (v, i) =>
            i !== typeEditIndex.value && v.name.trim() === t.name.trim(),
        )
      ) {
        error.value = "請填寫唯一班別名稱（最多 69 字）與時段。";
        return;
      }
      t.name = t.name.trim();
      const old = workspace.value.types[typeEditIndex.value]?.name;
      if (old) {
        for (const p of workspace.value.workers)
          p.types = p.types.map((n) => (n === old ? t.name : n));
        for (const day of days.value) {
          workspace.value.demand[`${day}_${t.name}`] =
            workspace.value.demand[`${day}_${old}`] ?? 0;
          if (old !== t.name) delete workspace.value.demand[`${day}_${old}`];
        }
        workspace.value.types[typeEditIndex.value] = t;
      } else workspace.value.types.push(t);
      typeForm.value = null;
      error.value = "";
    }
    // 刪除班別及相關引用。
    function removeType(i) {
      const name = workspace.value.types[i].name;
      workspace.value.types.splice(i, 1);
      for (const p of workspace.value.workers)
        p.types = p.types.filter((n) => n !== name);
      for (const key of Object.keys(workspace.value.demand))
        if (key.slice(11) === name) delete workspace.value.demand[key];
    }
    // 依班別取得色彩標記。
    function color(name) {
      return colorForType(workspace.value.types, name);
    }
    // 判斷當日是否有未滿需求。
    function dailyShort(day) {
      return staffing.value.filter((s) => s.date === day).some((s) => s.short);
    }
    // 顯示當日已排與需求總數。
    function daily(day) {
      const shifts = payload.value.shifts.filter((s) => s.date === day);
      return `${
        result.value?.status === "feasible"
          ? result.value.assignments
              .filter((a) => a.date === day)
              .reduce((n, a) => n + a.worker_ids.length, 0)
          : 0
      }／${shifts.reduce((n, s) => n + s.demand, 0)}`;
    }
    if (manager) {
      try {
        if (localStorage.getItem("shiftflow-workspace-v2")) await restore();
      } catch {
        error.value = "無法讀取本機資料。";
      }
    } else {
      try {
        const latest = await api("/api/schedules/latest");
        if (latest.payload) {
          workspace.value = fromPayload(latest.payload);
          result.value = latest.result;
        }
      } catch (e) {
        error.value = e.message;
      }
    }
    return {
      shiftColors,
      shiftColor,
      search,
      dark,
      changeTheme,
      drawer,
      menuButton,
      openMenu,
      closeMenu,
      filteredWorkers,
      workload,
      staffing,
      dailyShort,
      identity,
      manager,
      workspace,
      result,
      error,
      notice,
      busy,
      slow,
      menu,
      pages,
      page,
      days,
      weekdays,
      title,
      rows,
      stats,
      missing,
      demo,
      solve,
      save,
      restore,
      logout,
      toggleTheme,
      workerForm,
      typeForm,
      editWorker,
      submitWorker,
      editType,
      submitType,
      removeType,
      color,
      daily,
    };
  },
};
const root = createApp({ template: "<Suspense><Workspace /></Suspense>" });
root.component("Workspace", workspaceApp);
root.mount("#app");
