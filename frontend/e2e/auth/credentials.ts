export type TestRole = "ADMIN" | "OPERATOR" | "ANALYST" | "VIEWER";

export interface RoleCredentials {
  email: string;
  password: string;
}

export function isLiveE2EMode(): boolean {
  return process.env.E2E_LIVE === "1";
}

export function getRoleCredentials(role: TestRole): RoleCredentials | null {
  if (isLiveE2EMode()) {
    const email = process.env[`E2E_${role}_EMAIL`];
    const password = process.env[`E2E_${role}_PASSWORD`];
    if (!email || !password || password.includes("replace-with")) {
      return null;
    }
    return { email, password };
  }

  // Deterministic Mode A local SQLite test server credentials
  const password = process.env.E2E_TEST_PASSWORD || "WayfoldE2E!2026";
  return {
    email: `${role.toLowerCase()}@wayfold.example`,
    password,
  };
}
