import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";

export function acceptanceBaseUrl() {
  if (process.env.SHIFTFLOW_BASE_URL) return process.env.SHIFTFLOW_BASE_URL;
  const backend = fileURLToPath(new URL("../../backend/", import.meta.url));
  const venv = process.env.VIRTUAL_ENV || join(backend, ".venv");
  const python = existsSync(join(venv, "bin/python"))
    ? join(venv, "bin/python") : "python3";
  return execFileSync(python, ["-m", "app.local_config"], {
    cwd: backend, encoding: "utf8",
  }).trim();
}
