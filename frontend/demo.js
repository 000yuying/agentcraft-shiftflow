// 公開示範模式：查詢 /api/demo，失敗或 404 一律視為非示範站，畫面不變。
export async function loadDemo(fetcher = fetch) {
  try {
    const response = await fetcher("/api/demo", { headers: { Accept: "application/json" } });
    if (!response.ok) return null;
    const value = await response.json();
    return value?.demo === true ? value : null;
  } catch {
    return null;
  }
}
// 示範提示文字；重置間隔不合理時退回 60 分鐘。
export function demoNotice(demo) {
  const minutes = Number.isInteger(demo?.reset_minutes) && demo.reset_minutes > 0 ? demo.reset_minutes : 60;
  return `這是示範環境，資料每 ${minutes} 分鐘重置；請勿輸入真實資料。`;
}
// 在頁面最上方加入示範提示。
export function showDemoBanner(demo, doc = document) {
  const banner = doc.createElement("p");
  banner.className = "demo-banner";
  banner.setAttribute("role", "note");
  banner.textContent = demoNotice(demo);
  doc.body.prepend(banner);
  return banner;
}
// 登入頁：列出示範角色卡，按「帶入」填好帳密。
export function showDemoAccounts(demo, form, doc = document) {
  const section = doc.createElement("section");
  section.className = "demo-accounts";
  section.setAttribute("aria-labelledby", "demo-accounts-title");
  const title = doc.createElement("h2");
  title.id = "demo-accounts-title";
  title.textContent = "示範帳號";
  section.append(title);
  if (!demo.password) {
    const note = doc.createElement("p");
    note.textContent = "示範密碼尚未設定，請稍後再試。";
    section.append(note);
  }
  for (const account of demo.accounts ?? []) {
    const card = doc.createElement("div");
    card.className = "demo-account";
    const text = doc.createElement("p");
    const label = doc.createElement("strong");
    label.textContent = account.label;
    const email = doc.createElement("span");
    email.textContent = account.email;
    text.append(label, email);
    const button = doc.createElement("button");
    button.type = "button";
    button.textContent = "帶入";
    button.setAttribute("aria-label", `帶入${account.label}帳號`);
    button.disabled = !demo.password;
    button.addEventListener("click", () => {
      form.querySelector("#username").value = account.email;
      form.querySelector("#password").value = demo.password;
      form.querySelector("button.primary").focus();
    });
    card.append(text, button);
    section.append(card);
  }
  if (demo.password) {
    const shared = doc.createElement("p");
    shared.className = "demo-password";
    shared.append("共用密碼：");
    const code = doc.createElement("code");
    code.textContent = demo.password;
    shared.append(code);
    section.append(shared);
  }
  form.after(section);
  // 示範站不需要「請聯絡管理者」的說明，避免與示範帳號矛盾。
  const help = doc.querySelector(".login-help");
  if (help) help.hidden = true;
  return section;
}
