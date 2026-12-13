import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const html = readFileSync(new URL('../login.html', import.meta.url), 'utf8');
const script = html.match(/<script type="module">([\s\S]*?)<\/script>/)[1].replace(/import [^;]*;/g, '');

// 執行實際登入腳本，檢查送出中的狀態與伺服器回應處理。
test('登入失敗保留帳號、清空密碼、聚焦密碼並區分中文錯誤', async () => {
  let submit;
  let resolveResponse;
  let rejectResponse;
  let focused;
  const button = { setAttribute() {}, removeAttribute() {} };
  const alert = { hidden: false };
  const message = { textContent: '舊訊息' };
  const password = { value: '', focus() { focused = 'password'; } };
  const form = { addEventListener(_, fn) { submit = fn; }, querySelector: s => s === 'button' ? button : alert };
  const elements = { form, '#theme': { addEventListener() {} }, '#login-error': message, '#username': { value: 'account' }, '#password': password };
  runInNewContext(script, {
    toggleTheme() {}, loadDemo: async () => null, showDemoBanner() {}, showDemoAccounts() {}, document: { querySelector: s => elements[s] },
    fetch: () => new Promise((resolve, reject) => { resolveResponse = resolve; rejectResponse = reject; }),
    location: { replace() { assert.fail('錯誤回應不可導頁'); } },
  });
  for (const [response, expected] of [
    [{ ok: false, status: 401 }, '帳號或密碼不正確，請重新輸入。'],
    [{ ok: false, status: 429, json: async () => ({ error: '嘗試次數過多，請 45 秒後再試。' }) }, '請求太頻繁，請 45 秒後再試。'],
    [{ ok: false, status: 429, json: async () => { throw new SyntaxError(); } }, '請求太頻繁，請稍後再試。'],
    [{ ok: false, status: 429, json: async () => ({}) }, '請求太頻繁，請稍後再試。'],
    [{ ok: false, status: 503 }, '伺服器無回應，請稍後再試。'],
    [null, '伺服器無回應，請檢查連線後再試。'],
    [{ ok: false, status: 403 }, '登入失敗，請稍後再試。'],
  ]) {
    password.value = 'test-password';
    focused = null;
    const pending = submit({ preventDefault() {} });
    assert.equal(message.textContent, '');
    assert.equal(alert.hidden, true);
    assert.equal(button.disabled, true);
    if (response) resolveResponse(response);
    else rejectResponse(new TypeError("Failed to fetch"));
    await pending;
    assert.equal(alert.hidden, false);
    assert.equal(message.textContent, expected);
    assert.equal(button.disabled, false);
    assert.equal(password.value, '');
    assert.equal(elements['#username'].value, 'account');
    assert.equal(focused, 'password');
  }
});

test('無 JavaScript 時仍使用 POST，錯誤框含圖示及 danger 背景邊框', () => {
  assert.match(html, /<form method="post" action="\/api\/auth\/login">/);
  assert.match(html, /role="alert" hidden><span aria-hidden="true">⚠/);
  const css = readFileSync(new URL('../app.css', import.meta.url), 'utf8');
  assert.match(css, /background: var\(--ac-danger-bg\)/);
  assert.match(css, /border: var\(--ac-line\) solid var\(--ac-danger\)/);
});

test('登入表單下方提供管理者帳號與密碼重設說明', () => {
  assert.match(html, /<\/form>\s*<p class="login-help">請使用管理者建立的帳號登入；忘記密碼或無法登入，請聯絡管理者重設。<\/p>/);
});
