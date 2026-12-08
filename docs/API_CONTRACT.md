# BriefReady — Frontend & Backend API Contract Inventory

This document maps every HTTP API call in `Frontend/` (`lib/api/*.ts`, `app/api/[...path]/route.ts`) to its exact FastAPI backend route in `backend/app/routers/` and `backend/app/main.py`.

## Transport & Authentication Model

- **Browser Transport (`Frontend/lib/api/client.ts`)**: Sends `fetch(..., { credentials: "include" })` with optional in-memory `Authorization: Bearer <access_token>`. When `NEXT_PUBLIC_API_URL` targets `localhost` or `127.0.0.1`, browser requests go to same-origin `/api/*` so `SameSite=Lax` HttpOnly cookies are never lost across loopback hosts.
- **Runtime Server Proxy (`Frontend/app/api/[...path]/route.ts`)**: Forwards `/api/[...path]` to `process.env.API_PROXY_TARGET || process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api"`, preserves multiple `Set-Cookie` headers, passes `204`/`304` cleanly, and returns HTTP `503` JSON if upstream is unreachable.
- **Error Envelope (`backend/app/main.py`)**: Errors return JSON `{ "detail": string, "error": string, "fieldErrors"?: Record<string, string[]> }`. `client.ts` extracts `error`, `detail` (string or 422 validation list), or falls back safely (`408` on request timeout, `0` on network unreachable).

---

## 1. Frontend-Consumed Backend Endpoints (`/api/*`)

