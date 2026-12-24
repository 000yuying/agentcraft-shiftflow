// SHIFT-S031／S045／S047／S051：店長的發布前檢查與發布頁、員工的「我的班表」。
// 以工廠注入 Vue 與 API，測試不必改寫匯入路徑。
const icon = (paths) => `<svg class="ui-lucide" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${paths}</svg>`;
const CHECK = icon('<path d="M20 6 9 17l-5-5"/>');
const ALERT = icon('<path d="M12 5v9"/><path d="M12 19h.01"/>');
const LEVELS = { ok: "通過", warn: "建議確認", block: "必須修正" };

export const weekDays = (start) =>
  Array.from({ length: 7 }, (_, i) => {
    const day = new Date(Date.parse(start + "T00:00:00Z") + i * 86400000);
    return { date: day.toISOString().slice(0, 10), weekday: "日一二三四五六"[day.getUTCDay()] };
  });
export const shortDate = (date) => date.slice(5).replace("-", "/");
const stamp = (value) =>
  new Date(value).toLocaleString("zh-TW", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" });
const shiftName = (id) => id.slice(11);
// 格子較窄，整點時段縮寫為「07–15」；非整點保留完整時間。
export const compactTime = (time) => time?.replace(/^(\d{2}):00\s*[–-]\s*(\d{2}):00$/, "$1–$2");

export function createPublishPages({ ref, computed, api, shiftHours, colorForType }) {
  const publishPage = {
    props: { start: String, prepare: Function, localOnly: Number },
    template: `
      <section class="publish-page" aria-label="發布前檢查">
        <div class="publish-main">
          <div class="publish-lead">
            <div><h2>發布預覽 <span class="publish-badge" :class="published?'ok':'warn'">{{published?'已發布':'草稿'}}</span></h2>
            <p class="muted">發布前系統會先檢查一次；有「必須修正」的項目時不能發布。</p></div>
            <strong v-if="draft" role="status" :class="blocked?'danger-text':pending.length?'warning-text':'success-text'">{{statusText}}</strong>
          </div>
          <p v-if="localOnly" class="publish-note">暫排與請假登記只存在這個瀏覽器頁面，不會一起發布。</p>
          <p v-if="loading" role="status" aria-busy="true">正在檢查班表…</p>
          <div v-if="failure" role="alert" class="card publish-failure"><p>{{failure}}</p><div class="publish-actions"><button @click="load" :disabled="loading">重新檢查</button><a class="button-link" href="#schedule">回週班表</a></div></div>
          <section v-if="draft" class="card publish-table">
            <div class="table-scroll" tabindex="0" aria-label="可橫向捲動的發布預覽">
              <table class="calendar">
                <caption class="sr-only">即將發布的班表，標出需要處理的班次</caption>
                <thead><tr><th scope="col"><span class="sr-only">員工</span></th><th v-for="day in days" :key="day.date" scope="col"><b class="date-number">{{day.date.slice(5).replace('-','/')}}</b> <span class="muted">週{{day.weekday}}</span></th></tr></thead>
                <tbody><tr v-for="row in rows" :key="row.code"><th scope="row"><div class="publish-person"><b>{{row.name}}</b><small>{{row.code}} · {{row.count}} 班</small></div></th>
                  <td v-for="cell in row.cells" :key="cell.date"><span v-if="cell.name" class="shift" :class="[cell.color,cell.level&&'publish-'+cell.level]"><b>{{cell.name}}</b><small>{{cell.time}}</small><span v-if="cell.level" class="sr-only">{{levels[cell.level]}}</span></span><span v-else class="publish-rest">休</span></td></tr></tbody>
              </table>
            </div>
            <div class="legend"><span><i class="publish-key block"></i>必須修正</span><span><i class="publish-key warn"></i>建議確認</span></div>
          </section>
          <section v-if="latest" class="card publish-receipts" aria-labelledby="publish-receipts-title">
            <h2 id="publish-receipts-title">第 {{latest.version}} 版已發布</h2>
            <p class="muted">{{time(latest.published_at)}} 由 {{latest.published_by}} 發布<template v-if="draft&&!published">，目前草稿有新的修改尚未發布</template></p>
            <p><b>{{readCount}} / {{notified.length}} 人已確認收到</b><template v-if="missed.length">；{{missed.length}} 人沒有連結帳號，收不到通知，請自行告知</template></p>
            <details><summary>查看每個人的狀態</summary><ul><li v-for="r in latest.recipients" :key="r.code"><span>{{nameOf(r.code)}} <small class="muted">{{r.code}}</small></span><span :class="r.read_at?'success-text':'muted'">{{r.status!=='recorded'?'未連結帳號':r.read_at?'已確認 '+time(r.read_at):'尚未確認'}}</span></li></ul></details>
          </section>
        </div>
        <aside v-if="draft" class="publish-side" aria-labelledby="publish-check-title">
          <div class="publish-side-head"><h2 id="publish-check-title">發布前檢查清單</h2><span class="muted">{{done}} / {{items.length}} 通過</span></div>
          <div class="coverage-track" role="progressbar" aria-label="檢查進度" :aria-valuenow="done" aria-valuemin="0" :aria-valuemax="items.length"><span :class="{full:!blocked}" :style="{width:done/items.length*100+'%'}"></span></div>
          <ul class="publish-list">
            <li v-for="item in items" :key="item.id" :class="settled(item)?'ok':item.level">
              <span class="publish-mark" aria-hidden="true"><template v-if="settled(item)">${CHECK}</template><template v-else>${ALERT}</template></span>
              <div><b><span class="sr-only">{{levels[item.level]}}：</span>{{item.title}}</b><p>{{item.detail}}</p></div>
              <a v-if="item.level==='block'" class="button-link" :href="item.rule==='rest_day'?'#workers':'#schedule'">{{item.rule==='rest_day'?'調整班數':'回週班表'}}</a>
              <button v-else-if="item.level==='warn'&&!published" :aria-pressed="confirmed.includes(item.id)" :disabled="publishing" @click="toggle(item)">{{confirmed.includes(item.id)?'已確認':'我知道了'}}</button>
            </li>
          </ul>
          <p v-if="published&&alerts" class="publish-note">發布後情況有變動。修改班表後，請再發布一次新版本。</p>
          <p class="publish-unchecked"><b>系統沒有檢查，請自行確認：</b>{{draft.check.not_checked.join('、')}}。</p>
          <p v-if="message" role="alert" class="alert">{{message}}</p>
          <button v-if="!published" class="primary publish-submit" :disabled="!ready||publishing" :aria-busy="publishing" @click="publish">{{publishing?'發布中…':submitLabel}}</button>
          <p v-if="!published" class="muted">發布後會通知 {{rows.length}} 位員工中已連結帳號的人，可在系統內查看；簡訊與推播尚未開放。</p>
        </aside>
      </section>`,
    setup(props) {
      const draft = ref(null), latest = ref(null), confirmed = ref([]);
      const loading = ref(false), publishing = ref(false), failure = ref(""), message = ref("");
      const items = computed(() => draft.value?.check.items ?? []);
      const days = computed(() => weekDays(props.start));
      const published = computed(() => !!draft.value && latest.value?.revision === draft.value.revision);
      // 發布時確認過的內容沒有變，就不再提醒；有變動時照實顯示，不因為已發布就當作通過。
      const accepted = (item) => published.value && latest.value.confirmed_items.some((c) => c.id === item.id && c.title === item.title && c.detail === item.detail);
      const settled = (item) => item.level === "ok" || (item.level === "warn" && (accepted(item) || confirmed.value.includes(item.id)));
      const done = computed(() => items.value.filter(settled).length);
      const blocked = computed(() => draft.value?.check.counts.block ?? 0);
      const pending = computed(() => items.value.filter((i) => i.level === "warn" && !settled(i)));
      const alerts = computed(() => items.value.length - done.value);
      const ready = computed(() => !!draft.value && !published.value && !blocked.value && !pending.value.length);
      const statusText = computed(() =>
        published.value ? (alerts.value ? `已發布，發布後有 ${alerts.value} 項狀況要處理` : "已發布，員工可以查看") : blocked.value ? `還有 ${blocked.value} 項必須修正` : pending.value.length ? `還有 ${pending.value.length} 項要確認` : "可以發布");
      const submitLabel = computed(() =>
        blocked.value ? `先修正 ${blocked.value} 個問題才能發布` : pending.value.length ? `先確認 ${pending.value.length} 個項目` : latest.value ? "發布新版本並通知員工" : "發布並通知員工");
      const rows = computed(() => {
        if (!draft.value) return [];
        const { workers, types, result } = draft.value.snapshot;
        return workers.map((worker) => {
          const cells = days.value.map(({ date }) => {
            const shift = result.assignments.find((a) => a.date === date && a.worker_ids.includes(worker.code));
            if (!shift) return { date };
            const name = shiftName(shift.shift_id);
            const marks = items.value.filter((i) => i.worker_code === worker.code && i.dates.includes(date)).map((i) => i.level);
            return { date, name, time: compactTime(types.find((t) => t.name === name)?.time), color: colorForType(types, name),
              level: marks.includes("block") ? "block" : marks.includes("warn") ? "warn" : "" };
          });
          return { ...worker, cells, count: cells.filter((c) => c.name).length };
        });
      });
      const notified = computed(() => latest.value?.recipients.filter((r) => r.status === "recorded") ?? []);
      const missed = computed(() => latest.value?.recipients.filter((r) => r.status !== "recorded") ?? []);
      const readCount = computed(() => notified.value.filter((r) => r.read_at).length);
      const nameOf = (code) => latest.value.snapshot.workers.find((w) => w.code === code)?.name ?? code;
      function toggle(item) {
        confirmed.value = confirmed.value.includes(item.id) ? confirmed.value.filter((id) => id !== item.id) : [...confirmed.value, item.id];
      }
      async function load() {
        if (loading.value) return;
        loading.value = true;
        failure.value = "";
        const before = draft.value?.check.confirm_token;
        draft.value = null;
        try {
          if (!(await props.prepare())) throw Error("工作資料尚未儲存，請先回週班表重試儲存。");
          const base = "/api/publications/" + props.start;
          latest.value = (await api(base)).items[0] ?? null;
          const value = await api(base + "/draft?source=workspace");
          // 需確認的內容有變動時，之前的確認全部作廢。
          if (value.check.confirm_token !== before) confirmed.value = [];
          draft.value = value;
        } catch (e) {
          failure.value = e.message;
        } finally {
          loading.value = false;
        }
      }
      async function publish() {
        if (!ready.value || publishing.value) return;
        publishing.value = true;
        message.value = "";
        try {
          const { revision, latest_version, check } = draft.value;
          latest.value = await api("/api/publications/" + props.start, {
            source: "workspace", revision, expected_version: latest_version,
            ...(check.confirm_token ? { confirm_token: check.confirm_token } : {}),
          });
          if (latest.value.latest_version > latest.value.version) await load(); // 別人已發布更新的版本
        } catch (e) {
          message.value = e.message;
          await load(); // 可能是班表或請假剛變動，重新取得最新檢查結果
          if (published.value) message.value = ""; // 其實已發布成功，只是沒收到回應
        } finally {
          publishing.value = false;
        }
      }
      load();
      return { draft, latest, confirmed, loading, publishing, failure, message, items, days, published, settled, done, blocked, pending, alerts, ready,
        statusText, submitLabel, rows, notified, missed, readCount, nameOf, toggle, load, publish, levels: LEVELS, time: stamp };
    },
  };

  const minePage = {
    template: `
      <section class="mine-page" aria-label="我的班表">
        <p v-if="loading" role="status" aria-busy="true">正在載入我的班表…</p>
        <div v-if="failure" role="alert" class="card publish-failure"><p>{{failure}}</p><p class="muted">如果帳號還沒連結員工資料，請店長到「員工」頁設定。</p><button @click="load()" :disabled="loading">重新載入</button></div>
        <div v-else-if="!loading&&!weeks.length" class="card empty"><p v-if="message" role="alert" class="alert">{{message}}</p><h2>還沒有發布給你的班表</h2><p class="muted">店長發布後會出現在這裡。</p></div>
        <template v-if="record">
          <label v-if="weeks.length>1" class="mine-week">選擇週次<select :value="week" @change="load($event.target.value)" :disabled="loading"><option v-for="w in weeks" :key="w" :value="w">{{label(w)}}</option></select></label>
          <div class="card mine-summary"><div><small class="muted">{{record.code}}</small><h2>{{label(record.week_start)}} · {{record.shifts.length}} 班{{hours===null?'':' '+hours+' 小時'}}</h2><small class="muted">第 {{record.version}} 版，{{time(record.published_at)}} 發布</small></div><span v-if="notice&&!notice.read_at" class="publish-badge ok">新發布</span></div>
          <ol class="mine-days"><li v-for="day in days" :key="day.date" :class="{today:day.date===today}"><span class="mine-date"><small>週{{day.weekday}}</small><b>{{day.date.slice(5).replace('-','/')}}</b></span><template v-if="day.name"><span class="shift" :class="day.color">{{day.name}}</span><span>{{day.time||'時段未設定'}}<small v-if="day.overnight" class="muted"> 隔日下班</small></span></template><span v-else class="publish-rest">休</span></li></ol>
          <p v-if="message" role="alert" class="alert">{{message}}</p>
          <p v-if="!notice" class="muted">這一版發布時你的帳號還沒連結，不需要在這裡確認；有疑問請直接問店長。</p>
          <button v-else class="publish-submit" :class="{primary:!notice.read_at}" :disabled="!!notice.read_at||saving" @click="acknowledge">{{notice.read_at?'已確認收到，店長會看到':saving?'送出中…':'確認收到班表'}}</button>
        </template>
      </section>`,
    setup() {
      const notices = ref([]), weeks = ref([]), record = ref(null), week = ref("");
      const loading = ref(false), saving = ref(false), failure = ref(""), message = ref("");
      const notice = computed(() => notices.value.find((n) => n.week_start === record.value?.week_start && n.version === record.value.version));
      const label = (start) => { const list = weekDays(start); return `${shortDate(list[0].date)} – ${shortDate(list[6].date)}`; };
      const days = computed(() => !record.value ? [] : weekDays(record.value.week_start).map((day) => {
        const shift = record.value.shifts.find((s) => s.date === day.date);
        if (!shift) return day;
        const name = shiftName(shift.id), time = record.value.types.find((t) => t.name === name)?.time;
        const [from, to] = time?.match(/\d{2}:\d{2}/g) ?? [];
        return { ...day, name, time, color: colorForType(record.value.types, name), overnight: !!from && to < from };
      }));
      const hours = computed(() => {
        const list = days.value.filter((d) => d.name).map((d) => shiftHours(d.time));
        return list.includes(null) ? null : list.reduce((sum, h) => sum + h, 0);
      });
      let request = 0;
      async function load(target) {
        const current = ++request;
        loading.value = true;
        failure.value = message.value = "";
        record.value = null;
        try {
          const { items: list, weeks: published } = await api("/api/notifications");
          if (current !== request) return;
          notices.value = list;
          weeks.value = published;
          week.value = [target, list[0]?.week_start, published[0]].find((w) => published.includes(w)) ?? "";
          if (!week.value) return;
          const value = await api(`/api/publications/${week.value}/mine`);
          if (current === request) record.value = value;
        } catch (e) {
          if (current === request) failure.value = e.message;
        } finally {
          if (current === request) loading.value = false;
        }
      }
      async function acknowledge() {
        const target = notice.value;
        if (!target || target.read_at || saving.value) return;
        saving.value = true;
        message.value = "";
        try {
          const saved = await api(`/api/notifications/${target.id}/read`, {}, "PUT");
          notices.value = notices.value.map((n) => (n.id === saved.id ? saved : n));
        } catch (e) {
          // 店長可能剛發布新版；重新載入讓員工看到要確認的是哪一版。
          await load(target.week_start);
          if (failure.value) return;
          if (week.value !== target.week_start) message.value = `${label(target.week_start)} 的班表已更新，那一週已經沒有排你的班。`;
          else if (!notice.value?.read_at) message.value = e.message;
        } finally {
          saving.value = false;
        }
      }
      load();
      return { notices, record, week, weeks, notice, loading, saving, failure, message, days, hours, label, load, acknowledge,
        time: stamp, today: new Date().toLocaleDateString("sv-SE") };
    },
  };
  return { publishPage, minePage };
}
