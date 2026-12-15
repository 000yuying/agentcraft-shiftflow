// 基礎表示元件；不讀寫業務資料，也不呼叫 API。
export const UiButton = {
  props: { variant: {default:'secondary'}, disabled:Boolean, loading:Boolean, label:String },
  template: `<button type="button" class="ui-button" :class="'ui-'+variant" :disabled="disabled||loading" :aria-busy="loading" :aria-label="label"><span v-if="loading" aria-hidden="true">◌ </span><slot /></button>`,
};
export const UiInput = {
  inheritAttrs:false,
  props: { id:{type:String,required:true}, label:{type:String,required:true}, modelValue:String, error:String, disabled:Boolean, search:Boolean },
  emits:['update:modelValue'],
  template:`<label class="ui-field" :for="id"><span>{{label}}</span><span class="ui-input-wrap" :class="{'ui-search':search}"><span v-if="search" aria-hidden="true">⌕</span><input v-bind="$attrs" :id="id" :type="search?'search':'text'" :value="modelValue" :disabled="disabled" :aria-invalid="!!error" :aria-describedby="error?id+'-error':undefined" @input="$emit('update:modelValue',$event.target.value)"></span><span v-if="error" :id="id+'-error'" class="ui-error">{{error}}</span></label>`,
};
export function moveSelection(event, items, current, select) {
  const available = items.filter(item=>!item.disabled);
  if (!available.length) return;
  const index = available.findIndex(item=>item.value===current);
  const keys = {ArrowRight:(index+1)%available.length, ArrowLeft:(index-1+available.length)%available.length, Home:0, End:available.length-1};
  if (!(event.key in keys)) return;
  event.preventDefault();
  select(available[keys[event.key]].value);
  event.currentTarget.querySelectorAll('button:not(:disabled)')[keys[event.key]]?.focus();
}
export const UiTabs = {
  props:{items:{type:Array,required:true},modelValue:String,label:{type:String,required:true},segmented:Boolean,disabled:Boolean},
  emits:['update:modelValue'], methods:{moveSelection},
  // 單一內容區的檢視切換採按鈕群組，避免宣告沒有對應 panel 的 tab 語意。
  template:`<div class="ui-tabs" :class="{'ui-segmented':segmented}" role="group" :aria-label="label" @keydown="moveSelection($event,disabled?[]:items,modelValue,v=>$emit('update:modelValue',v))"><button v-for="item in items" type="button" :disabled="disabled||item.disabled" :aria-pressed="modelValue===item.value" @click="$emit('update:modelValue',item.value)">{{item.label}}</button></div>`,
};
export const UiAvatar = {props:['name'],template:`<span class="ui-avatar" role="img" :aria-label="name">{{Array.from(name||'？')[0]}}</span>`};
export const UiBadge = {props:{tone:{default:'info'}},template:`<span class="ui-badge" :class="'ui-'+tone"><slot /></span>`};
export const UiCard = {template:`<section class="ui-card"><slot /></section>`};
export const UiTable = {
  props:{columns:Array,rows:Array,today:String,label:String},
  template:`<div class="ui-table-scroll" tabindex="0" :aria-label="label"><table class="ui-table"><caption>{{label}}</caption><thead><tr><th v-for="column in columns" scope="col" :class="{'ui-today':column.key===today}">{{column.label}}</th></tr></thead><tbody><tr v-for="(row,i) in rows" :key="i"><td v-for="column in columns" :class="{'ui-today':column.key===today}">{{row[column.key]}}</td></tr></tbody></table></div>`,
};
export const UiDialog = {
  props:{title:String,primaryLabel:String,secondaryLabel:{default:'關閉'}},emits:['close','primary','secondary'],
  methods:{open(){this.trigger=document.activeElement;this.$refs.dialog.showModal();},close(){this.$refs.dialog.close();},closed(){this.trigger?.focus();this.$emit('close');}},
  template:`<dialog ref="dialog" class="ui-dialog" :aria-label="title" @close="closed"><h2>{{title}}</h2><slot /><div class="ui-actions"><ui-button @click="$emit('secondary');close()">{{secondaryLabel}}</ui-button><ui-button v-if="primaryLabel" variant="primary" @click="$emit('primary');close()">{{primaryLabel}}</ui-button></div></dialog>`,
};
export const navigation = ['週班表','員工','申請審核','假勤','工時報表','多店總覽','設定'];
// 自行繪製的 24 × 24 線條路徑，依導覽順序對應。
export const navigationIcons = [
  'M5 5h14a1 1 0 0 1 1 1v14H4V6a1 1 0 0 1 1-1ZM8 3v4m8-4v4M4 10h16M8 14h2m4 0h2m-8 3h2',
  'M10 7a3 3 0 1 1-6 0 3 3 0 0 1 6 0Zm10 1a3 3 0 1 1-6 0 3 3 0 0 1 6 0ZM2 20v-3a5 5 0 0 1 10 0v3m2 0v-3a7 7 0 0 0-1-3.6 5 5 0 0 1 9 3V20',
  'M4 8h16m-4-4 4 4-4 4M20 16H4m4-4-4 4 4 4',
  'M5 19C0 8 10 3 21 3c0 11-5 19-14 14M3 21 16 8',
  'M4 3v18h17M8 17v-6h3v6Zm6 0V6h3v11Z',
  'M3 10 5 4h14l2 6M3 10a3 3 0 0 0 6 0 3 3 0 0 0 6 0 3 3 0 0 0 6 0M5 13v8h14v-8M9 21v-6h6v6',
  'M10 2h4l.6 3 2 1.2 2.8-1 2 3.6-2.2 2v2.4l2.2 2-2 3.6-2.8-1-2 1.2-.6 3h-4l-.6-3-2-1.2-2.8 1-2-3.6 2.2-2v-2.4l-2.2-2 2-3.6 2.8 1 2-1.2.6-3ZM15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0Z',
];
export const UiSidebar = {
  data:()=>({navigationIcons}),props:{items:{default:()=>navigation},modelValue:String,disabled:Boolean,userName:{default:'示範使用者'},userDetail:{default:'E-001 · 店長／信義店'}},emits:['update:modelValue','store'],
  template:`<aside class="ui-sidebar"><strong>ShiftFlow</strong><ui-button class="ui-store" :disabled="disabled" @click="$emit('store')"><span aria-hidden="true">⌂</span> 門市切換<span class="ui-chevron" aria-hidden="true">▾</span></ui-button><nav aria-label="主要導覽"><ui-button v-for="(item,index) in items" :disabled="disabled" :aria-current="modelValue===item?'page':undefined" @click="$emit('update:modelValue',item)"><svg class="ui-nav-icon" width="20" height="20" viewBox="0 0 24 24" stroke-width="1.5" stroke="currentColor" fill="none" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path :d="navigationIcons[index]" /></svg>{{item}}</ui-button></nav><footer><ui-avatar :name="userName" /><span><strong>{{userName}}</strong><small>{{userDetail}}</small></span></footer></aside>`,
};
export const UiTopbar = {template:`<header class="ui-topbar"><slot /></header>`};
export const UiMobileNav = {
  data:()=>({icons:['▦','✓','▤','≡'],staffIcons:['▦','⇄','◷','◉']}),props:{modelValue:String,disabled:Boolean,audience:{default:'manager'}},emits:['update:modelValue'],
  template:`<nav class="ui-mobile-nav" aria-label="手機導覽"><ui-button v-for="(item,index) in (audience==='staff'?['班表','申請','可上班時段','我的']:['班表','審核','報表','更多'])" :disabled="disabled" :aria-current="modelValue===item?'page':undefined" @click="$emit('update:modelValue',item)"><span class="ui-nav-icon" aria-hidden="true">{{(audience==='staff'?staffIcons:icons)[index]}}</span><span>{{item}}</span></ui-button></nav>`,
};
export const stateContent = {
  offline:['⌁','目前離線','連線恢復後即可繼續操作。','重新連線'],
  empty:['◇','尚無資料','新增第一筆資料開始使用。','新增資料'],
  loading:['◌','正在載入','請稍候，正在取得資料。',null],
  timeout:['◷','連線逾時','伺服器尚未回應，請稍後再試。','重試'],
  '404':['？','找不到這個頁面','請確認連結或返回班表。','回到班表'],
  '500':['！','服務暫時無法使用','資料未能載入，請稍後再試。','重試'],
  '403':['⊘','沒有存取權限','請洽管理者確認帳號權限。','回到班表'],
  maintenance:['⚒','系統維護中','維護完成後即可繼續操作。','重新整理'],
};
export const UiState = {
  props:{kind:{default:'empty'},banner:Boolean,disabled:Boolean,secondaryLabel:String},emits:['action','secondary'],computed:{content(){return stateContent[this.kind]||stateContent.empty;}},
  template:`<section class="ui-state" :class="[{'ui-banner':banner},'ui-state-'+kind]" :role="kind==='loading'?'status':undefined" :aria-busy="kind==='loading'"><span class="ui-state-icon" aria-hidden="true">{{content[0]}}</span><div class="ui-state-copy"><h2>{{content[1]}}</h2><p>{{content[2]}}</p><small v-if="['404','500','403','timeout'].includes(kind) && !banner">錯誤代碼 {{kind==='timeout'?'TIMEOUT':kind}}</small></div><div v-if="content[3]" class="ui-actions"><ui-button variant="primary" :disabled="disabled" @click="$emit('action')">{{content[3]}}</ui-button><ui-button v-if="!banner" :disabled="disabled" @click="$emit('secondary')">{{secondaryLabel||(content[3]==='回到班表'?'聯絡管理者':'回到班表')}}</ui-button></div></section>`,
};
export const components = {UiButton,UiInput,UiTabs,UiAvatar,UiBadge,UiCard,UiTable,UiDialog,UiSidebar,UiTopbar,UiMobileNav,UiState};
export function registerUi(app){for(const [name,component] of Object.entries(components))app.component(name,component);return app;}
