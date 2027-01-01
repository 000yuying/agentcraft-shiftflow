import { createApp, ref, computed, watch, nextTick } from "/vue.js";
import {
  slotGrid,
  leavesOn,
  applyLeaves,
  workerIdentities,
  shiftHours,
  effectiveAssignments,
  coverage,
  shortShifts,
  candidates,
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
  diagnostics,
  dailyStaffing,
  workloads,
} from "/schedule-model.js";
import { toggleTheme } from "/theme.js";
import { loadDemo, showDemoBanner } from "/demo.js";
import { createPublishPages } from "/publish.js";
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
  if (response.status === 401) { location.replace("/login"); throw Error("登入已過期，請重新登入。"); }
  const value = await response.json().catch(() => {
    throw Error("伺服器暫時無法回應，請稍後再試。");
  });
  if (!response.ok) throw Error(value.error || "操作失敗，請稍後再試。");
  return value;
}
// 員工頁以固定編號識別；完整 PUT 保留所有未編輯欄位。
const staffPage = {
  template: document.querySelector('#staff-template').innerHTML,
  props: ['workspace', 'prepare', 'refresh', 'logout', 'sync', 'dirtyChange'],
  setup(props) {
    const items = ref([]), options = ref({roles: [], skills: [], stores: [], skill_levels: []});
    const draft = ref(null), original = ref(''), historyItems = ref([]);
    const query = ref(''), filter = ref('全部'), tab = ref('職別與技能');
    const loading = ref(false), detailLoading = ref(false), saving = ref(false), message = ref(''), failure = ref('');
    const mobileDetail = ref(false), storeName = ref(''), documentView = ref(null);
    const dirty = computed(() => draft.value && JSON.stringify(draft.value) !== original.value);
    const duplicates = (person) => items.value.filter(p => p.name === person.name && p.code !== person.code);
    const filtered = computed(() => items.value.filter(p => {
      const q = query.value.trim().toLocaleLowerCase();
      return matchesFilter(p, filter.value) &&
        (!q || p.name.toLocaleLowerCase().includes(q) || p.code.toLocaleLowerCase().includes(q) || (/^\d{3}$/.test(q) && (p.phone || '').replace(/\D/g, '').endsWith(q)));
    }));
    const matchesFilter = (p, label) => label === '全部' || (label === '邀請中' ? p.account_status === 'invited' : label === '已停用' ? p.account_status === 'disabled' : p.employment_type === label);
    const count = label => items.value.filter(p => matchesFilter(p, label)).length;
    const skills = computed(() => [...new Set([...options.value.skills, ...Object.keys(draft.value?.skills || {})])]);
    const stores = computed(() => [...new Set([...options.value.stores, ...(draft.value?.available_stores || [])])]);
    const status = value => ({unlinked:'未連結帳號',invited:'邀請中',active:'已啟用',disabled:'已停用',missing:'缺少文件',pending:'待處理',valid:'有效',expired:'已過期',signed:'已簽署',unsigned:'未簽署'})[value] || value;
    const date = value => value ? value.slice(0,10).replaceAll('-', '/') : '未知';
    const documentDate = value => value ? value.replaceAll('-', '/') : '未設定';
    const documentLabel = doc => doc.status === 'valid' && doc.valid_until ? '有效至 '+documentDate(doc.valid_until).slice(0,7) : status(doc.status)+(doc.valid_until?' · 有效至 '+documentDate(doc.valid_until).slice(0,7):doc.signed_on?' · '+documentDate(doc.signed_on):'');
    const initial = p => p?.name?.slice(1,2) || p?.name?.slice(0,1) || '＋';
    let selection = 0, selectedCode;
    async function load() {
      loading.value = true; failure.value = '';
      try {
        const [list, opts] = await Promise.all([api('/api/staff'), api('/api/staff/options')]);
        items.value = list.items; options.value = opts; props.sync?.(list.items);
        if (!draft.value && items.value.length && !mobileDetail.value) await pick(items.value[0], false);
      } catch (e) { failure.value = e.message; }
      finally { loading.value = false; }
    }
    function canLeave() { return !dirty.value || confirm('還有未儲存的員工資料，確定放棄修改嗎？'); }
    async function focusForm(editName = false) {
      await nextTick();
      const form = document.querySelector('#staff-form');
      form?.scrollIntoView({block:'start', behavior:matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'});
      form?.querySelector(editName ? '[name=staff-name]' : '#staff-detail-title')?.focus({preventScroll:true});
    }
    async function pick(person, reveal = true) {
      if (saving.value || !canLeave()) return;
      const request = ++selection; selectedCode = person.code; detailLoading.value = true;
      failure.value = ''; message.value = ''; historyItems.value = []; draft.value = null;
      try {
        const [value, history] = await Promise.all([api('/api/staff/' + person.code), api('/api/staff/' + person.code + '/history')]);
        if (request !== selection) return;
        draft.value = value; original.value = JSON.stringify(value); historyItems.value = history.items;
        tab.value = '職別與技能';
        if (reveal) { mobileDetail.value = true; await focusForm(); }
      } catch (e) { if (request === selection) failure.value = e.message; }
      finally { if (request === selection) detailLoading.value = false; }
    }
    async function back() {
      if (saving.value || !canLeave()) return;
      ++selection; detailLoading.value = false; mobileDetail.value = false; draft.value = null; original.value = ''; failure.value = ''; message.value = '';
      await nextTick();
      const buttons = document.querySelector('.staff-roster')?.querySelectorAll?.('[data-staff-code]');
      const target = Array.from(buttons || []).find(button => button.dataset.staffCode === selectedCode);
      (target || document.querySelector('.staff-search'))?.focus();
    }
    async function add() {
      if (saving.value || !canLeave()) return;
      ++selection; detailLoading.value = false; historyItems.value = []; message.value = ''; failure.value = '';
      draft.value = {name:'', max:5, types:props.workspace.types.map(t=>t.name), days:[0,1,2,3,4,5,6], role:null, employment_type:null, skills:{}, home_store:null, available_stores:[], hired_on:null, phone:null, email:null, emergency_contact:null, emergency_phone:null, documents:[], account_username:null, account_status:'unlinked', notification_channels:[], weekly_hours_limit:null, monthly_overtime_limit:null, active:true};
      original.value = ''; tab.value = '基本資料'; mobileDetail.value = true; await focusForm(true);
    }
    function bump(skill) {
      const levels = options.value.skill_levels;
      draft.value.skills[skill] = levels[(levels.indexOf(draft.value.skills[skill] || '未具備') + 1) % levels.length];
    }
    function toggleStore(store) {
      const d = draft.value;
      if (d.available_stores.includes(store)) { d.available_stores = d.available_stores.filter(s=>s!==store); if(d.home_store === store) d.home_store = null; }
      else d.available_stores.push(store);
    }
    function addStore() { const s = storeName.value.trim(); if(s && !draft.value.available_stores.includes(s)) draft.value.available_stores.push(s); storeName.value = ''; }
    async function save(disable = false) {
      if (!draft.value || saving.value) return;
      if (!draft.value.name.trim()) { failure.value = '請填寫姓名。'; tab.value = '基本資料'; await focusForm(true); return; }
      const form = document.querySelector('#staff-form');
      if (form?.checkValidity && !form.checkValidity()) {
        const invalid = form.querySelector(':invalid');
        const panel = invalid?.closest('[role=tabpanel]');
        if (panel) tab.value = panel.id.replace('staff-panel-', '');
        await nextTick();
        invalid?.focus(); invalid?.reportValidity();
        return;
      }
      if (disable && !confirm('確定' + (draft.value.account_status === 'disabled' ? '恢復' : '停用') + '此員工帳號嗎？')) return;
      saving.value = true; failure.value = ''; message.value = '';
      const value = JSON.parse(JSON.stringify(draft.value));
      for (const key of ['phone','email','emergency_contact','emergency_phone','hired_on','account_username','home_store']) if(!value[key]) value[key] = null;
      for (const key of ['weekly_hours_limit','monthly_overtime_limit']) if(value[key] === '') value[key] = null;
      if(disable) value.account_status = value.account_status === 'disabled' ? 'active' : 'disabled';
      try {
        if (!(await props.prepare())) throw Error('工作資料尚未儲存，請先重試儲存。');
        const saved = await api(value.code ? '/api/staff/'+value.code : '/api/staff', value, value.code ? 'PUT' : 'POST');
        draft.value = saved; original.value = JSON.stringify(saved);
        message.value = '已儲存';
        await load();
        historyItems.value = (await api('/api/staff/'+saved.code+'/history')).items;
        await props.refresh();
      } catch(e) { failure.value = e.message; }
      finally { saving.value = false; }
    }
    const fieldNames = {name:'姓名',code:'編號',role:'職別',employment_type:'僱用類型',skills:'技能',home_store:'主店',available_stores:'可上班門市',documents:'證照與文件',account_status:'帳號狀態',notification_channels:'通知方式',weekly_hours_limit:'每週工時上限',monthly_overtime_limit:'每月加班上限',active:'參與排班',max:'每週班數',types:'可上班別',days:'可上班星期',phone:'手機',email:'電子郵件',emergency_contact:'緊急聯絡人',emergency_phone:'緊急聯絡電話',hired_on:'到職日',account_username:'連結帳號',last_login_at:'最後登入'};
    function historyLabel(h) {
      return (h.fields || Object.keys(h.changes || {})).flatMap(field => {
        const change = h.changes?.[field];
        if (!change || !('before' in change) || !('after' in change)) return fieldNames[field] || '員工設定';
        const {before, after} = change;
        if (field === 'skills' && [before, after].every(v => v === null || (typeof v === 'object' && !Array.isArray(v)))) {
          return [...new Set([...Object.keys(before || {}), ...Object.keys(after || {})])]
            .filter(key => before?.[key] !== after?.[key])
            .map(key => key+' 調整為「'+(after?.[key] || '未具備')+'」');
        }
        if (field === 'available_stores' && Array.isArray(before) && Array.isArray(after)) {
          return [...after.filter(v=>!before.includes(v)).map(v=>'新增可上班門市：'+v), ...before.filter(v=>!after.includes(v)).map(v=>'移除可上班門市：'+v)];
        }
        // 聯絡資料僅列欄位，避免在摘要重複揭露個資。
        if (['phone','email','emergency_contact','emergency_phone','account_username','documents'].includes(field)) return fieldNames[field];
        return (fieldNames[field] || '員工設定')+'：'+changeValue(field,before)+' → '+changeValue(field,after);
      }).join('、');
    }
    function changeValue(field, value) {
      if (value === null || value === undefined) return '未設定';
      if (typeof value === 'boolean') return value ? '是' : '否';
      if (field === 'account_status') return status(value);
      if (Array.isArray(value)) return value.map(v=> field === 'days' ? '星期'+['一','二','三','四','五','六','日'][v] : typeof v === 'object' ? v.name+'：'+status(v.status) : ({app:'App 推播',sms:'簡訊',email:'電子郵件'})[v] || v).join('、') || '無';
      if (typeof value === 'object') return Object.entries(value).map(([k,v])=>k+'：'+v).join('、') || '無';
      return String(value);
    }
    function historyChanges(h) { return Object.entries(h.changes).map(([field,change])=>(fieldNames[field] || '員工設定')+'：'+changeValue(field,change.before)+' → '+changeValue(field,change.after)); }
    async function moveTab(event, step) {
      const tabs = ['職別與技能','基本資料','門市與薪資'];
      tab.value = step === 'first' ? tabs[0] : step === 'last' ? tabs.at(-1) : tabs[(tabs.indexOf(tab.value) + step + tabs.length) % tabs.length];
      await nextTick();
      event.target.parentNode.querySelector('[aria-selected=true]')?.focus();
    }
    let documentTrigger;
    async function openDocument(doc, event) {
      documentTrigger = event.currentTarget;
      documentView.value = doc;
      await nextTick();
      document.querySelector('.staff-document-dialog')?.showModal();
    }
    function closeDocument() { documentView.value = null; documentTrigger?.focus(); }
    const unload = e => { if(dirty.value) {e.preventDefault(); e.returnValue='';} };
    addEventListener('beforeunload', unload);
    watch(dirty, value => props.dirtyChange?.(!!value), {flush:'sync'});
    watch(() => props.workspace.workers.map(p=>p.code || p.name).join('|'), () => load());
    load();
    return {items,options,draft,historyItems,query,filter,tab,loading,detailLoading,saving,message,failure,mobileDetail,storeName,documentView,dirty,duplicates,filtered,count,skills,stores,status,date,documentDate,documentLabel,initial,load,pick,back,add,bump,toggleStore,addStore,save,historyLabel,historyChanges,moveTab,openDocument,closeDocument};
  }
};

// 目標週由後端開放週查詢提供；不自行推算下週或限制星期一。
const availabilityPage = {
  props: {dirtyChange: Function},
  template: `
    <section class="availability-page" aria-labelledby="availability-title">
      <h1 id="availability-title">報班：可上班時段</h1>
      <p v-if="!loading&&!failure&&!week" class="muted" role="status">目前沒有開放報班的週，請等待店長開放。</p>
      <template v-if="loading||failure||week">
        <p v-if="week" class="muted">{{week.slice(5).replace('-', '/')}} – {{days.at(-1)?.date.slice(5).replace('-', '/')}}<template v-if="record?.deadline"> · {{deadlineLabel}}</template></p>
        <div v-if="loading" class="state-skeleton" role="status" aria-busy="true"><div v-for="n in 3" class="skeleton-person" aria-hidden="true"><i></i><i></i></div><p>正在載入報班…</p></div>
        <div v-if="failure" role="alert"><p>{{failure}}</p><button @click="load" :disabled="loading||saving||dirty">重新載入</button><p v-if="dirty" class="muted">已保留勾選，可再次送出。</p></div>
        <template v-if="record">
          <p v-if="!record.deadline" role="status">尚未設定截止時間，本週尚未開放報班。</p>
          <p v-else-if="!editable" role="status">本週報班已截止或關閉，無法修改。</p>
          <p class="muted">點一下切換：<span v-for="period in periods" :key="period.id" class="availability-legend" :class="period.id">{{period.label}}</span> 空白＝不可</p>
          <div class="availability-days">
            <div v-for="day in days" :key="day.date" class="availability-day">
              <span><b>週{{day.weekday}}</b><small>{{day.date.slice(5).replace('-', '/')}}</small></span>
              <button v-for="period in periods" :key="period.id" :class="period.id" :aria-label="day.date+' 週'+day.weekday+' '+period.label" :aria-pressed="has(day.date,period.id)" :disabled="!editable||saving||loading" @click="toggle(day.date,period.id)">{{period.label}}</button>
            </div>
          </div>
          <p class="muted">已勾 {{slots.length}} 個時段 · {{record.submitted?'已送出':'尚未送出'}}{{dirty?' · 有未送出的修改':''}}</p>
          <p v-if="!slots.length" class="muted">送出空白清單代表整週無法上班。</p>
          <p role="status">{{message}}</p>
          <button class="primary availability-submit" :disabled="!editable||saving||loading" @click="save">{{saving?'正在送出…':record.submitted?'更新報班':'送出報班'}}</button>
        </template>
      </template>
    </section>`,
  setup(props) {
    const week = ref('');
    const record = ref(null), slots = ref([]), loading = ref(false), saving = ref(false);
    const failure = ref(''), message = ref(''), now = ref(Date.now());
    const periods = [{id:'early',label:'早'},{id:'mid',label:'中'},{id:'late',label:'晚'}];
    const canonical = value => JSON.stringify([...value].sort((a,b)=>(a.date+a.period).localeCompare(b.date+b.period)));
    const dirty = computed(() => !!record.value && canonical(slots.value)!==canonical(record.value.slots));
    watch(dirty, value=>props.dirtyChange?.(value), {flush:'sync'});
    const days = computed(() => {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(week.value)) return [];
      const start = new Date(week.value+'T00:00:00Z');
      if (!Number.isFinite(+start) || start.toISOString().slice(0,10)!==week.value) return [];
      return Array.from({length:7}, (_,i) => {const d=new Date(+start+i*86400000);return {date:d.toISOString().slice(0,10),weekday:'日一二三四五六'[d.getUTCDay()]};});
    });
    const editable = computed(() => !!record.value?.open && !!record.value.deadline && now.value < Date.parse(record.value.deadline));
    // 保留伺服器提供的時差，避免以裝置時區誤標截止時間。
    const deadlineLabel = computed(() => {
      const parts = record.value?.deadline?.match(/^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})/);
      if (!parts) return '截止時間尚未設定';
      const weekday = '日一二三四五六'[new Date(parts[1]+'T00:00:00Z').getUTCDay()];
      return '週'+weekday+' '+parts[2]+' 前送出';
    });
    let generation = 0;
    async function load() {
      if (saving.value || dirty.value) return;
      const request = ++generation;
      record.value=null; slots.value=[]; failure.value=''; message.value='';
      week.value='';
      loading.value=true;
      try {
        const window = await api('/api/availability/windows/current');
        if(request!==generation) return;
        if(window.week_start===null && window.open===false && window.deadline===null) return;
        week.value=window.week_start;
        if(days.value.length!==7) throw Error('目標週日期格式不正確。');
        const target=week.value;
        const value = await api('/api/availability/'+target+'/me');
        if(request!==generation) return;
        if(value.week_start!==target) throw Error('伺服器回傳的報班週不符，請重新載入。');
        record.value=value; slots.value=value.slots.map(s=>({...s})); now.value=Date.now();
      } catch(e) {if(request===generation) failure.value=e.message;}
      finally {if(request===generation) loading.value=false;}
    }
    const has = (date,period) => slots.value.some(s=>s.date===date&&s.period===period);
    function toggle(date,period) {
      now.value=Date.now();
      if(!editable.value||loading.value||saving.value||!days.value.some(d=>d.date===date)||!periods.some(p=>p.id===period)) return;
      slots.value=has(date,period)?slots.value.filter(s=>s.date!==date||s.period!==period):[...slots.value,{date,period}]; message.value='';
    }
    async function save() {
      now.value=Date.now();
      if(!editable.value||saving.value||loading.value) return;
      if(!slots.value.length&&!confirm('確定送出整週無法上班？這會取代原有報班。')) return;
      saving.value=true; failure.value=''; message.value='';
      const request=generation, target=week.value;
      try {
        const value=await api('/api/availability/'+target+'/me',{slots:slots.value.map(s=>({...s}))},'PUT');
        if(request!==generation) return;
        record.value=value; slots.value=value.slots.map(s=>({...s})); message.value='報班已送出，截止前可再次修改。';
      } catch(e) {if(request===generation) failure.value=e.message;}
      finally {saving.value=false; now.value=Date.now();if(request!==generation) load();}
    }
    load();
    return {week,record,slots,loading,saving,failure,message,now,periods,days,dirty,editable,deadlineLabel,load,has,toggle,save};
  },
  mounted() {
    this.clock = setInterval(()=>{this.now=Date.now();},1000);
    this.unload = event => {if(this.dirty||this.saving){event.preventDefault();event.returnValue='';}};
    addEventListener('beforeunload',this.unload);
  },
  beforeUnmount() {clearInterval(this.clock);removeEventListener('beforeunload',this.unload);},
};

