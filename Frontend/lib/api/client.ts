export type FieldErrors = Record<string, string[] | undefined>;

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

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.trim().replace(/\/$/, "") || "http://localhost:8000/api";

let accessToken: string | null = null;
let onUnauthorizedCallback: (() => void) | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

export function clearAccessToken(): void {
  accessToken = null;
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorizedCallback = handler;
}

function buildApiUrl(path: string, baseUrl: string = API_BASE_URL): string {
  const normalized = path.startsWith("/") ? path : `/${path}`;
  return `${baseUrl}${normalized}`;
}

async function fetchWithLoopbackFallback(path: string, init: RequestInit): Promise<Response> {
  const primaryUrl = buildApiUrl(path);
  try {
    return await fetch(primaryUrl, init);
  } catch (primaryError) {
    // If localhost fails due to IPv4/IPv6 loopback mismatch in the browser, retry once via 127.0.0.1.
    if (API_BASE_URL.includes("://localhost:")) {
      const ipv4Base = API_BASE_URL.replace("://localhost:", "://127.0.0.1:");
      try {
        return await fetch(buildApiUrl(path, ipv4Base), init);
      } catch {
        // Fall through and throw clear diagnostic error below.
      }
    }
    if (process.env.NODE_ENV !== "production") {
      console.error(`[BriefReady API] Request to ${primaryUrl} failed:`, primaryError);
    }
    throw new ApiRequestError(
      "Unable to reach the BriefReady API server. Please verify the service is available and try again.",
      0,
    );
  }
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const isFormData = typeof FormData !== "undefined" && init.body instanceof FormData;
  if (!isFormData && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (accessToken && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const response = await fetchWithLoopbackFallback(path, {
    ...init,
    credentials: "include",
    headers,
  });

  if (response.status === 401 && onUnauthorizedCallback && !path.startsWith("/auth/login")) {
    onUnauthorizedCallback();
  }

  if (response.status === 204) {
    return undefined as T;
  }

  let data: unknown = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const payload = (data && typeof data === "object" ? data : {}) as {
      error?: string;
      detail?: string;
      fieldErrors?: FieldErrors;
    };
    throw new ApiRequestError(
      payload.error || payload.detail || "Request failed. Please try again.",
      response.status,
      payload.fieldErrors,
    );
  }

  return data as T;
}

export async function apiDownloadBlob(path: string): Promise<Blob> {
  const headers = new Headers();
  if (accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  const response = await fetchWithLoopbackFallback(path, {
    method: "GET",
    credentials: "include",
    headers,
  });

  if (!response.ok) {
    throw new ApiRequestError("Failed to export project brief.", response.status);
  }

  return response.blob();
}
