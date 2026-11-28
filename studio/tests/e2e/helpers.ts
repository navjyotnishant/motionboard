import { execFileSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import type { Page } from "@playwright/test";

export const E2E = process.env.MB_E2E_DIR || "/tmp/mb-e2e";
export const ENGINE = path.resolve(__dirname, "../../../engine");
export const project = () => fs.readFileSync(path.join(E2E, "project"), "utf8").trim();
export const folder = () => fs.readFileSync(path.join(E2E, "folder"), "utf8").trim();

/** Run mb as the chat would (actor chat), against the e2e database. */
export function mbChat(...args: string[]) {
  const out = execFileSync("uv", ["run", "mb", ...args, "--json"], {
    cwd: ENGINE, env: { ...process.env, MB_HOME: `${E2E}/home`, MB_CONFIG: `${E2E}/config.json`,
      MB_CLOUD_STORAGE: `${E2E}/CloudStorage`, MB_BACKEND: "stub", MB_ACTOR: "chat" },
  }).toString();
  return JSON.parse(out.trim().split("\n").pop()!);
}

/** The stand-in claude command: how it behaves next, and every model call it has received. */
export const briefProject = () => fs.readFileSync(path.join(E2E, "project-brief"), "utf8").trim();
export const claudeMode = (mode: "ok" | "fail" | "garbage" | "noflags" | "one") => fs.writeFileSync(path.join(E2E, "claude-mode"), mode);
export type StubCall = { args: string[]; kind: string; cwd: string; holds: string[]; token: string | null; mode: string };
export function claudeCalls(): StubCall[] {
  const f = path.join(E2E, "calls.log");
  return fs.existsSync(f) ? fs.readFileSync(f, "utf8").trim().split("\n").filter(Boolean).map((l) => JSON.parse(l)) : [];
}
export const RESTRICTIONS = ["--tools", "", "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence",
  "--safe-mode", "--restricted"];

export async function login(page: Page) {
  await page.goto("/?session=e2e-token");
}

export async function openBoard(page: Page) {
  await login(page);
  await page.goto(`/p/${project()}?view=grid`); // Overview is the default tab since Feature 005
  await page.locator("[data-shot='1']").waitFor();
}
