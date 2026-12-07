export const headings = ['變更摘要（Summary）', '修改內容（Changes）', '影響範圍（Impact）', '測試方式（Testing）', '備註與相關連結（Notes & Links）'];
export function checkPr(title, body) {
  const errors = [];
  const match = /^(feat|fix|docs|refactor|test|chore)\(([A-Z]+-S\d{3,})\): (.+)$/u.exec(title);
  if (!match || !/[\p{Script=Han}]/u.test(match[3])) errors.push('標題需包含允許類型、實際任務編號與繁體中文摘要。');
  const clean = body.replace(/<!--[\s\S]*?-->/g, '').replace(/\r\n/g, '\n');
  const sections = [...clean.matchAll(/^## (.+)$/gm)];
  if (sections.length !== 5 || sections.some((s,i)=>s[1] !== `${i+1}. ${headings[i]}`)) {
    errors.push('PR 必須恰有五段且依範本順序命名。');
    return errors;
  }
  const content = sections.map((s,i)=>clean.slice(s.index+s[0].length, sections[i+1]?.index ?? clean.length).trim());
  if (!/^作為[^\n]+[，,]我希望[^\n]+[，,]以便[^\n]+/u.test(content[0])) errors.push('變更摘要需以「作為…，我希望…，以便…」開頭。');
  if (content.some(value=>!value || /【|】|待填|待補/.test(value))) errors.push('PR 仍有未填寫內容。');
  if (match && !content[4].includes(match[2])) errors.push('備註需包含與標題相同的任務編號。');
  return errors;
}
