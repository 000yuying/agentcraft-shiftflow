import {test} from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp, mkdir, writeFile, rm, symlink} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {spawnSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
const checker=fileURLToPath(new URL('../quality/php-architecture.php',import.meta.url));
async function fixture(run) {
  const root=await mkdtemp(join(tmpdir(),'agentcraft-architecture-'));
  try {
    for(const name of ['Domain','Services'])await mkdir(join(root,name));
    const config={schemaVersion:1,modules:[
      {name:'domain',path:'Domain',namespace:'App\\Domain',allow:[],forbid:['Illuminate','App\\Models']},
      {name:'application',path:'Services',namespace:'App\\Services',allow:['domain'],forbid:[]},
    ]};
    await writeFile(join(root,'architecture.json'),JSON.stringify(config));
    const check=()=>{const result=spawnSync('php',[checker,root,'architecture.json'],{encoding:'utf8'});if(result.error)throw result.error;return {exit:result.status,...JSON.parse(result.stdout)};};
    await run(root,check,config);
  } finally {await rm(root,{recursive:true,force:true});}
}
test('解析原始碼但不執行；註解及字串不形成依賴',async()=>fixture(async(root,check)=>{
  await writeFile(join(root,'Domain','Rule.php'),'<?php namespace App\\Domain; // Illuminate\\Database\nthrow new \\RuntimeException("不應執行"); class Rule {const NOTE="App\\\\Models\\\\Task";}');
  await writeFile(join(root,'Services','Action.php'),'<?php namespace App\\Services; use App\\Domain\\Rule; class Action {}');
  const report=check();assert.equal(report.exit,0);assert.equal(report.checkedFiles,2);assert.deepEqual(report.dependencies,{application:{domain:true}});
}));
test('拒絕核心依賴 ORM 與反向依賴，提供相對檔案及行號',async()=>fixture(async(root,check)=>{
  await writeFile(join(root,'Domain','Rule.php'),'<?php namespace App\\Domain;\nuse Illuminate\\Database\\Eloquent\\Model;\nuse App\\Services\\Action; class Rule {}');
  const report=check();assert.equal(report.exit,1);assert.ok(report.violations.some(v=>v.rule==='forbidden-dependency'&&v.file==='Domain/Rule.php'&&v.line===2));assert.ok(report.violations.some(v=>v.rule==='layer-direction'));
}));
test('允許清單也不能放行實際模組循環',async()=>fixture(async(root,check,config)=>{
  config.modules[0].allow=['application'];await writeFile(join(root,'architecture.json'),JSON.stringify(config));
  await writeFile(join(root,'Domain','Rule.php'),'<?php namespace App\\Domain; use App\\Services\\Action; class Rule {}');
  await writeFile(join(root,'Services','Action.php'),'<?php namespace App\\Services; use App\\Domain\\Rule; class Action {}');
  assert.ok(check().violations.some(v=>v.rule==='module-cycle'));
}));
test('語法錯誤、偽裝命名空間及符號連結不得通過',async()=>fixture(async(root,check)=>{
  await writeFile(join(root,'Domain','Invalid.php'),'<?php syntax error!');
  await writeFile(join(root,'Services','Wrong.php'),'<?php namespace Other; class Wrong {}');
  await symlink(join(root,'Domain','Invalid.php'),join(root,'Domain','Alias.php'));
  const report=check();assert.equal(report.exit,1);for(const rule of ['syntax','namespace-owner','symlink'])assert.ok(report.violations.some(v=>v.rule===rule));
}));
test('缺少或越界設定是檢查錯誤，不能輸出通過',async()=>fixture(async(root,check,config)=>{
  config.modules[0].path='../';await writeFile(join(root,'architecture.json'),JSON.stringify(config));
  assert.equal(check().exit,2);
}));

test('空白範圍、重複模組及經由連結的設定不會假通過',async()=>fixture(async(root,check,config)=>{
  assert.equal(check().exit,2);
  await writeFile(join(root,'real.json'),JSON.stringify(config));
  await rm(join(root,'architecture.json'));
  await symlink(join(root,'real.json'),join(root,'architecture.json'));
  assert.equal(check().exit,2);
  await rm(join(root,'architecture.json'));
  config.modules[1].namespace=config.modules[0].namespace;
  await writeFile(join(root,'architecture.json'),JSON.stringify(config));
  assert.equal(check().exit,2);
}));