| Method & Path | Frontend Caller | Request Body / Params | Success Response & Status | Auth / Permission |
| :--- | :--- | :--- | :--- | :--- |
| `POST /api/auth/register` | `auth.ts:registerUser` -> `auth-modal.tsx` | `{ fullName, workEmail, password, confirmPassword, workspaceName, role, terms }` (`RegisterRequest`) | `201` `{ user: UserResponse, message }` | Public + `AUTH_RATE_LIMIT_PER_MINUTE` |
| `POST /api/auth/login` | `auth.ts:loginUser` -> `auth-modal.tsx` | `{ email, password, remember }` (`LoginRequest`) | `200` `{ access_token, token_type, expires_in, user }` + HttpOnly cookies | Public + `AUTH_RATE_LIMIT_PER_MINUTE` |
| `POST /api/auth/refresh` | `client.ts:refreshSessionSingleFlight` | Optional `{ refresh_token? }` + `briefready_refresh_token` cookie | `200` `{ access_token, token_type, expires_in, user }` + rotated cookies | Refresh cookie/body + rate limit |
| `POST /api/auth/logout` | `auth.ts:logoutUser` -> `auth-modal-provider.tsx` | Optional `{ refresh_token? }` | `200` `{ ok, message }` + clears cookies | Optional token revocation |
| `GET /api/auth/session` | `auth.ts:fetchCurrentUser` -> `auth-modal-provider.tsx` | None | `200` `{ authenticated, user }` + `X-BriefReady-Can-Refresh` | Non-failing session probe |
| `GET /api/workspace/dashboard` | `workspace.ts:getWorkspaceDashboard` | None | `200` `WorkspaceDashboardResponse` (metrics, recent briefs/analyses, activity) | Authenticated user |
| `GET /api/projects` | `workspace.ts:listProjects` | `?q=&status=&organization_id=&include_archived=&sort_by=&sort_dir=&limit=&offset=` | `200` `ProjectResponse[]` (accessible owned + shared projects) | `PROJECT_READ` + project access |
| `POST /api/projects` | `workspace.ts:createProject` | `{ project_name, project_description, organization_id?, project_status? }` | `201` `ProjectResponse` | `PROJECT_CREATE` (+ active org membership if `organization_id`) |
| `PUT /api/projects/{project_id}` | `workspace.ts:updateProject` | `{ project_name?, project_description?, project_status? }` | `200` `ProjectResponse` | `PROJECT_UPDATE` + project access |
| `POST /api/projects/{project_id}/archive` | `workspace.ts:archiveProject` | None | `200` `ProjectResponse` (`project_status="archived"`, `archived_at`) | `PROJECT_UPDATE` + project access |
| `POST /api/projects/{project_id}/unarchive` | `workspace.ts:unarchiveProject` | None | `200` `ProjectResponse` | `PROJECT_UPDATE` + project access |
| `DELETE /api/projects/{project_id}` | `workspace.ts:deleteProject` | None | `204` Empty (cascades child records + files) | `PROJECT_DELETE` + owner/manager |
| `GET /api/projects/{project_id}/activity` | `workspace.ts:getProjectActivity` | `?limit=&action=` | `200` `ActivityLogResponse[]` | `PROJECT_READ` + project access |
| `GET /api/organizations` | `organizations.ts:listOrganizations` | None | `200` `OrganizationResponse[]` | Authenticated user |
| `POST /api/organizations` | `organizations.ts:createOrganization` | `{ name }` | `201` `OrganizationResponse` | Authenticated user |
| `GET /api/organizations/{org_id}/members` | `organizations.ts:listOrgMembers` | None | `200` `OrganizationMemberResponse[]` | Active org member |
| `POST /api/organizations/{org_id}/invitations` | `organizations.ts:inviteToOrganization` | `{ email, role, expires_hours? }` | `201` `OrganizationInviteResponse` (hashed token in DB) | Org owner / `Project Manager` |
| `POST /api/organizations/invitations/accept` | `organizations.ts:acceptOrgInvitation` | `{ token }` (also supports `/invitations/{token}/accept`) | `200` `OrganizationMemberResponse` (`403` email mismatch, `400` expired) | Authenticated user matching invite email |
| `DELETE /api/organizations/{org_id}/members/{user_id}` | `organizations.ts:revokeOrgMember` | None | `204` Empty (revokes org access immediately) | Org owner / `Project Manager` |
| `GET /api/projects/{project_id}/members` | `organizations.ts:listProjectMembers` | None | `200` `ProjectMemberResponse[]` | `PROJECT_READ` + project access |
| `POST /api/projects/{project_id}/members` | `organizations.ts:addProjectMember` | `{ email, role }` | `201` `ProjectMemberResponse` | Owner / org `Project Manager` |
| `DELETE /api/projects/{project_id}/members/{user_id}` | `organizations.ts:removeProjectMember` | None | `204` Empty | Owner / org `Project Manager` |
| `GET /api/projects/{project_id}/conversations` | `workspace.ts:listConversations` | None | `200` `ConversationResponse[]` | `CONVERSATION_READ` + project access |
| `POST /api/projects/{project_id}/conversations/upload` | `workspace.ts:uploadConversationDocument` | `multipart/form-data`: `file`, `save_immediately` | `201` `{ filename, size_bytes, extracted_text, conversation }` | `CONVERSATION_WRITE` + project access |
| `POST /api/analysis/{project_id}` | `workspace.ts:triggerAnalysis` | `{ content?, conversation_id?, input_type?, mode?, confirm_replace? }` | `200` `AnalysisResultResponse` (incl. `quality_metrics`, auxiliary signals) | `ANALYSIS_RUN` + project access + AI rate limit |
| `POST /api/analysis/{project_id}/preview` | `workspace.ts:previewAnalysis` | `{ content?, conversation_id?, input_type? }` | `200` non-mutating `AnalysisResultResponse` | `ANALYSIS_RUN` + project access + AI rate limit |
| `GET /api/analysis/{project_id}` | `workspace.ts:getLatestAnalysis` | None | `200` `AnalysisResultResponse` | `ANALYSIS_READ` + project access |
| `GET /api/analysis/{project_id}/history` | `workspace.ts:getAnalysisHistory` | None | `200` `AnalysisHistoryItem[]` | `ANALYSIS_READ` + project access |
| `GET /api/projects/{project_id}/requirements` | `workspace.ts:listRequirements` | `?status=&q=&category=&priority=&sort_by=&sort_dir=&limit=&offset=` | `200` `RequirementResponse[]` | `REQUIREMENT_READ` + project access |
| `POST /api/projects/{project_id}/requirements` | `workspace.ts:createRequirement` | `RequirementCreate` (`acceptance_criteria?`, `reject_duplicates?`) | `201` `RequirementResponse` (`409` if `reject_duplicates=true`) | `REQUIREMENT_WRITE` + project access |
| `PUT /api/requirements/{requirement_id}` | `workspace.ts:updateRequirement` | Partial `RequirementUpdate` (`manually_edited=true`, `change_history`) | `200` `RequirementResponse` | `REQUIREMENT_WRITE` + project access |
| `POST /api/requirements/{requirement_id}/validate` | `workspace.ts:validateRequirement` | None | `200` `RequirementResponse` | `REQUIREMENT_VALIDATE` + project access |
| `DELETE /api/requirements/{requirement_id}` | `workspace.ts:deleteRequirement` | None | `204` Empty | `REQUIREMENT_DELETE` + project access |
| `GET /api/projects/{project_id}/clarifications` | `ClarificationCenter` / REST | `?status=pending\|answered\|confirmed\|all` | `200` `ClarificationQuestionResponse[]` | `CLARIFICATION_READ` + project access |
| `POST /api/projects/{project_id}/clarifications` | `workspace.ts:createClarification` | `{ requirement_id?, question, reason? }` | `201` `ClarificationQuestionResponse` | `CLARIFICATION_CREATE` + project access |
| `PUT /api/clarifications/{question_id}/answer` | `workspace.ts:answerClarification` | `{ answer, confirm_requirement? }` (supports edit + contradiction detection) | `200` `ClarificationQuestionResponse` | `CLARIFICATION_ANSWER` + project access |
| `POST /api/clarifications/{question_id}/reopen` | `workspace.ts:reopenClarification` | None | `200` `ClarificationQuestionResponse` (`status="pending"`) | `CLARIFICATION_ANSWER` + project access |
| `POST /api/ambiguities/{ambiguity_id}/resolve` | `workspace.ts:resolveAmbiguity` | `{ resolution_note? }` | `200` `AmbiguityResponse` | `AMBIGUITY_WRITE` + project access |
| `PUT /api/ambiguities/{ambiguity_id}` | `workspace.ts:updateAmbiguityStatus` | `{ resolution_status, ... }` | `200` `AmbiguityResponse` | `AMBIGUITY_WRITE` + project access |
| `POST /api/conflicts/{conflict_id}/resolve` | `workspace.ts:resolveConflict` | `{ resolution_note? }` | `200` `ConflictResponse` | `CONFLICT_WRITE` + project access |
| `PUT /api/conflicts/{conflict_id}` | `workspace.ts:updateConflictStatus` | `{ resolution_status, ... }` | `200` `ConflictResponse` | `CONFLICT_WRITE` + project access |
| `POST /api/projects/{project_id}/brief/generate` | `workspace.ts:generateProjectBrief` | `?preserve_manual_edits=true\|false` | `200` 16-section `ProjectBriefResponse` | `BRIEF_GENERATE` + project access |
| `GET /api/projects/{project_id}/brief` | `workspace.ts:getProjectBrief` | None | `200` `ProjectBriefResponse` (`404` if not yet generated) | `BRIEF_READ` + project access |
| `PUT /api/projects/{project_id}/brief` | `workspace.ts:updateProjectBrief` | `ProjectBriefUpdate` (with optional `expected_version`) | `200` `ProjectBriefResponse` (`409` on version mismatch) | `BRIEF_EDIT` + project access |
| `POST /api/projects/{project_id}/brief/regenerate-section` | `workspace.ts:regenerateBriefSection` | `{ section }` (1 of 16 brief section keys) | `200` `ProjectBriefResponse` | `BRIEF_EDIT` + project access |
| `POST /api/projects/{project_id}/brief/approve` | `workspace.ts:approveProjectBrief` | None (validates core completeness) | `200` `ProjectBriefResponse` (`approval_status="approved"`) | `BRIEF_EDIT` + project access |
| `GET /api/projects/{project_id}/brief/versions` | `workspace.ts:listBriefVersions` | None | `200` `BriefVersionResponse[]` | `BRIEF_READ` + project access |
| `GET /api/projects/{project_id}/brief/versions/compare` | `workspace.ts:compareBriefVersions` | `?from_version=&to_version=` | `200` `BriefVersionCompareResponse` | `BRIEF_READ` + project access |
| `POST /api/projects/{project_id}/brief/versions/{version_number}/restore` | `workspace.ts:restoreBriefVersion` | None | `200` `ProjectBriefResponse` | `BRIEF_EDIT` + project access |
| `GET /api/projects/{project_id}/brief/export` | `workspace.ts:exportProjectBrief` | `?format=pdf\|docx\|markdown` | `200` binary PDF / DOCX or UTF-8 Markdown stream | `BRIEF_EXPORT` (+ `BRIEF_GENERATE` if missing) + project access |

