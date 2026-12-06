import {createApp,ref,watch,nextTick} from '/vue.js';
createApp({setup(){
 const shiftText=ref('day-1,2026-12-07,1\nday-2,2026-12-08,1');
 const workerText=ref('worker-a,1,day-1 day-2\nworker-b,1,day-1 day-2');
 const result=ref(null),error=ref(''),notice=ref(''),busy=ref(false);let solvedInput=null;
 watch([shiftText,workerText],()=>{result.value=null;solvedInput=null;notice.value='';});
 function parse(){const rows=text=>text.trim().split('\n').map(line=>line.split(',').map(v=>v.trim()));const integer=value=>{if(!/^\d+$/.test(value))throw Error('需求人數與班數上限須為非負整數。');return Number(value);};return {shifts:rows(shiftText.value).map(([id,date,demand,...extra])=>{if(extra.length||!demand)throw Error('班別每行須有三個欄位。');return {id,date,demand:integer(demand)};}),workers:rows(workerText.value).map(([id,max,available,...extra])=>{if(extra.length||!max||available===undefined)throw Error('人員每行須有三個欄位。');return {id,max_shifts:integer(max),available:available.split(/\s+/).filter(Boolean)};})};}
 async function solve(){if(busy.value)return;error.value='';notice.value='';result.value=null;solvedInput=null;busy.value=true;try{const payload=parse();const response=await fetch('/api/schedules/solve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(10000)});const value=await response.json();if(!response.ok)throw Error(value.error||'求解失敗。');result.value=value;solvedInput={shiftText:shiftText.value,workerText:workerText.value};}catch(cause){error.value=cause.message||'連線失敗，請保留需求後重試。';}finally{busy.value=false;}}
 function save(){error.value='';try{if(!solvedInput||result.value?.status!=='feasible')throw Error();localStorage.setItem('shiftflow-schedule-v1',JSON.stringify(solvedInput));notice.value='需求已保存；載入時會重新求解，避免沿用遭修改或過期的結果。';}catch{error.value='無法保存，請確認瀏覽器儲存空間。';}}
 async function restore(){error.value='';notice.value='';try{const value=JSON.parse(localStorage.getItem('shiftflow-schedule-v1'));if(typeof value?.shiftText!=='string'||typeof value?.workerText!=='string')throw Error();shiftText.value=value.shiftText;workerText.value=value.workerText;await nextTick();await solve();}catch{error.value='找不到有效的已保存需求。';}}
 return {shiftText,workerText,result,error,notice,busy,solve,save,restore};
}}).mount('#app');
