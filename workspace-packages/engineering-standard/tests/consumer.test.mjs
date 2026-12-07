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