## 2. Frontend Next.js Asset Routes (Frontend-Only App Router Handlers)

| Method & Path | Consumer | Purpose |
| :--- | :--- | :--- |
| `GET /background/[filename]` | `hero-frames.ts` -> `hero-sequence-canvas.tsx` | Streams the 39 tracked `_000.jpg`–`_038.jpg` JPEGs from `Frontend/Background/` with `ETag` `304` support |
| `GET /blank-page-bg` | `app/page.tsx` | Streams `Frontend/blank page bg/Vivid Impasto Botanical Garden.webp` with `ETag` `304` support |

## 3. Additional Backend Capabilities (REST / OpenAPI `/docs`)

- **System Health**: `GET /health`, `GET /health/ready`
- **Account & Security**: `POST /api/auth/forgot-password`, `POST /api/auth/reset-password`, `POST /api/auth/verify-email`, `POST /api/auth/resend-verification`, `GET /api/auth/me`, `GET /api/users/me`, `GET /api/users/me/permissions`, `PUT /api/users/me`, `PUT /api/users/me/password`
- **Extended Project, Conversation & Issue CRUD**: `GET /api/projects/{project_id}`, `POST /api/projects/{project_id}/conversations`, `GET/PUT/DELETE /api/conversations/{conversation_id}`, `GET/DELETE /api/ambiguities/*`, `GET/DELETE /api/conflicts/*`
- **Asynchronous Background Jobs & File Storage**: `GET /api/analysis/providers/status`, `POST /api/analysis/{project_id}/async` (`409` duplicate active job guard), `POST /api/projects/{project_id}/brief/generate/async`, `GET /api/projects/{project_id}/files`, `GET /api/files/{file_id}/download`, `DELETE /api/files/{file_id}`, `POST /api/files/cleanup`, `GET /api/jobs`, `GET /api/jobs/{job_id}`, `POST /api/jobs/cleanup`
