import test from 'node:test';
import {execFileSync} from 'node:child_process';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createSSRApp} from 'vue';
import {renderToString} from 'vue/server-renderer';
import {components,registerUi,moveSelection,stateContent,UiDialog} from '../ui.js';
const render = (template,data={})=>renderToString(registerUi(createSSRApp({template,data:()=>data})));
test('按鈕載入與停用防重複操作；圖示有名稱',async()=>{
  const html=await render('<ui-button loading variant="primary">儲存</ui-button><ui-button variant="icon" label="選單"><ui-icon name="menu" /></ui-button>');
  assert.match(html,/disabled aria-busy="true"/);assert.match(html,/aria-label="選單"/);
  for(const variant of ['primary','secondary','icon'])assert.match(await render(`<ui-button variant="${variant}" disabled>操作</ui-button>`),/disabled/);
});
test('輸入框傳值、搜尋語意與錯誤說明連結',async()=>{
  const html=await render('<ui-input id="name" label="姓名" model-value="陳星禾" error="請填姓名"/><ui-input id="search" label="搜尋" search disabled/>');
  assert.match(html,/for="name"/);assert.match(html,/value="陳星禾"/);assert.match(html,/aria-invalid="true" aria-describedby="name-error"/);assert.match(html,/id="name-error"/);assert.match(html,/type="search"[^>]*disabled/);
  assert.ok(components.UiInput.emits.includes('update:modelValue'));
  assert.match(await render('<ui-input id="valid" label="姓名"/>'),/aria-invalid="false"/);
});
test('切換鍵盤循環、Home End、跳過停用與全停用',()=>{
  const items=[{value:'a'},{value:'b',disabled:true},{value:'c'}];
  let selected,focused,prevented=0;
  const event=key=>({key,preventDefault(){prevented++;},currentTarget:{querySelectorAll(){return [0,1].map(i=>({focus(){focused=i;}}));}}});
  for(const [key,current,expected,index] of [['ArrowRight','a','c',1],['ArrowRight','c','a',0],['ArrowLeft','a','c',1],['Home','c','a',0],['End','a','c',1]]){
    moveSelection(event(key),items,current,v=>selected=v);assert.equal(selected,expected);assert.equal(focused,index);
  }
  moveSelection(event('Enter'),items,'a',()=>assert.fail());
  moveSelection(event('End'),[],'a',()=>assert.fail());assert.equal(prevented,5);
});
test('切換選取狀態、表格今日與非色彩標籤',async()=>{
  const html=await render('<ui-tabs :items="items" model-value="a" label="檢視"/><ui-table label="班表" :columns="columns" :rows="rows" today="today"/><ui-badge tone="danger">！缺人</ui-badge>',{items:[{value:'a',label:'週'},{value:'b',label:'日',disabled:true}],columns:[{key:'today',label:'今日'}],rows:[{today:'早班'}]});
  assert.match(html,/aria-pressed="true"/);assert.match(html,/scope="col" class="ui-today"/);assert.match(html,/！缺人/);assert.match(html,/<caption>班表/);
});
test('原生對話框開啟、關閉及焦點歸還',()=>{
  const calls=[];globalThis.document={activeElement:{focus(){calls.push('focus');}}};
  const context={$refs:{dialog:{showModal(){calls.push('open');},close(){calls.push('close');}}},$emit:event=>calls.push(event)};
  UiDialog.methods.open.call(context);UiDialog.methods.close.call(context);UiDialog.methods.closed.call(context);
  assert.deepEqual(calls,['open','close','focus','close']);
});
test('所有狀態頁有標題說明與適用下一步，載入不提供動作',async()=>{
  for(const [kind,content] of Object.entries(stateContent)){
    const html=await render(`<ui-state kind="${kind}"/>`);
    assert.ok(html.includes(content[1]));assert.ok(html.includes(content[2]));
    if(content[3])assert.ok(html.includes(content[3]));else assert.match(html,/role="status" aria-busy="true"/);
  }
});
const tokens=await readFile(new URL('../tokens.css',import.meta.url),'utf8');
const themeTokens=dark=>{
  const values={};
  for(const block of tokens.matchAll(/:root(\[data-theme="dark"\])?\s*\{([^}]+)\}/g)){
    if(block[1]&&!dark)continue;
    for(const [,key,value] of block[2].matchAll(/(--ac-[\w-]+):\s*([^;]+);/g))values[key]=value.trim();
  }
  const resolve=key=>values[key]?.startsWith('var(')?resolve(values[key].slice(4,-1)):values[key];return resolve;
};
function luminance(hex){const rgb=hex.replace('#','').match(/../g).slice(0,3).map(v=>parseInt(v,16)/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4);return rgb[0]*.2126+rgb[1]*.7152+rgb[2]*.0722;}
function contrast(a,b){const x=luminance(a),y=luminance(b);return (Math.max(x,y)+.05)/(Math.min(x,y)+.05);}
test('淺深色語意文字、停用與焦點符合對比要求',()=>{
  for(const dark of [false,true]){
    const t=themeTokens(dark);
    for(const [fg,bg] of [['text','surface'],['muted','surface'],['muted','bg'],['muted','track'],['on-primary','primary'],['brand-text','staff-avatar'],['success','success-bg'],['warning','amber-bg'],['danger','danger-bg'],['info-text','info-bg'],['brand-text','staff-selected'],['text','today']]){
      const ratio=contrast(t('--ac-'+fg),t('--ac-'+bg));assert.ok(ratio>=4.5,`${dark?'深':'淺'} ${fg}/${bg}: ${ratio}`);
    }
    assert.ok(contrast(t('--ac-focus-color'),t('--ac-surface'))>=3);
    for (const [key,light] of [['logo-m1','#FFD166'],['logo-m2','#7FD3A0'],['logo-m3','#C3BCFA']])assert.equal(t('--ac-'+key),dark?'#141833':light);
    assert.equal(t('--ac-warning'),dark?'#FFD978':'#6E4A00');
    assert.equal(t('--ac-info-bg'),dark?'#29244F':'#E6E3FD');
    assert.equal(t('--ac-border'),dark?'rgba(255,255,255,.1)':'#DFE4EF');
    for(const size of [11,12,13,14,15,16,17,20,22,24,26,30])assert.equal(t('--ac-f'+size),size+'px');
  }
});
test('元件樣式不含色碼，展示涵蓋所有元件與六種狀態',async()=>{
  const css=await readFile(new URL('../ui.css',import.meta.url),'utf8');assert.doesNotMatch(css,/#[\da-f]{3,8}\b|rgba?\(/i);
  const html=await readFile(new URL('../ui-kit.html',import.meta.url),'utf8');
  for(const name of Object.keys(components))assert.ok(html.includes(name.replace(/[A-Z]/g,m=>'-'+m.toLowerCase()).slice(1)),name);
  const js=await readFile(new URL('../ui-kit.js',import.meta.url),'utf8');
  assert.match(js,/'normal','hover','focus','disabled','error','loading'/);assert.match(js,/theme=light/);assert.match(js,/theme=dark/);
});
test('展示頁經實際 HTML 解析後完整渲染；自閉合退化會遺失元件',async()=>{
  const html=await readFile(new URL('../ui-kit.html',import.meta.url),'utf8');
  const template=html.split('<main id="kit" class="ui-kit" v-cloak>')[1].split('</main>')[0];
  const parse=source=>JSON.parse(execFileSync('python3',[new URL('./parse-ui-html.py',import.meta.url).pathname],{input:source,encoding:'utf8'}));
  const data={
    expandedSidebars:[],toggleTheme(){},themeLabel:()=> '淺色',name:'示範',query:'',view:'week',tab:'skills',page:'週班表',mobile:'班表',staffMobile:'班表',notice:'',
    views:[{value:'week',label:'週班表'}],tabs:[{value:'skills',label:'職別與技能'}],columns:[{key:'today',label:'今天'}],rows:[{today:'早班'}],
    states:['normal','hover','focus','disabled','error','loading'],stateLabels:{normal:'一般',hover:'hover',focus:'focus',disabled:'停用',error:'錯誤',loading:'載入中'},kinds:Object.keys(stateContent),
  };
  const output=await render(parse(template),data);
  for(const [pattern,count] of [[/class="ui-field"/g,12],[/type="search"/g,6],[/class="ui-tabs/g,12],[/class="ui-avatar"/g,12],[/class="ui-card"/g,6],[/class="ui-table"/g,6],[/class="ui-sidebar"/g,6],[/class="ui-topbar"/g,6],[/class="ui-mobile-nav"/g,12],[/class="ui-state /g,96],[/class="ui-badge /g,35]])assert.equal((output.match(pattern)||[]).length,count,String(pattern));
  const broken=template.replace(/<ui-input([^>]+)><\/ui-input>/g,'<ui-input$1/>');
  const regression=await render(parse(broken),data);
  assert.equal((regression.match(/type="search"/g)||[]).length,0,'證明測試能抓到原本被吞掉的搜尋框');
  assert.equal((output.match(/class="ui-dialog"/g)||[]).length,6);
  for(const state of ['normal','hover','focus','disabled','error','loading'])assert.ok(output.includes(`data-preview="${state}"`));
  assert.ok(output.includes('請填寫姓名。'));assert.ok(output.includes('系統維護中'));
});

test('導覽七項、雙按鈕與錯誤代碼契約',async()=>{
  const html=await render('<ui-sidebar model-value="員工"></ui-sidebar><ui-dialog title="逾時" primary-label="重新登入" secondary-label="登出"></ui-dialog>');
  assert.doesNotMatch(html,/排班規則/);
  assert.equal((html.match(/class="ui-lucide ui-nav-icon"/g)||[]).length,7);
  assert.match(html,/E-001 · 店長／信義店/);
  assert.match(html,/登出/);assert.match(html,/重新登入/);
  for(const kind of Object.keys(stateContent)){
    const state=await render(`<ui-state kind="${kind}"></ui-state>`);
    assert.equal((state.match(/<button/g)||[]).length,kind==='loading'?0:2);
    if(['404','500','403','timeout'].includes(kind))assert.match(state,/錯誤代碼/);
    const banner=await render(`<ui-state kind="${kind}" banner></ui-state>`);
    assert.equal((banner.match(/<button/g)||[]).length,kind==='loading'?0:1);
  }
});


test('側欄七項皆為繼承文字色的 SVG 線條圖示，沒有文字符號',async()=>{
  for(const disabled of [false,true]){
    const html=await render(`<ui-sidebar model-value="員工" ${disabled?'disabled':''}></ui-sidebar>`);
    const nav=html.match(/<nav aria-label="主要導覽">([\s\S]*?)<\/nav>/)[1];
    const icons=[...nav.matchAll(/<svg ([^>]+)>([\s\S]*?)<\/svg>/g)];
    assert.equal(icons.length,7);
    assert.equal((nav.match(/<button/g)||[]).length,7);
    for(const [,attributes,content] of icons){
      for(const attribute of ['width="20"','height="20"','viewBox="0 0 24 24"','stroke-width="1.8"','stroke="currentColor"','fill="none"','aria-hidden="true"'])assert.ok(attributes.includes(attribute),attribute);
      assert.match(content,/<path d="[^"]+"/);
      assert.doesNotMatch(content,/<text/);
    }
    assert.doesNotMatch(nav,/[▦♙✓◷▥⌂⚙◇]/);
    assert.match(nav,/aria-current="page"/);
  }
});
test('手機導覽依角色提供指定圖示；展示排版與提示列大小',async()=>{
  for(const [audience,expected] of [['manager',['calendar','check','chart-column','menu']],['staff',['calendar','arrow-right-left','clock','user-circle']]]){
    const html=await render(`<ui-mobile-nav audience="${audience}"></ui-mobile-nav>`);
    assert.equal((html.match(/<svg /g)||[]).length,4);
    const {iconNodes}=await import('../ui.js');
    for(const name of expected) for(const node of iconNodes[name]) for(const value of Object.values(node.attrs)) assert.ok(html.includes(value));
  }
  const css=await readFile(new URL('../ui.css',import.meta.url),'utf8');
  assert.match(css,/\.ui-mobile-nav \{ position:fixed;/);
  assert.match(css,/\.ui-kit \.ui-mobile-nav \{ position:static; \}/);
  assert.match(css,/\.ui-banner \.ui-state-icon \{[^}]*font-size:var\(--ac-f20\)/);
});
