import test from 'node:test';
import assert from 'node:assert/strict';
import { loadDemo, demoNotice } from '../demo.js';

const respond = (status, body) => async () => ({ ok: status < 400, status, json: async () => body });

test('示範模式：404、連線失敗或格式不符時視為非示範站', async () => {
  assert.equal(await loadDemo(respond(404, { error: 'x' })), null);
  assert.equal(await loadDemo(async () => { throw new TypeError('offline'); }), null);
  assert.equal(await loadDemo(respond(200, { demo: false })), null);
  assert.equal(await loadDemo(async () => ({ ok: true, json: async () => { throw new SyntaxError(); } })), null);
});

test('示範模式：開啟時回傳帳號，提示文字帶入重置間隔', async () => {
  const demo = await loadDemo(respond(200, { demo: true, reset_minutes: 30, accounts: [{ email: 'manager@test.com', role: 'manager', label: '排班管理者' }], password: null }));
  assert.equal(demo.accounts[0].email, 'manager@test.com');
  assert.equal(demoNotice(demo), '這是示範環境，資料每 30 分鐘重置；請勿輸入真實資料。');
  assert.equal(demoNotice({ reset_minutes: 'x' }), '這是示範環境，資料每 60 分鐘重置；請勿輸入真實資料。');
});
