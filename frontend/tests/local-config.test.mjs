import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';

function base(env) {
  const clean = { ...process.env };
  delete clean.APP_PORT;
  delete clean.SHIFTFLOW_BASE_URL;
  return execFileSync(process.execPath, ['--input-type=module', '-e',
    'import { acceptanceBaseUrl } from "./acceptance/local-config.mjs"; console.log(acceptanceBaseUrl())'],
    { env: { ...clean, ...env }, encoding: 'utf8' }).trim();
}
test('驗收預設與 Python 設定一致', () => {
  const clean = { ...process.env };
  delete clean.APP_PORT;
  const expected = execFileSync('python3', ['-m', 'app.local_config'], {
    cwd: '../backend', env: clean, encoding: 'utf8',
  }).trim();
  assert.equal(base({}), expected);
});
test('驗收由程序 APP_PORT 推算', () => {
  assert.equal(base({ APP_PORT: '9234' }), 'http://127.0.0.1:9234');
});
test('驗收明確 URL 優先', () => {
  assert.equal(base({ APP_PORT: '9234', SHIFTFLOW_BASE_URL: 'http://localhost:9345' }), 'http://localhost:9345');
});
