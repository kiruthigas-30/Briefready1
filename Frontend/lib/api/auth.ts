import {
  ApiRequestError,
  apiRequest,
  clearAccessToken,
  setAccessToken,
  type FieldErrors,
} from "@/lib/api/client";
import type {
  LoginApiValues,
  RegisterValues,
  SafeUser,
  UserRole,
} from "@/lib/auth-validation";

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

export async function loginUser(values: LoginApiValues): Promise<{ user: SafeUser }> {
  const data = await apiRequest<{ access_token: string; token_type: string; user: BackendUser }>(
    "/auth/login",
    {
      method: "POST",
      body: JSON.stringify({
        email: values.email,
        password: values.password,
        remember: values.remember,
        ...(values.expectedRole ? { expected_role: values.expectedRole } : {}),
      }),
    },
  );
  setAccessToken(data.access_token);
  return { user: mapBackendUser(data.user) };
}

export async function requestPasswordReset(email: string): Promise<{ message: string }> {
  return apiRequest<{ ok: boolean; message: string }>("/auth/forgot-password", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function updateUserProfile(payload: {
  full_name?: string;
  workspace_name?: string;
}): Promise<SafeUser> {
  const data = await apiRequest<BackendUser>("/users/me", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
  return mapBackendUser(data);
}

export async function changeUserPassword(payload: {
  currentPassword: string;
  newPassword: string;
  confirmPassword: string;
}): Promise<{ ok: boolean; message: string }> {
  return apiRequest<{ ok: boolean; message: string }>("/users/me/password", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export type RoleDashboardPayload = {
  portal: "freelancer" | "client";
  user: BackendUser;
  stats: {
    total_projects: number;
    total_briefs: number;
  };
  projects: Array<{
    id: number;
    project_name: string;
    project_description: string;
    project_status: string;
    created_at: string;
    updated_at: string;
  }>;
  briefs: Array<{
    id: number;
    project_id: number;
    project_overview: string;
    executive_summary: string;
    created_at: string;
    updated_at: string;
  }>;
  recent_activity: Array<{
    id: number;
    title: string;
    status: string;
    updated_at: string;
  }>;
};

export async function fetchRoleDashboard(
  portal: "freelancer" | "client",
): Promise<RoleDashboardPayload> {
  return apiRequest<RoleDashboardPayload>(`/users/${portal}/dashboard`, {
    method: "GET",
    cache: "no-store",
  });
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
