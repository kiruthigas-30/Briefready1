import {
  ApiRequestError,
  apiRequest,
  clearAccessToken,
  setAccessToken,
  type FieldErrors,
} from "@/lib/api/client";
import type { LoginValues, RegisterValues, SafeUser, UserRole } from "@/lib/auth-validation";

export { ApiRequestError, type FieldErrors };

type BackendUser = {
  id: number;
  full_name: string;
  email: string;
  workspace_name: string;
  role: string;
  created_at: string;
};

function mapBackendUser(raw: BackendUser): SafeUser {
  return {
    id: String(raw.id),
    fullName: raw.full_name,
    email: raw.email,
    workspaceName: raw.workspace_name,
    role: raw.role as UserRole,
    createdAt: raw.created_at,
  };
}

export async function registerUser(
  values: RegisterValues,
): Promise<{ user: SafeUser; message: string }> {
  const data = await apiRequest<{ user: BackendUser; message: string }>("/auth/register", {
    method: "POST",
    body: JSON.stringify(values),
  });
  return {
    user: mapBackendUser(data.user),
    message: data.message,
  };
}

export async function loginUser(values: LoginValues): Promise<{ user: SafeUser }> {
  const data = await apiRequest<{ access_token: string; token_type: string; user: BackendUser }>(
    "/auth/login",
    {
      method: "POST",
      body: JSON.stringify(values),
    },
  );
  setAccessToken(data.access_token);
  return { user: mapBackendUser(data.user) };
}

export async function logoutUser(): Promise<{ ok: boolean; message: string }> {
  try {
    return await apiRequest<{ ok: boolean; message: string }>("/auth/logout", {
      method: "POST",
    });
  } finally {
    clearAccessToken();
  }
}

export async function fetchCurrentUser(): Promise<SafeUser | null> {
  try {
    const data = await apiRequest<{ authenticated: boolean; user: BackendUser | null }>(
      "/auth/session",
      {
        method: "GET",
        cache: "no-store",
      },
    );
    return data.authenticated && data.user ? mapBackendUser(data.user) : null;
  } catch (error) {
    if (error instanceof ApiRequestError && error.status === 401) {
      clearAccessToken();
    }
    return null;
  }
}
