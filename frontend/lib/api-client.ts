const MUTATION_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);
const NO_REFRESH_PATHS = new Set([
  "/api/v1/auth/google",
  "/api/v1/auth/refresh",
  "/api/v1/auth/logout",
  "/api/v1/auth/config",
]);

let refreshPromise: Promise<boolean> | null = null;

export function getCookieValue(name: string): string | null {
  if (typeof document === "undefined") return null;
  const prefix = `${name}=`;
  for (const part of document.cookie.split(";")) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return null;
}

export function hasCsrfSessionHint(): boolean {
  return Boolean(getCookieValue("rb_csrf"));
}

async function tryRefreshSession(): Promise<boolean> {
  const csrf = getCookieValue("rb_csrf");
  if (!csrf) return false;
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch("/api/v1/auth/refresh", {
          method: "POST",
          headers: { "X-CSRF-Token": csrf },
          credentials: "include",
        });
        return res.ok;
      } catch {
        return false;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

export interface ApiErrorPayload {
  error?: {
    code?: string;
    message?: string;
    request_id?: string;
  };
}

export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;
  readonly requestId?: string;

  constructor(
    message: string,
    status: number,
    options?: { code?: string; requestId?: string }
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = options?.code;
    this.requestId = options?.requestId;
  }
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
  _retriedAfterRefresh = false
): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const headers = new Headers(init.headers);

  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }

  if (MUTATION_METHODS.has(method)) {
    const csrf = getCookieValue("rb_csrf");
    if (csrf) {
      headers.set("X-CSRF-Token", csrf);
    }
  }

  const res = await fetch(path, {
    ...init,
    method,
    headers,
    credentials: "include",
  });

  if (
    res.status === 401 &&
    !_retriedAfterRefresh &&
    !NO_REFRESH_PATHS.has(path) &&
    hasCsrfSessionHint()
  ) {
    const refreshed = await tryRefreshSession();
    if (refreshed) {
      return apiFetch<T>(path, init, true);
    }
  }

  if (!res.ok) {
    let message = `Request failed with status ${res.status}.`;
    let code: string | undefined;
    let requestId: string | undefined;
    try {
      const payload = (await res.json()) as ApiErrorPayload;
      if (payload.error?.message) {
        message = payload.error.message;
      }
      code = payload.error?.code;
      requestId = payload.error?.request_id;
    } catch {
      // Keep default status message
    }
    throw new ApiError(message, res.status, { code, requestId });
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return (await res.json()) as T;
}
