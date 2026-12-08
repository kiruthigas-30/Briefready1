export type FieldErrors = Record<string, string[] | undefined>;

export const API_UNREACHABLE_MESSAGE =
  "Unable to reach the BriefReady API server. Please verify the service is available and try again.";

export type ApiRequestInit = RequestInit & {
  timeoutMs?: number;
};

export class ApiRequestError extends Error {
  status: number;
  fieldErrors?: FieldErrors;

  constructor(message: string, status: number, fieldErrors?: FieldErrors) {
    super(message);
    this.name = "ApiRequestError";
    this.status = status;
    this.fieldErrors = fieldErrors;
  }
}

const RAW_ENV_API_URL =
  process.env.NEXT_PUBLIC_API_URL?.trim().replace(/\/$/, "") || "http://localhost:8000/api";

function isLoopbackApiUrl(url: string): boolean {
  return /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?(\/|$)/i.test(url);
}

// Keep browser requests same-origin (/api via Next.js rewrite proxy) whenever targeting loopback dev APIs,
// ensuring first-party SameSite=Lax cookies are never lost across localhost vs 127.0.0.1.
export const API_BASE_URL =
  typeof window !== "undefined" && isLoopbackApiUrl(RAW_ENV_API_URL) ? "/api" : RAW_ENV_API_URL;

const REQUEST_TIMEOUT_MS = 30_000;
const AUTH_NO_REFRESH_PREFIXES = [
  "/auth/login",
  "/auth/register",
  "/auth/refresh",
  "/auth/logout",
  "/auth/session",
  "/auth/forgot-password",
  "/auth/reset-password",
  "/auth/verify-email",
  "/auth/resend-verification",
];

let accessToken: string | null = null;
let onUnauthorizedCallback: (() => void) | null = null;
let refreshInFlight: Promise<string | null> | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function clearAccessToken(): void {
  accessToken = null;
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorizedCallback = handler;
}

function buildApiUrl(path: string): string {
  const normalized = path.startsWith("/") ? path : `/${path}`;
  if (typeof window === "undefined") {
    const bindingUrl = process.env["BACKEND_URL"]?.trim();
    if (bindingUrl && (API_BASE_URL === "/api" || isLoopbackApiUrl(API_BASE_URL))) {
      const cleanBase = bindingUrl.replace(/\/$/, "");
      const apiBase = cleanBase.endsWith("/api") ? cleanBase : `${cleanBase}/api`;
      return `${apiBase}${normalized}`;
    }
  }
  return `${API_BASE_URL}${normalized}`;
}

function shouldSkipRefresh(path: string): boolean {
  const normalized = path.startsWith("/") ? path : `/${path}`;
  return AUTH_NO_REFRESH_PREFIXES.some((prefix) => normalized.startsWith(prefix));
}

function combineSignals(externalSignal: AbortSignal | null | undefined, timeoutMs: number): {
  signal: AbortSignal;
  cleanup: () => void;
} {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(new DOMException("Request timed out", "TimeoutError")), timeoutMs);

  const onExternalAbort = () => {
    controller.abort(externalSignal?.reason);
  };
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort(externalSignal.reason);
    } else {
      externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }

  return {
    signal: controller.signal,
    cleanup: () => {
      clearTimeout(timer);
      if (externalSignal) {
        externalSignal.removeEventListener("abort", onExternalAbort);
      }
    },
  };
}

