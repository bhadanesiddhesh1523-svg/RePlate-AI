const MUTATION_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function getCookieValue(name: string): string | null {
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
  init: RequestInit = {}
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
