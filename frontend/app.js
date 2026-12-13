import { createApp, ref, computed, watch, nextTick } from "/vue.js";
import {
  createAutosave,
  legacyWorkspace,
  workspaceStep,
  shiftColors,
  shiftColor,
  colorForType,
  emptyWorkspace,
  demoWorkspace,
  dates,
  weekdays,
  toPayload,
  calendar,
  summary,
  diagnostics,
  dailyStaffing,
  workloads,
} from "/schedule-model.js";
import { toggleTheme } from "/theme.js";
import { loadDemo, showDemoBanner } from "/demo.js";
loadDemo().then((demo) => demo && showDemoBanner(demo));
const identityResponse = await fetch("/api/auth/me", {
  signal: AbortSignal.timeout(10000),
}).catch(() => null);
if (identityResponse && !identityResponse.ok) location.replace("/login");
const identity = identityResponse?.ok ? await identityResponse.json() : {};
// 傳送帶有工作階段驗證的請求並處理錯誤。
async function api(path, body, method = "POST") {
  const response = await fetch(
    path,
    body === undefined
      ? { signal: AbortSignal.timeout(10000) }
      : {
          method,
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": identity.csrf,
          },
          body: JSON.stringify(body),
          signal: AbortSignal.timeout(10000),
        },
  ).catch(() => {
    throw Error("連線中斷，請檢查網路後重試。");
  });
  if (response.status === 401) location.replace("/login");
  const value = await response.json().catch(() => {
    throw Error("伺服器暫時無法回應，請稍後再試。");
  });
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
      schedule: "週班表",
      workers: "員工",
      types: "班別",
      demand: "需求",
    };
    const search = ref("");
    const dark = ref(document.documentElement.dataset.theme === "dark");
    // 系統外觀變動後同步切換鈕的無障礙狀態。
    matchMedia("(prefers-color-scheme: dark)").addEventListener(
      "change",
      () => {
        dark.value = document.documentElement.dataset.theme === "dark";
      },
    );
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
      if (location.hash === "#dashboard")
        history.replaceState(null, "", "#schedule");
      page.value = Object.hasOwn(pages, location.hash.slice(1))
        ? location.hash.slice(1)
        : "schedule";
      if (menu.value) closeMenu();
    }
    route();
    addEventListener("hashchange", route);
    const saveStatus = ref("已儲存"),
      loaded = ref(false),
      legacy = ref(null);
    const saver = createAutosave(
      (value) => api("/api/workspace", { workspace: value }, "PUT"),
      (value) => {
        saveStatus.value = value;
      },
    );
    const step = computed(() => workspaceStep(workspace.value));
    const completelyEmpty = computed(
      () =>
        !workspace.value.workers.length &&
        !workspace.value.types.length &&
        !Object.keys(workspace.value.demand).length,
    );
    addEventListener("beforeunload", (event) => {
      if (saver.dirty()) {
        event.preventDefault();
        event.returnValue = "";
      }
    });
    function retrySave() {
      return saver.flush();
    }
    async function loadWorkspace() {
      try {
        const saved = await api("/api/workspace");
        if (saved.workspace) workspace.value = saved.workspace;
        result.value = saved.result;
        if (manager && saved.workspace === null) {
          try {
            legacy.value = legacyWorkspace(
              null,
              localStorage.getItem("shiftflow-workspace-v2"),
            );
          } catch {}
        }
        loaded.value = true;
        error.value = "";
      } catch {
        error.value = "無法載入工作資料，請重試。";
      }
    }
    function importLegacy() {
      workspace.value = legacy.value;
      legacy.value = null;
      notice.value = "舊資料已匯入，正在儲存到工作區。";
    }
    watch(
      workspace,
      () => {
        result.value = null;
        if (manager && loaded.value) saver.mark(workspace.value);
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
    const printedAt = ref("");
    async function printSchedule() {
      if (page.value !== "schedule" || result.value?.status !== "feasible" || !rows.value.length) return;
      printedAt.value = new Intl.DateTimeFormat("zh-TW", {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(new Date());
      await nextTick();
      window.print();
    }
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
      if (
        !completelyEmpty.value &&
        !confirm("會取代目前的員工、班別與需求，確定載入示範資料嗎？")
      )
        return;
      legacy.value = null;
      workspace.value = demoWorkspace();
      error.value = "";
      notice.value = "示範資料已載入，請產生班表。";
    }
    // 驗證需求並產生可行班表。
    async function solve() {
      if (busy.value || !loaded.value) return;
      error.value = "";
      notice.value = "";
      busy.value = true;
      const timer = setTimeout(() => (slow.value = true), 300);
      try {
        toPayload(workspace.value);
        if (!(await saver.flush()))
          throw Error("工作資料尚未儲存，請先重試儲存。");
        saveStatus.value = "儲存中…";
        const saved = await api(
          "/api/workspace",
          { workspace: workspace.value, generate: true },
          "PUT",
        );
        result.value = saved.result;
        saveStatus.value = "已儲存";
        if (result.value.status === "unknown")
          error.value =
            "這次未能在時間內排出班表，請再試一次，或到需求頁減少需求。";
        else if (result.value.status !== "feasible")
          error.value =
            "目前排不出班表。請到員工頁調整可上班時段或每週班數，或到需求頁減少人數後再試。";
        else notice.value = "班表已產生並自動儲存。";
      } catch (e) {
        error.value = e.message || "連線失敗，請稍後再試。";
        if (!saver.dirty()) saveStatus.value = "已儲存";
      } finally {
        clearTimeout(timer);
        slow.value = false;
        busy.value = false;
      }
    }
    // 撤銷工作階段並回到登入頁。
    async function logout() {
      try {
        if (saver.dirty() && !confirm("還有未儲存的修改，確定登出嗎？")) return;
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
    await loadWorkspace();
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
      printedAt,
      printSchedule,
      missing,
      demo,
      solve,
      saveStatus,
      retrySave,
      loaded,
      loadWorkspace,
      step,
      completelyEmpty,
      legacy,
      importLegacy,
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
if (identityResponse?.ok) {
  const root = createApp({
    template:
      '<Suspense><Workspace /><template #fallback><p role="status">正在載入工作資料…</p></template></Suspense>',
  });
  root.component("Workspace", workspaceApp);
  root.mount("#app");
} else if (!identityResponse) {
  const target = document.querySelector("#app");
  target.removeAttribute("v-cloak");
  target.replaceChildren();
  const message = document.createElement("p"),
    retry = document.createElement("button");
  message.textContent = "無法連線，請重試載入工作台。";
  message.setAttribute("role", "alert");
  retry.textContent = "重新載入";
  retry.addEventListener("click", () => location.reload());
  target.append(message, retry);
}
