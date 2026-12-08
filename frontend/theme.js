const query = matchMedia("(prefers-color-scheme: dark)");
let preference;
try {
  preference = localStorage.getItem("shiftflow-theme");
} catch {}
// 套用使用者偏好或系統外觀。
function apply() {
  document.documentElement.dataset.theme =
    preference || (query.matches ? "dark" : "light");
}
apply();
query.addEventListener("change", apply);
// 切換並保存外觀偏好。
export function toggleTheme() {
  preference =
    document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  try {
    localStorage.setItem("shiftflow-theme", preference);
  } catch {}
  apply();
}
