import test from 'node:test';
import assert from 'node:assert/strict';
import {headings,checkPr} from '../scripts/policy.mjs';
const body=headings.map((h,i)=>`## ${i+1}. ${h}\n\n${i===0?'作為工程師，我希望有一致規範，以便交接時不用猜測。':i===4?'任務編號：STD-S001。':'已說明具體修改與檢查結果。'}`).join('\n\n');
const title='feat(STD-S001): 建立工程規範';
test('接受五段式且使用者故事與任務一致的 PR',()=>assert.deepEqual(checkPr(title,body),[]));
test('拒絕多段、錯序、缺少使用者故事與不同任務',()=>{
  for(const invalid of [body+'\n## 6. 其他\n內容',body.replace('## 2. 修改內容（Changes）','## 2. 其他'),body.replace('作為工程師','我是工程師'),body.replace('任務編號：STD-S001','任務編號：STD-S002')]) assert.ok(checkPr(title,invalid).length);
});
test('拒絕範本占位、缺少任務、非允許類型與空段落',()=>{
  assert.ok(checkPr(title,body.replace('作為工程師','作為【角色】')).length);
  assert.ok(checkPr('feat: 更新',body).length);
  assert.ok(checkPr('other(STD-S001): 更新規範',body).length);
  assert.ok(checkPr(title,body.replace('已說明具體修改與檢查結果。','')).length);
});
