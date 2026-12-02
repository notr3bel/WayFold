import { createClient } from "@/lib/supabase/client";

export const API_BASE = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(
  /\/$/,
  ""
);

export class ApiError extends Error {
  status: number;
  code: string;
  correlationId?: string;

  constructor(message: string, status: number, code = "api_error", correlationId?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.correlationId = correlationId;
  }
}

export async function getAccessToken(): Promise<string> {
  const supabase = createClient();
  const {
    data: { session },
  } = await supabase.auth.getSession();

  if (!session?.access_token) {
    throw new ApiError("Your session has expired. Please sign in again.", 401, "session_expired");
  }
  return session.access_token;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & { params?: Record<string, string | number | undefined | null> } = {}
): Promise<T> {
  const { params, headers: customHeaders, ...rest } = options;
  const token = await getAccessToken();

  const url = new URL(`${API_BASE}/api/v1${path}`);
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== null && value !== "") {
        url.searchParams.set(key, String(value));
      }
    }
  }

  const response = await fetch(url.toString(), {
    ...rest,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      ...customHeaders,
    },
  });

  if (response.status === 401) {
    const supabase = createClient();
    await supabase.auth.signOut();
    if (typeof window !== "undefined" && !window.location.pathname.startsWith("/login")) {
      window.location.assign("/login?reason=session_expired");
    }
    throw new ApiError("Session expired. Please sign in again.", 401, "authentication_error");
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    let code = "api_error";
    let correlationId: string | undefined;
    try {
      const errBody = await response.json();
      if (errBody?.error) {
        message = errBody.error.message ?? message;
        code = errBody.error.code ?? code;
        correlationId = errBody.error.correlation_id;
      }
    } catch {
      // ignore non-JSON error bodies
    }
    throw new ApiError(message, response.status, code, correlationId);
  }

  return (await response.json()) as T;
}

export async function apiDownloadCsv(
  path: string,
  params?: Record<string, string | number | undefined | null>
): Promise<Blob> {
  const token = await getAccessToken();
  const url = new URL(`${API_BASE}/api/v1${path}`);
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== null && value !== "") {
        url.searchParams.set(key, String(value));
      }
    }
  }

  const response = await fetch(url.toString(), {
    headers: { Authorization: `Bearer ${token}` },
  });

  if (!response.ok) {
    throw new ApiError(`Export failed (${response.status})`, response.status);
  }
  return response.blob();
}
