// Paths the Studio shares with the engine. Same environment overrides as engine/src/motionboard/config.py.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const expand = (p: string) => (p.startsWith("~") ? path.join(os.homedir(), p.slice(1)) : p);

// The settings file the engine writes (mb storage move). An environment variable still wins over it.
export const CONFIG_FILE = expand(process.env.MB_CONFIG
  || path.join(process.env.XDG_CONFIG_HOME || path.join(os.homedir(), ".config"), "motionboard", "config.json"));
const settings = (() => {
  try { return JSON.parse(fs.readFileSync(CONFIG_FILE, "utf8")) as Record<string, unknown>; } catch { return {}; }
})();

export const MB_HOME = expand(process.env.MB_HOME || "~/.motionboard");
export const DB_PATH = expand(process.env.MB_DB || path.join(MB_HOME, "motionboard.db"));
export const PROJECTS_ROOT = expand(process.env.MB_PROJECTS
  || (typeof settings.projects_root === "string" ? settings.projects_root : "") || "~/Motionboard/projects");
// studio/ sits next to engine/ in the repo.
export const REPO_ROOT = path.resolve(process.env.MB_REPO || path.join(process.cwd(), ".."));
export const ENGINE_ROOT = path.join(REPO_ROOT, "engine");
export const PORT = Number(process.env.PORT || 4317);
export const ORIGINS = [`http://127.0.0.1:${PORT}`, `http://localhost:${PORT}`];
// 0003: art direction, references, creative context, critiques; 0004: prompt overrides; 0005: creative brief,
// the discovery conversation, project consent, concept sets
export const MIN_SCHEMA = 5;