async function performFetch(path: string, init: ApiRequestInit): Promise<Response> {
  const { timeoutMs = REQUEST_TIMEOUT_MS, ...fetchInit } = init;
  const targetUrl = buildApiUrl(path);
  const { signal, cleanup } = combineSignals(fetchInit.signal, timeoutMs);
  try {
    return await fetch(targetUrl, {
      ...fetchInit,
      credentials: "include",
      signal,
    });
  } catch (error) {
    if (fetchInit.signal?.aborted) {
      throw error;
    }
    if (
      (error instanceof DOMException && error.name === "TimeoutError") ||
      (signal.reason instanceof DOMException && signal.reason.name === "TimeoutError")
    ) {
      throw new ApiRequestError("The request timed out. Please try again.", 408);
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new ApiRequestError(API_UNREACHABLE_MESSAGE, 0);
  } finally {
    cleanup();
  }
}

export async function refreshSessionSingleFlight(signal?: AbortSignal): Promise<string | null> {
  if (refreshInFlight) {
    return refreshInFlight;
  }

  refreshInFlight = (async () => {
    try {
      const res = await performFetch("/auth/refresh", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal,
      });
      if (!res.ok) {
        clearAccessToken();
        return null;
      }
      const data = (await res.json()) as { access_token?: string };
      if (!data?.access_token) {
        clearAccessToken();
        return null;
      }
      setAccessToken(data.access_token);
      return data.access_token;
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") {
        throw error;
      }
      clearAccessToken();
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();

  return refreshInFlight;
}

function buildAuthHeaders(initHeaders: HeadersInit | undefined, body: BodyInit | null | undefined, token: string | null): Headers {
  const headers = new Headers(initHeaders);
  const isFormData = typeof FormData !== "undefined" && body instanceof FormData;
  if (!isFormData && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  } else {
    headers.delete("Authorization");
  }
  return headers;
}

async function fetchWithRefreshRetry(path: string, init: ApiRequestInit): Promise<Response> {
  const initialHeaders = buildAuthHeaders(init.headers, init.body, accessToken);
  const response = await performFetch(path, { ...init, headers: initialHeaders });

  if (response.status !== 401 || shouldSkipRefresh(path)) {
    if (response.status === 401 && onUnauthorizedCallback && !path.startsWith("/auth/login")) {
      clearAccessToken();
      onUnauthorizedCallback();
    }
    return response;
  }

  const refreshedToken = await refreshSessionSingleFlight(init.signal ?? undefined);
  if (!refreshedToken) {
    clearAccessToken();
    if (onUnauthorizedCallback) {
      onUnauthorizedCallback();
    }
    return response;
  }

  const retryHeaders = buildAuthHeaders(init.headers, init.body, refreshedToken);
  const retryResponse = await performFetch(path, { ...init, headers: retryHeaders });
  if (retryResponse.status === 401) {
    clearAccessToken();
    if (onUnauthorizedCallback) {
      onUnauthorizedCallback();
    }
  }
  return retryResponse;
}

function extractErrorMessage(data: unknown, fallback: string): {
  message: string;
  fieldErrors?: FieldErrors;
} {
  if (!data || typeof data !== "object") {
    return { message: fallback };
  }
  const payload = data as {
    error?: unknown;
    detail?: unknown;
    fieldErrors?: FieldErrors;
  };
  if (typeof payload.error === "string" && payload.error.trim()) {
    return { message: payload.error, fieldErrors: payload.fieldErrors };
  }
  if (typeof payload.detail === "string" && payload.detail.trim()) {
    return { message: payload.detail, fieldErrors: payload.fieldErrors };
  }
  if (Array.isArray(payload.detail) && payload.detail.length > 0) {
    const messages = payload.detail
      .map((item) =>
        item && typeof item === "object" && "msg" in item && typeof item.msg === "string"
          ? item.msg
          : null,
      )
      .filter((msg): msg is string => Boolean(msg));
    if (messages.length > 0) {
      return { message: messages[0], fieldErrors: payload.fieldErrors };
    }
  }
  return { message: fallback, fieldErrors: payload.fieldErrors };
}

export async function apiRequestWithHeaders<T>(
  path: string,
  init: ApiRequestInit = {},
): Promise<{ data: T; headers: Headers }> {
  const response = await fetchWithRefreshRetry(path, init);

  if (response.status === 204) {
    return { data: undefined as unknown as T, headers: response.headers };
  }

  let data: unknown = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    if (response.status >= 500 && data === null) {
      throw new ApiRequestError(API_UNREACHABLE_MESSAGE, 503);
    }
    const { message, fieldErrors } = extractErrorMessage(data, "Request failed. Please try again.");
    throw new ApiRequestError(message, response.status, fieldErrors);
  }

  return { data: data as T, headers: response.headers };
}

export async function apiRequest<T>(path: string, init: ApiRequestInit = {}): Promise<T> {
  const { data } = await apiRequestWithHeaders<T>(path, init);
  return data;
}

export async function apiDownloadBlob(path: string, init: ApiRequestInit = {}): Promise<Blob> {
  const response = await fetchWithRefreshRetry(path, {
    ...init,
    method: "GET",
  });

  if (!response.ok) {
    let data: unknown = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }
    const { message } = extractErrorMessage(data, "Failed to export project brief.");
    throw new ApiRequestError(message, response.status);
  }

  return response.blob();
}

export async function apiUploadWithProgress<T>(
  path: string,
  formData: FormData,
  options: { timeoutMs?: number; onProgress?: (percent: number) => void } = {},
): Promise<T> {
  if (typeof XMLHttpRequest === "undefined") {
    return apiRequest<T>(path, {
      method: "POST",
      body: formData,
      timeoutMs: options.timeoutMs ?? 60_000,
    });
  }

  const sendXhr = (token: string | null): Promise<{ status: number; data: unknown }> =>
    new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", buildApiUrl(path), true);
      xhr.withCredentials = true;
      xhr.timeout = options.timeoutMs ?? 60_000;
      if (token) {
        xhr.setRequestHeader("Authorization", `Bearer ${token}`);
      }
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && options.onProgress) {
          options.onProgress(Math.min(99, Math.round((event.loaded / event.total) * 100)));
        }
      };
      xhr.onload = () => {
        let parsed: unknown = null;
        try {
          parsed = xhr.responseText ? JSON.parse(xhr.responseText) : null;
        } catch {
          parsed = null;
        }
        resolve({ status: xhr.status, data: parsed });
      };
      xhr.onerror = () => reject(new ApiRequestError(API_UNREACHABLE_MESSAGE, 0));
      xhr.ontimeout = () =>
        reject(new ApiRequestError("The upload timed out. Please try again.", 408));
      xhr.send(formData);
    });

  let result = await sendXhr(accessToken);
  if (result.status === 401 && !shouldSkipRefresh(path)) {
    const refreshed = await refreshSessionSingleFlight();
    if (refreshed) {
      result = await sendXhr(refreshed);
    } else {
      clearAccessToken();
      if (onUnauthorizedCallback) onUnauthorizedCallback();
    }
  }

  if (result.status < 200 || result.status >= 300) {
    if (result.status >= 500 && result.data === null) {
      throw new ApiRequestError(API_UNREACHABLE_MESSAGE, 503);
    }
    const { message, fieldErrors } = extractErrorMessage(
      result.data,
      "Upload failed. Please verify the file and try again.",
    );
    throw new ApiRequestError(message, result.status, fieldErrors);
  }

  options.onProgress?.(100);
  return result.data as T;
}
