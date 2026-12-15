import {createApp, ref} from '/vue.js';
import {registerUi, stateContent} from './ui.js';
import {toggleTheme} from './theme.js';
const requestedTheme = new URLSearchParams(location.search).get('theme');
if (!['light','dark'].includes(requestedTheme)) {
  document.body.innerHTML = '<h1>淺色與深色元件對照</h1><div class="ui-theme-pair"><iframe title="淺色元件展示" src="/ui-kit.html?theme=light"></iframe><iframe title="深色元件展示" src="/ui-kit.html?theme=dark"></iframe></div>';
} else {
  document.documentElement.dataset.theme = requestedTheme;
registerUi(createApp({setup(){
  const theme = ref(document.documentElement.dataset.theme);
  return {
    expandedSidebars:ref([]),name:ref('陳星禾'),query:ref(''),view:ref('week'),tab:ref('skills'),page:ref('週班表'),mobile:ref('班表'),staffMobile:ref('班表'),notice:ref(''),
    views:[{value:'week',label:'週班表'},{value:'slot',label:'時段'}],
    tabs:[{value:'skills',label:'職別與技能'},{value:'basic',label:'基本資料'},{value:'store',label:'門市與薪資'}],
    columns:[{key:'name',label:'員工'},{key:'today',label:'今天'},{key:'next',label:'明天'}],rows:[{name:'陳星禾',today:'早班',next:'休假'}],
    states:['normal','hover','focus','disabled','error','loading'],
    stateLabels:{normal:'一般',hover:'hover',focus:'focus',disabled:'停用',error:'錯誤（適用於輸入與回饋）',loading:'載入中'},
    kinds:Object.keys(stateContent),
    toggleTheme(){toggleTheme();theme.value=document.documentElement.dataset.theme;},themeLabel:()=>theme.value==='dark'?'深色':'淺色',
  };
}})).mount('#kit');

}
