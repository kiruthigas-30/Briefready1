import { apiRequest } from "./client.ts";

export type OrganizationRecord = {
  id: number;
  name: string;
  slug: string;
  owner_user_id: number;
  member_role?: string | null;
  member_count: number;
  created_at: string;
  updated_at: string;
};

export type OrganizationMemberRecord = {
  id: number;
  organization_id: number;
  user_id: number;
  role: string;
  status: string;
  full_name: string;
  email: string;
  joined_at: string;
};

export type OrganizationInviteRecord = {
  id: number;
  organization_id: number;
  email: string;
  role: string;
  status: string;
  invited_by_user_id: number;
  expires_at: string;
  created_at: string;
  invite_token?: string | null;
};

export type ProjectMemberRecord = {
  id: number;
  project_id: number;
  user_id: number;
  role: string;
  status: string;
  full_name: string;
  email: string;
  created_at: string;
  updated_at: string;
};

export function listOrganizations(signal?: AbortSignal): Promise<OrganizationRecord[]> {
  return apiRequest<OrganizationRecord[]>("/organizations", { method: "GET", signal });
}

export function createOrganization(name: string): Promise<OrganizationRecord> {
  return apiRequest<OrganizationRecord>("/organizations", {
    method: "POST",
    body: JSON.stringify({ name }),
  });
}

export function listOrgMembers(
  orgId: number,
  signal?: AbortSignal,
): Promise<OrganizationMemberRecord[]> {
  return apiRequest<OrganizationMemberRecord[]>(`/organizations/${orgId}/members`, {
    method: "GET",
    signal,
  });
}

export function inviteToOrganization(
  orgId: number,
  payload: { email: string; role: string; expires_hours?: number },
): Promise<OrganizationInviteRecord> {
  return apiRequest<OrganizationInviteRecord>(`/organizations/${orgId}/invitations`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function acceptOrgInvitation(token: string): Promise<OrganizationMemberRecord> {
  return apiRequest<OrganizationMemberRecord>("/organizations/invitations/accept", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
}

export function revokeOrgMember(orgId: number, memberUserId: number): Promise<void> {
  return apiRequest<void>(`/organizations/${orgId}/members/${memberUserId}`, {
    method: "DELETE",
  });
}

export function listProjectMembers(
  projectId: number,
  signal?: AbortSignal,
): Promise<ProjectMemberRecord[]> {
  return apiRequest<ProjectMemberRecord[]>(`/projects/${projectId}/members`, {
    method: "GET",
    signal,
  });
}

export function addProjectMember(
  projectId: number,
  payload: { email: string; role: string },
): Promise<ProjectMemberRecord> {
  return apiRequest<ProjectMemberRecord>(`/projects/${projectId}/members`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function removeProjectMember(projectId: number, memberUserId: number): Promise<void> {
  return apiRequest<void>(`/projects/${projectId}/members/${memberUserId}`, {
    method: "DELETE",
  });
}
