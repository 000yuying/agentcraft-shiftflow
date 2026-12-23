import test from 'node:test';
import assert from 'node:assert/strict';
import {decide, gateErrors, testSummary} from './ci-scope.mjs';

const pr = (files, draft = false) => decide({event: 'pull_request', draft, files});
const needs = (code, spike, results = {}) => ({
  scope: {result: 'success', outputs: {code: String(code), spike: String(spike)}},
  ...Object.fromEntries(Object.entries({standard: 'success', backend: 'skipped', image: 'skipped', spike: 'skipped', ...results}).map(([k, result]) => [k, {result}])),
});

test('只有文件時略過程式測試', () => {
  assert.deepEqual(pr(['README.md', 'docs/ai/a.md', 'docs/images/a.png']), {code: false, spike: false});
});
test('混到程式、設定、套件、資料庫或不認得的檔案就完整測試', () => {
  for (const path of ['backend/app/main.py', 'frontend/app.js', 'backend/README.md', 'backend/migrations/a.py', 'frontend/package-lock.json',
    'backend/requirements.lock.txt', 'Dockerfile', '.github/workflows/release.yml', 'docs/a.json', 'docs/a.py', 'postman/a.json', 'new-thing'])
    assert.equal(pr(['README.md', path]).code, true, path);
});
test('試作只在相關檔案變更時執行', () => {
  assert.equal(pr(['backend/app/main.py']).spike, false);
  for (const path of ['spikes/test_solver.py', '.github/workflows/ci.yml', 'scripts/ci-scope.mjs']) assert.equal(pr([path]).spike, true, path);
});
test('推送、手動執行與讀不到變更時完整檢查', () => {
  for (const event of ['push', 'workflow_dispatch']) assert.deepEqual(decide({event, files: []}), {code: true, spike: true});
  assert.deepEqual(pr([]), {code: true, spike: true});
});
test('草稿只跑輕量檢查', () => assert.deepEqual(pr(['backend/app/main.py'], true), {code: false, spike: false}));

test('總檢查：該跑的都通過才放行', () => {
  const pull = {event: 'pull_request', draft: false};
  assert.deepEqual(gateErrors({...pull, needs: needs(true, false, {backend: 'success', image: 'success'})}), []);
  assert.deepEqual(gateErrors({...pull, needs: needs(false, false)}), []);
  assert.deepEqual(gateErrors({event: 'push', draft: false, needs: needs(true, true, {backend: 'success', spike: 'success'})}), []);
  assert.deepEqual(gateErrors({event: 'pull_request', draft: true, needs: needs(false, false)}), []);
});
test('總檢查：略過、失敗、取消或缺少輸出都擋下', () => {
  const pull = {event: 'pull_request', draft: false};
  for (const result of ['skipped', 'failure', 'cancelled'])
    for (const job of ['backend', 'image', 'standard'])
      assert.notDeepEqual(gateErrors({...pull, needs: needs(true, false, {backend: 'success', image: 'success', [job]: result})}), [], `${job} ${result}`);
  assert.notDeepEqual(gateErrors({...pull, needs: {...needs(false, false), scope: {result: 'failure', outputs: {}}}}), []);
  assert.notDeepEqual(gateErrors({...pull, needs: {...needs(false, false), scope: {result: 'success', outputs: {}}}}), []);
  assert.notDeepEqual(gateErrors({event: 'push', draft: false, needs: needs(false, false)}), []);
});
test('測試報告：有略過或沒有測試都不算通過', () => {
  const xml = (tests, skipped) => `<testsuites name="pytest tests"><testsuite name="pytest" errors="0" failures="0" skipped="${skipped}" tests="${tests}" time="1"></testsuite></testsuites>`;
  assert.deepEqual(testSummary(xml(5, 0)), {total: 5, skipped: 0, ok: true});
  assert.equal(testSummary(xml(5, 1)).ok, false);
  assert.equal(testSummary(xml(0, 0)).ok, false);
});
