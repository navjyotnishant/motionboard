// The live behavioural security test only. Not part of `npm test`, never in CI. It skips itself unless
// MB_LIVE_CLAUDE_TEST=1:  MB_LIVE_CLAUDE_TEST=1 npx vitest run --config vitest.live.config.ts
import { defineConfig } from "vitest/config";
import path from "node:path";

export default defineConfig({
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "src"),
      "server-only": path.resolve(__dirname, "tests/unit/empty.ts"),
    },
  },
  test: { include: ["tests/security/**/*.live.test.ts"], environment: "node", testTimeout: 300_000 },
});