const workspaceApp = {
  components: {StaffPage: staffPage},
  template: document.querySelector("#app").innerHTML,
  // 建立工作台狀態、衍生資料與操作。
  async setup() {
    const staffRecords = ref([]), staffDirty = ref(false), availabilityDirty = ref(false);
    let hydrating = false;
    const manager = identity.role === "manager",
      workspace = ref(emptyWorkspace()),
      result = ref(null),
      error = ref(""),
      notice = ref(""),
      busy = ref(false),
      slow = ref(false),
      menu = ref(false);
    const leaves = ref([]),
      leaveForm = ref(null),
      view = ref("workers");
    try {
      if (localStorage.getItem("shiftflow-schedule-view") === "slots")
        view.value = "slots";
    } catch {}
    watch(view, (v) => {
      try {
        localStorage.setItem("shiftflow-schedule-view", v);
      } catch {}
    });
    const manual = ref([]),
      selected = ref(null),
      candidatePanel = ref(null),
      panelTitle = ref(null),
      scheduleMessage = ref(null);
    const narrow = ref(matchMedia("(max-width: 1023px)").matches);
    matchMedia("(max-width: 1023px)").addEventListener(
      "change",
      (e) => (narrow.value = e.matches),
    );
    let trigger;
    // 開啟指定班次的補人抽屜並移入焦點。
    async function openCandidates(id, event) {
      if (!manager || !result.value || busy.value) return;
      trigger = event?.currentTarget;
      selected.value = id;
      placePopover();
      await nextTick();
      panelTitle.value?.focus();
    }
    // 桌面版把補人視窗放在按下的格子旁邊（右側放不下就放左側），不擠壓班表。
    const popStyle = ref({});
    function placePopover() {
      if (narrow.value || !trigger?.getBoundingClientRect) {
        popStyle.value = {};
        return;
      }
      const r = trigger.getBoundingClientRect();
      const width = 340, gap = 8, margin = 16;
      const height = Math.min(560, innerHeight - margin * 2);
      let left = r.right + gap;
      if (left + width > innerWidth - margin) left = r.left - gap - width;
      left = Math.max(margin, Math.min(left, innerWidth - margin - width));
      const top = Math.max(margin, Math.min(r.top, innerHeight - margin - height));
      popStyle.value = {
        left: `${left + scrollX}px`,
        top: `${top + scrollY}px`,
        width: `${width}px`,
        maxHeight: `${height}px`,
      };
    }
    addEventListener("pointerdown", (e) => {
      if (!selected.value || narrow.value) return;
      if (candidatePanel.value?.contains(e.target)) return;
      if (e.target.closest?.("[aria-controls='candidate-panel']")) return;
      closeCandidates();
    });
    addEventListener("resize", () => selected.value && placePopover());
    // 關閉補人抽屜並還原可用的觸發焦點。
    async function closeCandidates() {
      selected.value = null;
      await nextTick();
      (trigger?.isConnected ? trigger : scheduleMessage.value)?.focus();
    }
    addEventListener("keydown", (e) => {
      if (!selected.value) return;
      if (e.key === "Escape") {
        e.preventDefault();
        closeCandidates();
      }
      if (e.key === "Tab" && narrow.value) {
        const nodes = [
          ...candidatePanel.value.querySelectorAll("button,a[href]"),
        ];
        const first = nodes[0],
          last = nodes.at(-1);
        if (
          e.shiftKey &&
          (document.activeElement === first ||
            document.activeElement === panelTitle.value)
        ) {
          e.preventDefault();
          last?.focus();
        } else if (
          !e.shiftKey &&
          (document.activeElement === last ||
            document.activeElement === panelTitle.value)
        ) {
          e.preventDefault();
          first?.focus();
        }
      }
    });
    const pages = {
      schedule: "週班表",
      workers: "員工",
      types: "班別",
      demand: "人力需求",
      availability: "可上班時段",
      publish: "發布班表",
      mine: "我的班表",
    };
    // 店長本人也排班時，同樣要能查看並確認自己的班表。
    const hasOwnShifts = computed(() => !manager || staffRecords.value.some((w) => w.account_username === identity.username));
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
    let menuTrigger;
    // 關閉抽屜並還原焦點。
    function closeMenu() {
      menu.value = false;
      (menuTrigger || menuButton.value)?.focus();
    }
    // 開啟抽屜並移入導覽焦點。
    async function openMenu(event) {
      menuTrigger = event?.currentTarget || menuButton.value;
      menu.value = true;
      await nextTick();
      drawer.value?.querySelector("a")?.focus();
    }
    addEventListener("keydown", (event) => {
      if (!menu.value) return;
      if (event.key === "Escape") closeMenu();
      if (event.key === "Tab") {
        const nodes = [...drawer.value.querySelectorAll("a[href],button:not(:disabled)")];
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
      if (page.value === "publish" && !manager) page.value = "schedule";
      if (menu.value) closeMenu();
      if (selected.value) closeCandidates();
    }
    route();
    addEventListener("hashchange", route);
    const storedStatus = ref(""),
      online = ref(globalThis.navigator?.onLine !== false),
      connectionMessage = ref(""),
      reconnecting = ref(false),
      connectionFailed = ref(false),
      lastSync = ref(null),
      refreshState = ref(""),
      loading = ref(false),
      loaded = ref(false),
      legacy = ref(null);
    const saveStatus = computed(() => {
      if (!online.value)
        return !manual.value.length && !leaves.value.length &&
          (storedStatus.value === "已儲存" || !storedStatus.value)
          ? "目前離線"
          : "離線，尚未儲存";
      return loaded.value ? storedStatus.value : "";
    });
    const saver = createAutosave(
      async (value) => {
        if (!online.value) throw Error("目前離線");
        const saved = await api("/api/workspace?identity=code", { workspace: value }, "PUT");
        // 載入示範或匯入舊資料後，立即取得伺服器配發的編號。
        hydrating = true;
        try {
          for (const worker of workspace.value.workers) {
            if (worker.code) continue;
            const matches = saved.workspace?.workers.filter(p => p.name === worker.name) || [];
            if (matches.length === 1) worker.code = matches[0].code;
          }
        } finally { hydrating = false; }
        lastSync.value = new Date().toLocaleTimeString("zh-TW", {hour:"2-digit", minute:"2-digit", hourCycle:"h23"});
        return saved;
      },
      (value) => {
        storedStatus.value = value;
      },
    );
    // 恢復連線後補送尚未保存的工作資料。
    const RETRY_MS = 5000;
    let retryTimer, onlineAgain = false, drops = 0;
    addEventListener("offline", () => {
      clearTimeout(retryTimer);
      onlineAgain = false; // 又斷線了，先前排隊的恢復事件作廢，等下一次恢復再處理
      drops++;
      online.value = false;
      connectionMessage.value = "";
      connectionFailed.value = false;
      refreshState.value = "";
    });
    // 有任何只存在本頁的內容時，不自動用伺服器資料覆蓋。
    function blocksRefresh() {
      return saver.dirty() || staffDirty.value || availabilityDirty.value ||
        !!manual.value.length || !!leaves.value.length || !!typeForm.value || !!leaveForm.value;
    }
    const canonical = (value) => JSON.stringify(value, (key, item) =>
      item && typeof item === "object" && !Array.isArray(item)
        ? Object.fromEntries(Object.entries(item).sort(([x], [y]) => x.localeCompare(y)))
        : item);
    // 本頁內容每次變動就加一；已自動儲存或改回原值也算，因為較早送出的讀取仍可能是舊資料。
    let edits = 0;
    // 重新讀取班表；from 是使用者同意覆蓋時的 edits，之後又有變動就放棄套用。
    async function refreshSchedule(force = false, from = edits) {
      const saved = await api("/api/workspace?identity=code");
      if (from !== edits) return "changed";
      if (!force && blocksRefresh()) return "kept";
      if (force) {
        typeForm.value = null;
        leaveForm.value = null;
        // 使用者已同意清除暫排；伺服器資料沒變時不會觸發工作區的 watcher，須在此清除。
        manual.value = [];
      }
      const next = saved.workspace ?? workspace.value;
      const changed = canonical([next, saved.result ?? null]) !== canonical([workspace.value, result.value ?? null]);
      if (changed) {
        loading.value = true;
        try {
          workspace.value = next;
          result.value = saved.result ?? null;
        } finally { loading.value = false; }
      }
      lastSync.value = new Date().toLocaleTimeString("zh-TW", {hour:"2-digit", minute:"2-digit", hourCycle:"h23"});
      return changed ? "updated" : "current";
    }
    async function reconnect(quiet) {
      if (reconnecting.value) return;
      clearTimeout(retryTimer);
      reconnecting.value = true;
      // 自動重試不改動提示文字，避免螢幕閱讀器每隔幾秒重播。
      if (quiet !== true) {
        connectionMessage.value = '正在確認連線…';
        connectionFailed.value = false;
      }
      const attempt = drops;
      try {
        await api('/api/auth/me');
        // 確認途中又斷線時，不把較早送出的回應當成已連線。
        if (attempt !== drops) throw Error('連線又中斷了');
        online.value = true;
        if (manager && loaded.value && saver.dirty()) {
          if (!(await saver.flush())) throw Error('工作資料尚未儲存，請重試儲存。');
        }
        if (!loaded.value) {
          await loadWorkspace();
          if (!loaded.value) throw Error('工作資料尚未載入，請重試。');
          refreshState.value = "current";
        } else if (blocksRefresh()) refreshState.value = "kept";
        else refreshState.value = await refreshSchedule().catch(() => "failed");
        connectionFailed.value = false;
        connectionMessage.value = '已重新連線';
      } catch (e) {
        connectionFailed.value = true;
        connectionMessage.value = '尚未完成重新連線：' + e.message;
      } finally { reconnecting.value = false; }
      // 重連途中又收到 online 事件時再試一次；仍連不上伺服器則隔幾秒重試。
      if (onlineAgain) {
        onlineAgain = false;
        return reconnect();
      }
      if (!online.value && globalThis.navigator?.onLine !== false)
        retryTimer = setTimeout(() => reconnect(true), RETRY_MS);
    }
    addEventListener("online", () => {
      if (reconnecting.value) onlineAgain = true;
      else return reconnect();
    });
    const connectionRestored = computed(() =>
      online.value && !connectionFailed.value && !reconnecting.value);
    const connectionTitle = computed(() => {
      if (!online.value)
        return lastSync.value ? `目前離線｜顯示 ${lastSync.value} 的資料` : "目前離線";
      if (reconnecting.value) return "正在確認連線…";
      return connectionFailed.value ? connectionMessage.value : "已重新連線";
    });
    // 依實際未儲存的內容組合提示，沒有就不提。
    const connectionDetail = computed(() => {
      const offline = !online.value, parts = [];
      if (offline && connectionFailed.value) parts.push(connectionMessage.value);
      if (connectionRestored.value) {
        if (refreshState.value === "updated") parts.push("班表有更新，已顯示最新內容");
        if (refreshState.value === "failed") parts.push("最新班表讀取失敗，畫面可能不是最新資料");
        if (refreshState.value === "changed") parts.push("讀取期間有新的修改，已保留本頁內容，班表尚未更新");
        if (refreshState.value === "kept") parts.push("保留本頁內容，班表尚未重新讀取");
      }
      const unsaved = [];
      if (manager && loaded.value && storedStatus.value && storedStatus.value !== "已儲存")
        unsaved.push(offline ? "班表修改尚未儲存，恢復連線後會自動儲存" : "班表修改尚未儲存");
      if (staffDirty.value)
        unsaved.push(`員工資料尚未送出，${offline ? "恢復連線後" : ""}請按「儲存」`);
      if (availabilityDirty.value)
        unsaved.push(`報班尚未送出，${offline ? "恢復連線後" : ""}請到「可上班時段」送出`);
      if (typeForm.value) unsaved.push("班別表單尚未儲存");
      if (manual.value.length || leaves.value.length) unsaved.push("暫排與請假只留在本頁");
      if (unsaved.length) parts.push(...unsaved, "請勿關閉或重新整理本頁");
      return parts.join("；");
    });
    const canReload = computed(() =>
      connectionRestored.value && ["kept", "changed", "failed"].includes(refreshState.value));
    async function reloadLatest() {
      if (reconnecting.value) return;
      if ((manual.value.length || typeForm.value || leaveForm.value) &&
        !confirm("重新載入班表會清除暫排與填到一半的表單，確定嗎？")) return;
      // 確認只適用於此刻的內容；補存與讀取期間的新修改都不在同意範圍。
      const confirmed = edits;
      reconnecting.value = true;
      try {
        if (saver.dirty() && !(await saver.flush())) throw Error("工作資料尚未儲存");
        refreshState.value = await refreshSchedule(true, confirmed);
      } catch { refreshState.value = "failed"; }
      finally { reconnecting.value = false; }
      // 重新載入途中斷線又恢復時，online 事件只會排隊；不論結果如何都在這裡補做一次。
      if (onlineAgain) {
        onlineAgain = false;
        return reconnect();
      }
    }
    function dismissConnection() {
      connectionMessage.value = "";
      refreshState.value = "";
      document.querySelector("#main")?.focus?.();
    }
    const step = computed(() => workspaceStep(workspace.value));
    const completelyEmpty = computed(
      () =>
        !workspace.value.workers.length &&
        !workspace.value.types.length &&
        !Object.keys(workspace.value.demand).length,
    );
    addEventListener("beforeunload", (event) => {
      if (saver.dirty() || manual.value.length || leaves.value.length) {
        event.preventDefault();
        event.returnValue = "";
      }
    });
    function retrySave() {
      return saver.flush();
    }
    async function loadWorkspace() {
      if (loading.value) return;
      loading.value = true;
      try {
        const saved = await api("/api/workspace?identity=code");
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
        lastSync.value = new Date().toLocaleTimeString("zh-TW", {hour:"2-digit", minute:"2-digit", hourCycle:"h23"});
        storedStatus.value = "已儲存";
        error.value = "";
      } catch {
        error.value = "這次無法讀取工作資料，不代表資料已遺失，請重試。";
      } finally {
        loading.value = false;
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
        if (hydrating) return;
        // 請假與工作資料無關，保留；已刪除員工的請假一併移除。
        leaves.value = leaves.value.filter((l) =>
          workspace.value.workers.some(
            (w) => (w.code ?? w.name.trim()) === l.worker_id,
          ),
        );
        manual.value = [];
        selected.value = null;
        result.value = null;
        if (manager && loaded.value && !loading.value) saver.mark(workspace.value);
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
        const value = toPayload(workspace.value);
        for (const worker of value.workers)
          if (staffRecords.value.find(p=>p.code === worker.id)?.active === false) worker.available = [];
        return value;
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
    const workload = computed(() =>
      workloads(payload.value, assignments.value),
    );
    const staffing = computed(() =>
      dailyStaffing(payload.value, assignments.value),
    );
    const filteredWorkers = computed(() =>
      workspace.value.workers
        .map((p, i) => ({ ...p, index: i }))
        .filter((p) =>
          `${p.name} ${p.code ?? ""}`.includes(search.value.trim()),
        ),
    );
    const leaveResult = computed(() =>
      applyLeaves(
        payload.value,
        effectiveAssignments(payload.value, result.value, manual.value),
        leaves.value,
      ),
    );
    const assignments = computed(() => leaveResult.value.assignments);
    const identities = computed(() =>
      workerIdentities(workspace.value.workers.map(w=>({...w, role:staffRecords.value.find(p=>p.code===w.code)?.role}))),
    );
    const cover = computed(() => coverage(payload.value, assignments.value));
    const shortages = computed(() =>
      shortShifts(payload.value, assignments.value),
    );
    const selectedShift = computed(() =>
      payload.value.shifts.find((s) => s.id === selected.value),
    );
    const people = computed(() =>
      candidates(
        payload.value,
        assignments.value,
        selected.value,
        leaves.value,
      ).map((p) => ({ ...p, ...identities.value.find((w) => w.id === p.id) })),
    );
    const slots = computed(() =>
      slotGrid(payload.value, assignments.value, identities.value),
    );
    // 依姓名與編號篩選時段人員。
    function matches(p) {
      return `${p.name} ${p.code ?? ""}`.includes(search.value.trim());
    }
    // 取得員工指定日期的請假。
    function leaveFor(id, date) {
      return leaves.value.find((l) => l.worker_id === id && l.date === date);
    }
    // 列出因核准請假而移出班次的人員。
    function removedNames(shiftId) {
      return leaveResult.value.removed
        .filter((r) => r.shift_id === shiftId)
        .map((r) =>
          personLabel(identities.value.find((w) => w.id === r.worker_id)),
        )
        .join("、");
    }
    // 列出請假員工當日原排的班別。
    function originalShifts(id, date) {
      return leaveResult.value.removed
        .filter((r) => r.worker_id === id && r.shift_id.startsWith(date + "_"))
        .map((r) => r.shift_id.slice(11))
        .join("、");
    }
    // 檢查整週各日需求是否相同。
    function sameDemand(cells) {
      return new Set(cells.map((c) => c.demand)).size === 1;
    }
    // 準備請假表單並聚焦員工選單。
    async function openLeave(date) {
      leaveForm.value = {
        date,
        worker_id: identities.value[0]?.id,
        kind: "特休",
        status: "approved",
      };
      await nextTick();
      document.querySelector("#leave-worker")?.focus();
    }
    // 驗證並登記頁面內的請假資料。
    function saveLeave() {
      const l = leaveForm.value;
      if (!manager || !l || !identities.value.some((w) => w.id === l.worker_id))
        return;
      if (
        leaves.value.some(
          (p) => p.worker_id === l.worker_id && p.date === l.date,
        )
      ) {
        error.value = "同一位員工同一天只能登記一筆請假。";
        return;
      }
      leaves.value.push({ ...l });
      leaveForm.value = null;
      error.value = "";
      notice.value = "請假資料尚未儲存；目前只存在這個頁面。";
      if (selected.value) closeCandidates();
    }
    // 移除指定的頁面內請假資料。
    function removeLeave(l) {
      if (manager) leaves.value = leaves.value.filter((p) => p !== l);
    }
    // 組合姓名與可用的員工編號。
    const personLabel = (p) => {
      return p.code ? `${p.name}（${p.code}）` : p.name;
    };
    // 組合班次日期、星期與名稱。
    function shiftLabel(s) {
      return `${dayWeek(s.date)} ${s.name ?? s.id.slice(11)}`;
    }
    // 日期一律顯示為「12/07」，需要星期時為「12/07 週一」。
    function md(date) {
      return date ? `${date.slice(5, 7)}/${date.slice(8, 10)}` : "";
    }
    function dayWeek(date) {
      return date
        ? `${md(date)} 週${weekdays[(new Date(date).getUTCDay() + 6) % 7]}`
        : "";
    }
    // 將符合資格的員工暫排到缺額班次。
    async function assignPerson(p) {
      if (
        !manager ||
        !people.value.some((w) => w.id === p.id) ||
        !shortages.value.some((s) => s.id === selected.value)
      )
        return;
      const label = shiftLabel(selectedShift.value);
      manual.value.push({ shift_id: selected.value, worker_id: p.id });
      notice.value = `已把 ${personLabel(
        p,
      )} 暫時排入${label}，尚未儲存到伺服器。`;
      await closeCandidates();
    }
    // 取得指定日期的人力統計。
    function dayShifts(day) {
      return staffing.value.filter((s) => s.date === day);
    }
    // 產生每日覆蓋率的無障礙說明。
    function dayLabel(day) {
      return (
        `週${weekdays[(new Date(day).getUTCDay() + 6) % 7]}：` +
        dayShifts(day)
          .map(
            (s) =>
              `${s.name}${
                s.demand === 0
                  ? "無需求"
                  : s.short
                  ? `缺 ${s.demand - s.assigned} 人`
                  : "足額"
              }`,
          )
          .join("，")
      );
    }
    // 取得指定日期的缺額班次。
    function gaps(day) {
      return shortages.value.filter((s) => s.date === day);
    }
    const today = new Date().toLocaleDateString("sv-SE");
    const rows = computed(() =>
      calendar(payload.value, assignments.value)
        .map((row, index) => {
          const person = identities.value.find((w) => w.id === row.id),
            load = workload.value.find((w) => w.name === row.id);
          const hours = row.cells
            .flat()
            .map((s) =>
              shiftHours(
                workspace.value.types.find((t) => t.name === s.name)?.time,
              ),
            );
          const sub = workspace.value.types.some(
            (t) => shiftHours(t.time) === null,
          )
            ? `已排 ${load.assigned}／上限 ${load.max} 班`
            : `${hours.reduce((n, h) => n + h, 0)} 小時 · ${load.assigned}／${
                load.max
              } 班`;
          return {
            ...row,
            ...load,
            ...person,
            index,
            sub: [person?.code, person?.role, sub].filter(Boolean).join(" · "),
            cells: row.cells.map((cell) =>
              cell.map((s) => ({
                ...s,
                time: workspace.value.types.find((t) => t.name === s.name)
                  ?.time,
                manual: manual.value.some(
                  (a) => a.shift_id === s.id && a.worker_id === row.id,
                ),
              })),
            ),
          };
        })
        .filter((row) =>
          `${row.name} ${row.code ?? ""}`.includes(search.value.trim()),
        ),
    );
    const printedAt = ref("");
    async function printSchedule() {
      if (page.value !== "schedule" || !result.value || !rows.value.length)
        return;
      printedAt.value = new Intl.DateTimeFormat("zh-TW", {
        dateStyle: "medium",
        timeStyle: "short",
      }).format(new Date());
      await nextTick();
      window.print();
    }
    const missing = computed(() => diagnostics(payload.value, result.value));
    const title = computed(() =>
      page.value === "schedule"
        ? `${md(days.value[0])} – ${md(days.value[6])} 週班表`
        : page.value === "publish"
        ? `發布 ${md(days.value[0])} – ${md(days.value[6])} 班表`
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
      if (manual.value.length && !confirm("暫排內容尚未儲存，確定要清除嗎？"))
        return;
      manual.value = [];
      selected.value = null;
      error.value = "";
      notice.value = "";
      busy.value = true;
      const timer = setTimeout(() => (slow.value = true), 300);
      try {
        toPayload(workspace.value);
        if (!(await saver.flush()))
          throw Error("工作資料尚未儲存，請先重試儲存。");
        storedStatus.value = "儲存中…";
        const saved = await api(
          "/api/workspace?identity=code",
          { workspace: workspace.value, generate: true },
          "PUT",
        );
        result.value = saved.result;
        storedStatus.value = "已儲存";
        if (result.value.status === "unknown")
          error.value =
            "這次未能在時間內排出班表，請再試一次，或到需求頁減少需求。";
        else if (result.value.status !== "feasible")
          error.value =
            "目前排不出班表。請到員工頁調整可上班時段或每週班數，或到需求頁減少人數後再試。";
        else notice.value = "班表已產生並自動儲存。";
      } catch (e) {
        error.value = e.message || "連線失敗，請稍後再試。";
        if (!saver.dirty()) storedStatus.value = "已儲存";
      } finally {
        clearTimeout(timer);
        slow.value = false;
        busy.value = false;
      }
    }
    // 撤銷工作階段並回到登入頁。
    async function logout() {
      try {
        if (
          (availabilityDirty.value || staffDirty.value || saver.dirty() || manual.value.length || leaves.value.length) &&
          !confirm("還有未儲存的修改，確定登出嗎？")
        )
          return;
        await api("/api/auth/logout", {});
        location.replace("/login");
      } catch (e) {
        error.value = e.message;
      }
    }
    const typeForm = ref(null), typeEditIndex = ref(-1);
    // 補存後寫回伺服器配發的員工編號不是使用者的修改，不計入。
    watch(
      [workspace, result, manual, leaves, typeForm, leaveForm],
      () => { if (!hydrating) edits++; },
      { deep: true, flush: "sync" },
    );
    // 準備新增或編輯班別表單。
    function editType(index = -1) {
      typeEditIndex.value = index;
      typeForm.value =
        index < 0
          ? { name: "", time: "", color: "early" }
          : { ...workspace.value.types[index] };
      revealForm("type-form");
    }
    // 開啟表單後捲到表單並聚焦第一個欄位，避免表單出現在畫面外像是沒反應。
    async function revealForm(id) {
      await nextTick();
      const form = document.getElementById(id);
      if (!form) return;
      const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      form.scrollIntoView({ block: "start", behavior: reduce ? "auto" : "smooth" });
      form.querySelector("input, select, textarea")?.focus({ preventScroll: true });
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
    await loadWorkspace();
    return {
      staffRecords, staffDirty, availabilityDirty,
      openAvailability: () => {location.hash = "#availability";},
      leaves,
      leaveForm,
      view,
      identities,
      slots,
      matches,
      leavesOn,
      leaveFor,
      removedNames,
      originalShifts,
      sameDemand,
      openLeave,
      saveLeave,
      removeLeave,
      manual,
      selected,
      candidatePanel,
      panelTitle,
      scheduleMessage,
      narrow,
      popStyle,
      openCandidates,
      closeCandidates,
      cover,
      shortages,
      selectedShift,
      people,
      personLabel,
      shiftLabel,
      assignPerson,
      dayShifts,
      dayLabel,
      gaps,
      today,
      shiftColors,
      shiftColor,
      search,
      hasOwnShifts,
      dark,
      changeTheme,
      drawer,
      menuButton,
      openMenu,
      closeMenu,
      md,
      dayWeek,
      filteredWorkers,
      workload,
      staffing,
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
      printedAt,
      printSchedule,
      missing,
      demo,
      solve,
      saveStatus,
      online, connectionMessage, reconnecting, connectionFailed, reconnect, lastSync,
      connectionRestored, connectionTitle, connectionDetail, canReload, reloadLatest, dismissConnection,
      loading,
      retrySave,
      loaded,
      loadWorkspace,
      step,
      completelyEmpty,
      legacy,
      importLegacy,
      logout,
      toggleTheme,
      typeForm,
      editType,
      submitType,
      removeType,
      color,
    };
  },
};
workspaceApp.components.AvailabilityPage = availabilityPage;
const { publishPage, minePage } = createPublishPages({ ref, computed, api, shiftHours, colorForType });
workspaceApp.components.PublishPage = publishPage;
workspaceApp.components.MinePage = minePage;
const initialLoading = document.querySelector("#initial-loading");
const loadingMarkup = initialLoading?.innerHTML ?? "";
initialLoading?.remove?.();
if (identityResponse?.ok) {
  const root = createApp({
    template:
      '<Suspense><Workspace /><template #fallback>' + loadingMarkup + '</template></Suspense>',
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
