// CI 範圍判斷與總檢查。不確定的檔案一律當成需要完整檢查。
import {appendFileSync, readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {pathToFileURL} from 'node:url';

const isDoc = path => /^docs\/.+\.(md|png|jpe?g|webp|svg)$/.test(path) || /^[^/]+\.md$/.test(path);
const isSpike = path => path.startsWith('spikes/') || path.startsWith('.github/workflows/') || path.startsWith('scripts/ci-scope');

// 只有「全部都是文件」的 PR 才略過程式測試；推送到 develop、main 與手動執行一律完整檢查。
export function decide({event, draft, files}) {
  if (event !== 'pull_request') return {code: true, spike: true};
  if (draft) return {code: false, spike: false};
  if (!files?.length) return {code: true, spike: true};
  return {code: files.some(path => !isDoc(path)), spike: files.some(isSpike)};
}

export function gateErrors({event, draft, needs}) {
  const errors = [];
  const expect = (job, wanted) => {
    const actual = needs[job]?.result ?? '不存在';
    if (actual !== wanted) errors.push(`${job}：應為 ${wanted}，實際為 ${actual}`);
  };
  expect('scope', 'success');
  expect('standard', 'success');
  const {code, spike} = needs.scope?.outputs ?? {};
  for (const [name, value] of Object.entries({code, spike})) {
    if (value !== 'true' && value !== 'false') errors.push(`scope 沒有輸出 ${name}`);
  }
  const pull = event === 'pull_request';
  if (!pull && (code !== 'true' || spike !== 'true')) errors.push('非 PR 必須完整檢查');
  if (pull && draft && (code === 'true' || spike === 'true')) errors.push('草稿只應執行輕量檢查');
  expect('backend', code === 'true' ? 'success' : 'skipped');
  expect('image', pull && code === 'true' ? 'success' : 'skipped');
  expect('spike', spike === 'true' ? 'success' : 'skipped');
  return errors;
}

export function testSummary(xml) {
  let total = 0, skipped = 0;
  for (const [tag] of xml.matchAll(/<testsuite\s[^>]*>/g)) {
    total += Number(/\stests="(\d+)"/.exec(tag)?.[1] ?? 0);
    skipped += Number(/\sskipped="(\d+)"/.exec(tag)?.[1] ?? 0);
  }
  return {total, skipped, ok: total > 0 && skipped === 0};
}

function main([mode, file]) {
  const {EVENT: event, DRAFT, BASE} = process.env;
  const draft = DRAFT === 'true';
  if (mode === 'scope') {
    const files = event === 'pull_request'
      ? execFileSync('git', ['diff', '--no-renames', '--name-only', '-z', `${BASE}...HEAD`], {encoding: 'utf8'}).split('\0').filter(Boolean)
      : [];
    const result = decide({event, draft, files});
    console.log(`變更 ${files.length} 個檔案；程式測試：${result.code}；試作：${result.spike}`);
    if (process.env.GITHUB_OUTPUT) appendFileSync(process.env.GITHUB_OUTPUT, `code=${result.code}\nspike=${result.spike}\n`);
  } else if (mode === 'gate') {
    const errors = gateErrors({event, draft, needs: JSON.parse(process.env.NEEDS)});
    if (errors.length) { console.error(errors.join('\n')); process.exitCode = 1; }
    else console.log('該執行的檢查都已通過');
  } else if (mode === 'tests') {
    const {total, skipped, ok} = testSummary(readFileSync(file, 'utf8'));
    console.log(`測試 ${total} 項，略過 ${skipped} 項`);
    if (!ok) { console.error('有測試被略過，或沒有執行任何測試'); process.exitCode = 1; }
  } else throw new Error('用法：ci-scope.mjs scope|gate|tests');
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) main(process.argv.slice(2));
