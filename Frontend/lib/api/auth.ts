import {
  ApiRequestError,
  apiRequest,
  apiRequestWithHeaders,
  clearAccessToken,
  refreshSessionSingleFlight,
  setAccessToken,
  type FieldErrors,
} from "./client.ts";
import {
  isClientRole,
  isUserRole,
  type LoginApiValues,
  type RegisterValues,
  type SafeUser,
} from "../auth-validation.ts";

export { ApiRequestError, type FieldErrors };

type BackendUser = {
  id: number;
  full_name: string;
  email: string;
  workspace_name: string;
  role: string;
  email_verified?: boolean;
  created_at: string;
  updated_at?: string;
};

type SessionCheckResponse = {
  authenticated: boolean;
  user: BackendUser | null;
};

function mapBackendUser(raw: BackendUser): SafeUser {
  const role = isUserRole(raw.role)
    ? raw.role
    : isClientRole(raw.role)
      ? "Client"
      : "Freelancer";
  return {
    id: String(raw.id),
    fullName: raw.full_name,
    email: raw.email,
    workspaceName: raw.workspace_name,
    role,
    emailVerified: Boolean(raw.email_verified),
    createdAt: raw.created_at,
  };
}

export async function registerUser(
  values: RegisterValues,
): Promise<{ user: SafeUser; message: string }> {
  const data = await apiRequest<{ user: BackendUser; message: string }>("/auth/register", {
    method: "POST",
    body: JSON.stringify({
      full_name: values.fullName,
      email: values.workEmail,
      password: values.password,
      confirm_password: values.confirmPassword,
      workspace_name: values.workspaceName,
      role: values.role,
      terms: values.terms,
    }),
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

export async function resetPasswordWithToken(payload: {
  token: string;
  newPassword: string;
  confirmPassword: string;
}): Promise<{ ok: boolean; message: string }> {
  return apiRequest<{ ok: boolean; message: string }>("/auth/reset-password", {
    method: "POST",
    body: JSON.stringify({
      token: payload.token,
      new_password: payload.newPassword,
      confirm_password: payload.confirmPassword,
    }),
  });
}

export async function verifyEmailToken(
  token: string,
): Promise<{ ok: boolean; message: string }> {
  return apiRequest<{ ok: boolean; message: string }>("/auth/verify-email", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
}

export async function resendVerificationEmail(
  email?: string,
): Promise<{ ok: boolean; message: string }> {
  return apiRequest<{ ok: boolean; message: string }>("/auth/resend-verification", {
    method: "POST",
    body: JSON.stringify(email ? { email } : {}),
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

export async function fetchCurrentUser(signal?: AbortSignal): Promise<SafeUser | null> {
  try {
    const { data, headers } = await apiRequestWithHeaders<SessionCheckResponse>("/auth/session", {
      method: "GET",
      cache: "no-store",
      signal,
    });
    if (data.authenticated && data.user) {
      return mapBackendUser(data.user);
    }
    if (headers.get("x-briefready-can-refresh") === "true") {
      const refreshedToken = await refreshSessionSingleFlight(signal);
      if (refreshedToken) {
        const refreshed = await apiRequest<SessionCheckResponse>("/auth/session", {
          method: "GET",
          cache: "no-store",
          signal,
        });
        if (refreshed.authenticated && refreshed.user) {
          return mapBackendUser(refreshed.user);
        }
      }
    }
    return null;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    if (error instanceof ApiRequestError && error.status === 401) {
      clearAccessToken();
    }
    return null;
  }
}
