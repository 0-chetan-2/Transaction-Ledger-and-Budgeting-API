import type { FullConfig } from "@playwright/test";

const frontendBaseURL = "http://localhost:5173";
const e2eApiBaseURL = "http://localhost:8001";

export default async function globalSetup(_config: FullConfig): Promise<void> {
  const healthResponse = await fetch(`${e2eApiBaseURL}/health`).catch(() => null);
  if (!healthResponse?.ok) {
    throw new Error(
      "E2E API is unavailable at http://localhost:8001/health; refusing to run browser tests.",
    );
  }

  const health = (await healthResponse.json().catch(() => null)) as
    | { status?: string; database?: string }
    | null;
  if (health?.status !== "healthy" || health.database !== "connected") {
    throw new Error(
      "E2E API health check did not confirm a connected database; refusing to run browser tests.",
    );
  }

  const clientResponse = await fetch(`${frontendBaseURL}/src/api/axios.ts`).catch(
    () => null,
  );
  if (!clientResponse?.ok) {
    throw new Error(
      "Vite API client module is unavailable at localhost:5173; refusing to run browser tests.",
    );
  }

  const clientSource = await clientResponse.text();
  if (!clientSource.includes(e2eApiBaseURL)) {
    throw new Error(
      "The running frontend is not configured for the E2E API at localhost:8001; refusing to run browser tests.",
    );
  }
}
