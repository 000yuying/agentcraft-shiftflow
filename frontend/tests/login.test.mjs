import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { runInNewContext } from 'node:vm';

const html = readFileSync(new URL('../login.html', import.meta.url), 'utf8');
const script = html.match(/<script type="module">([\s\S]*?)<\/script>/)[1].replace(/import .*?;/, '');

// 執行實際登入腳本，檢查送出中的狀態與伺服器回應處理。
test('登入清空舊訊息、顯示鎖定秒數與非 JSON 通用錯誤', async () => {
  let submit;
  let resolveResponse;
  const button = { setAttribute() {}, removeAttribute() {} };
  const alert = { hidden: false };
  const message = { textContent: '舊訊息' };
  const password = { value: '' };
  const form = { addEventListener(_, fn) { submit = fn; }, querySelector: s => s === 'button' ? button : alert };
  const elements = { form, '#theme': { addEventListener() {} }, '#login-error': message, '#username': { value: 'account' }, '#password': password };
  runInNewContext(script, {
    toggleTheme() {}, document: { querySelector: s => elements[s] },
    fetch: () => new Promise(resolve => { resolveResponse = resolve; }),
    location: { replace() { assert.fail('錯誤回應不可導頁'); } },
  });
  for (const [response, expected] of [
    [{ ok: false, json: async () => ({ error: '嘗試次數過多，請 45 秒後再試。' }) }, '嘗試次數過多，請 45 秒後再試。'],
    [{ ok: false, json: async () => { throw new SyntaxError(); } }, '登入失敗，請稍後再試。'],
    [{ ok: false, json: async () => ({}) }, '登入失敗，請稍後再試。'],
  ]) {
    const pending = submit({ preventDefault() {} });
    assert.equal(message.textContent, '');
    assert.equal(alert.hidden, true);
    assert.equal(button.disabled, true);
    resolveResponse(response);
    await pending;
    assert.equal(alert.hidden, false);
    assert.equal(message.textContent, expected);
    assert.equal(button.disabled, false);
    assert.equal(password.value, '');
  }
});

test('無 JavaScript 時仍使用 POST，錯誤框含圖示及 danger 背景邊框', () => {
  assert.match(html, /<form method="post" action="\/api\/auth\/login">/);
  assert.match(html, /role="alert" hidden><span aria-hidden="true">⚠/);
  const css = readFileSync(new URL('../app.css', import.meta.url), 'utf8');
  assert.match(css, /background: var\(--ac-danger-bg\)/);
  assert.match(css, /border: var\(--ac-line\) solid var\(--ac-danger\)/);
});
