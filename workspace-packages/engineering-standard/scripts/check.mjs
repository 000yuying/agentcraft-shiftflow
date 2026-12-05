import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {resolve, relative, isAbsolute} from 'node:path';
import {checkPr} from './policy.mjs';
const root = fileURLToPath(new URL('../', import.meta.url));
try {
  const manifest = JSON.parse(await readFile(resolve(root, 'standard.json'), 'utf8'));
  for (const [file,expected] of Object.entries(manifest.files)) {
    const target=resolve(root,file), rel=relative(root,target);
    if (rel.startsWith('..') || isAbsolute(rel)) throw new Error('清單包含越界路徑。');
    const hash=createHash('sha256').update(await readFile(target)).digest('hex');
    if (hash!==expected) throw new Error(`規範內容與版本清單不一致：${file}`);
  }
  const args=process.argv.slice(2);
  if (args.length) {
    if (args.length!==4 || args[0]!=='--pr-body' || args[2]!=='--pr-title') throw new Error('用法：--pr-body 檔案 --pr-title 標題');
    const errors=checkPr(args[3],await readFile(args[1],'utf8'));
    if(errors.length) throw new Error(errors.join('\n'));
  }
  console.log(`工程規範 ${manifest.version}：內容與格式檢查通過。`);
} catch(error) { console.error(error.message); process.exitCode=1; }
