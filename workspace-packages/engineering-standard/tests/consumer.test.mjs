import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, readFile, writeFile, rm, mkdir, symlink } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { syncConsumer } from '../scripts/sync-consumer.mjs';
import { verifyStandard } from '../consumer/check-standard.mjs';

test('專案內快照可獨立驗證、重複同步並偵測內容偏離', async () => {
  const root = await mkdtemp(join(tmpdir(), 'standard-consumer-'));
  try {
    await syncConsumer(root);
    await verifyStandard(root);
    await syncConsumer(root);
    await writeFile(join(root, 'docs/engineering.md'), '自行修改');
    await assert.rejects(verifyStandard(root), /偏離/);
    await assert.rejects(syncConsumer(root), /拒絕覆蓋/);
    assert.equal(await readFile(join(root, 'docs/engineering.md'), 'utf8'), '自行修改');
  } finally { await rm(root, { recursive: true, force: true }); }
});

test('拒絕經符號連結寫入外部目錄，且失敗前不產生鎖定檔', async () => {
  const root = await mkdtemp(join(tmpdir(), 'standard-symlink-'));
  const outside = await mkdtemp(join(tmpdir(), 'standard-outside-'));
  try {
    await symlink(outside, join(root, 'docs'));
    await assert.rejects(syncConsumer(root), /符號連結/);
    await assert.rejects(readFile(join(root, 'engineering-standard.lock.json')), { code: 'ENOENT' });
    await assert.rejects(readFile(join(outside, 'engineering.md')), { code: 'ENOENT' });
  } finally { await rm(root, { recursive: true, force: true }); await rm(outside, { recursive: true, force: true }); }
});

test('拒絕覆寫既有專案文件，保留原有內容', async () => {
  const root = await mkdtemp(join(tmpdir(), 'standard-existing-'));
  try {
    await mkdir(join(root, 'docs'));
    await writeFile(join(root, 'docs/engineering.md'), '既有規範');
    await assert.rejects(syncConsumer(root), /拒絕覆蓋/);
    assert.equal(await readFile(join(root, 'docs/engineering.md'), 'utf8'), '既有規範');
    await assert.rejects(readFile(join(root, 'engineering-standard.lock.json')), { code: 'ENOENT' });
  } finally { await rm(root, { recursive: true, force: true }); }
});

test('空白或缺少核心項目的鎖定清單不可通過', async () => {
  const root = await mkdtemp(join(tmpdir(), 'standard-incomplete-'));
  try {
    await syncConsumer(root);
    const file = join(root, 'engineering-standard.lock.json');
    const lock = JSON.parse(await readFile(file, 'utf8'));
    await writeFile(file, JSON.stringify({...lock, files: {}}));
    await assert.rejects(verifyStandard(root), /核心/);
    delete lock.files['docs/engineering.md'];
    await writeFile(file, JSON.stringify(lock));
    await assert.rejects(verifyStandard(root), /核心/);
  } finally { await rm(root, {recursive: true, force: true}); }
});

async function apiFixture(run) {
  const root = await mkdtemp(join(tmpdir(), 'standard-api-'));
  try {
    const lock = await syncConsumer(root);
    const declare = async api => writeFile(join(root, 'engineering-standard.lock.json'), JSON.stringify({...lock, api}));
    await run(root, declare);
  } finally { await rm(root, {recursive: true, force: true}); }
}

test('OpenAPI 3.1 通過，重複同步保留 API 宣告', async () => apiFixture(async (root, declare) => {
  await mkdir(join(root, 'docs/api'));
  await writeFile(join(root, 'docs/api/openapi.json'), JSON.stringify({openapi: '3.1.0', paths: {}}));
  await declare({openapi: 'docs/api/openapi.json'});
  await verifyStandard(root);
  await syncConsumer(root);
  const lock = JSON.parse(await readFile(join(root, 'engineering-standard.lock.json'), 'utf8'));
  assert.deepEqual(lock.api, {openapi: 'docs/api/openapi.json'});
  await verifyStandard(root);
}));

test('無 JSON API 宣告通過且同步保留', async () => apiFixture(async (root, declare) => {
  await declare({none: true});
  await verifyStandard(root);
  const lock = await syncConsumer(root);
  assert.deepEqual(lock.api, {none: true});
  await verifyStandard(root);
}));

test('拒絕不存在的 OpenAPI 檔案', async () => apiFixture(async (root, declare) => {
  await declare({openapi: 'missing.json'});
  await assert.rejects(verifyStandard(root), /API 契約檔案不存在/);
}));

test('拒絕 OpenAPI 3.0.x', async () => apiFixture(async (root, declare) => {
  await writeFile(join(root, 'api.json'), JSON.stringify({openapi: '3.0.3', paths: {}}));
  await declare({openapi: 'api.json'});
  await assert.rejects(verifyStandard(root), /版本必須為 3\.1\.x/);
}));

test('拒絕損壞的 JSON', async () => apiFixture(async (root, declare) => {
  await writeFile(join(root, 'api.json'), '{');
  await declare({openapi: 'api.json'});
  await assert.rejects(verifyStandard(root), /不是有效的 JSON/);
}));

test('拒絕越界、絕對路徑與指向外部的符號連結', async () => apiFixture(async (root, declare) => {
  await declare({openapi: '../outside.json'});
  await assert.rejects(verifyStandard(root), /不可超出專案範圍/);
  await declare({openapi: join(root, 'api.json')});
  await assert.rejects(verifyStandard(root), /相對路徑/);
  const outside = await mkdtemp(join(tmpdir(), 'standard-api-outside-'));
  try {
    await writeFile(join(outside, 'api.json'), JSON.stringify({openapi: '3.1.0', paths: {}}));
    await symlink(join(outside, 'api.json'), join(root, 'api.json'));
    await declare({openapi: 'api.json'});
    await assert.rejects(verifyStandard(root), /不可超出專案範圍/);
  } finally { await rm(outside, {recursive: true, force: true}); }
}));

test('拒絕錯誤的 API 宣告與非物件 paths', async () => apiFixture(async (root, declare) => {
  for (const api of [null, [], {}, {none: false}, {openapi: ''}, {openapi: 42}, {none: true, openapi: 'api.json'}, {other: true}]) {
    await declare(api);
    await assert.rejects(verifyStandard(root), /宣告格式錯誤/);
  }
  await declare({openapi: 'api.json'});
  for (const paths of [null, [], 'invalid', 1]) {
    await writeFile(join(root, 'api.json'), JSON.stringify({openapi: '3.1.1', paths}));
    await assert.rejects(verifyStandard(root), /paths 必須為物件/);
  }
}));
