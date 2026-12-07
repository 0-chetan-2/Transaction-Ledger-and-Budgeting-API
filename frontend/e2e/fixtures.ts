import { createHash, randomUUID } from "node:crypto";
import { test as base, expect } from "@playwright/test";

export type RunScopedIdentity = {
  runId: string;
  username: string;
  email: string;
  password: string;
};

type E2EFixtures = {
  runScopedIdentity: RunScopedIdentity;
};

const configuredRunMarker = process.env.E2E_RUN_ID?.replace(/[^a-zA-Z0-9]/g, "").slice(0, 12);
const runId = `${configuredRunMarker || "run"}-${randomUUID().replace(/-/g, "")}`;

export function createRunScopedIdentity(testId: string): RunScopedIdentity {
  const identityMarker = createHash("sha256").update(testId).digest("hex").slice(0, 12);

  return {
    runId,
    username: `e2e_${runId.slice(-8)}_${identityMarker}`,
    email: `e2e+${runId}.${identityMarker}@example.com`,
    password: `E2e-${randomUUID()}-Aa9!`,
  };
}

export const test = base.extend<E2EFixtures>({
  runScopedIdentity: async ({ baseURL }, provide, testInfo) => {
    void baseURL;
    await provide(createRunScopedIdentity(testInfo.testId));
  },
});

export { expect };
