import { readFile, realpath } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { resolve, relative, isAbsolute } from 'node:path';
import { fileURLToPath } from 'node:url';

const projectRoot = fileURLToPath(new URL('../', import.meta.url));
const hash = value => createHash('sha256').update(value).digest('hex');
function contained(root, target) {
  const path = relative(root, target);
  if (path === '..' || path.startsWith('../') || isAbsolute(path)) {
    throw new Error('規範路徑不可超出專案範圍。');
  }
}

export async function verifyStandard(root = projectRoot) {
  root = await realpath(root);
  const lock = JSON.parse(await readFile(resolve(root, 'engineering-standard.lock.json'), 'utf8'));
  contained(root, resolve(root, lock.source));
  const sourceRoot = await realpath(resolve(root, lock.source));
  contained(root, sourceRoot);
  const canonical = JSON.parse(await readFile(resolve(sourceRoot, 'standard.json'), 'utf8'));
  if (canonical.name !== lock.name || canonical.version !== lock.version) {
    throw new Error('共用規範版本與引用鎖定檔不一致。');
  }
  const required = ['docs/engineering.md', '.github/pull_request_template.md'].filter(file => Object.hasOwn(canonical.files, file));
  if (!lock.files || !Object.keys(lock.files).length || required.some(file => !Object.hasOwn(lock.files, file))) {
    throw new Error('規範鎖定清單缺少核心檔案。');
  }
  for (const [file, expected] of Object.entries(lock.files)) {
    if (canonical.files[file] !== expected) throw new Error('引用快照與規範來源清單不一致。');
    const target = await realpath(resolve(root, file));
    const source = await realpath(resolve(sourceRoot, file));
    contained(root, target);
    contained(sourceRoot, source);
    if (hash(await readFile(target)) !== expected || hash(await readFile(source)) !== expected) {
      throw new Error(`工程規範快照已偏離 ${lock.version}：${file}`);
    }
  }
  console.log(`工程規範引用 ${lock.version}：一致。`);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { await verifyStandard(); }
  catch (error) { console.error(error.message); process.exitCode = 1; }
}
