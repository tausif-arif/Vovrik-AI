/**
 * The single HTTP client for the whole app.
 *
 * One client exists on purpose (RULES.frontend 19): every feature calls through
 * `apiFetch`, so there is exactly one place that knows the base URL, attaches the
 * access token, decodes the RFC 7807 error body, and decides what happens on a 401.
 * Adding a second fetch wrapper is how a project ends up with two different auth
 * behaviours.
 *
 * Backend is reached through Next rewrites (see next.config.ts), so requests go to
 * same-origin `/v1/...` and there is no CORS preflight in development. That also
 * keeps the browser from ever holding a backend URL to leak.
 */

export type ApiProblem = {
  /** `about:blank` unless the deployment configures a docs base URL. */
  type: string;
  title: string;
  status: number;
  detail: string;
  code: string;
  trace_id?: string;
  errors?: { field?: string; message: string }[];
};

/**
 * An error carrying the backend's problem document.
 *
 * `detail` is what we show the user. The backend already writes safe, human messages
 * ("email or password is incorrect"), so the UI never has to map `code` to a string —
 * that mapping would drift from the server's wording on every new error code.
 */
export class ApiError extends Error {
  readonly problem: ApiProblem;

  constructor(problem: ApiProblem) {
    super(problem.detail || problem.title);
    this.name = "ApiError";
    this.problem = problem;
  }

  /** Field-level messages, keyed by field name, for form display. */
  get fieldErrors(): Record<string, string> {
    const map: Record<string, string> = {};
    for (const error of this.problem.errors ?? []) {
      if (error.field) map[error.field] = error.message;
    }
    return map;
  }
}

/**
 * Where the access token lives between reloads.
 *
 * localStorage rather than a cookie because the backend already sets an HttpOnly
 * refresh cookie that survives reloads and cannot be read by script. The access
 * token is short-lived and kept in memory-per-tab for the client-side calls this app
 * makes; a full reload falls back to `/auth/refresh`, which is why the session is
 * restored on boot instead of assumed.
 */
const ACCESS_TOKEN_KEY = "sa_access_token";
const SESSION_KEY = "sa_user";

export type SessionUser = {
  user_id: string;
  email: string;
  tenant_id: string | null;
  role: string | null;
  is_internal_admin: boolean;
};

type StoredSession = { accessToken: string; user: SessionUser };

function readSession(): StoredSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw) as StoredSession) : null;
  } catch {
    // A corrupt entry (truncated write, another tab, manual edit) must not crash the
    // app on boot. Treat it as signed out and let the user log in again.
    return null;
  }
}

export function getSession(): StoredSession | null {
  return readSession();
}

export function setSession(session: StoredSession): void {
  window.localStorage.setItem(SESSION_KEY, JSON.stringify(session));
  window.localStorage.setItem(ACCESS_TOKEN_KEY, session.accessToken);
}

export function clearSession(): void {
  window.localStorage.removeItem(SESSION_KEY);
  window.localStorage.removeItem(ACCESS_TOKEN_KEY);
}

/**
 * Called when the backend rejects our token. Signed out rather than retried: a 401 on
 * an access token means it expired, and retrying with the same token loops forever.
 */
let onUnauthorized: (() => void) | null = null;

export function setUnauthorizedHandler(handler: () => void): void {
  onUnauthorized = handler;
}

type ApiFetchOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  /** Skip the Authorization header. Used by signup and login. */
  anonymous?: boolean;
};

export async function apiFetch<T>(path: string, options: ApiFetchOptions = {}): Promise<T> {
  const { method = "GET", body, anonymous = false } = options;

  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";

  if (!anonymous) {
    const session = readSession();
    if (session) headers.Authorization = `Bearer ${session.accessToken}`;
  }

  const response = await fetch(path, {
    method,
    headers,
    // Cookies carry the refresh token; without this the cookie is never sent.
    credentials: "include",
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (response.status === 401 && !anonymous) {
    clearSession();
    onUnauthorized?.();
  }

  if (response.status === 204) return undefined as T;

  const text = await response.text();
  const payload = text ? safeJson(text) : null;

  if (!response.ok) {
    throw new ApiError(
      (payload as ApiProblem | null) ?? {
        type: "about:blank",
        title: "Request failed",
        status: response.status,
        detail: `The server responded with ${response.status}.`,
        code: "unknown_error",
      },
    );
  }

  return payload as T;
}

function safeJson(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    // A proxy or crash handler can return HTML where JSON was expected. Surfacing a
    // parse error instead of the body would tell the user nothing useful.
    return { detail: text.slice(0, 200) };
  }
}
