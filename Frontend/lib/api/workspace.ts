import { apiDownloadBlob, apiRequest, apiUploadWithProgress } from "./client.ts";

export type ProjectStatus = "draft" | "analysed" | "clarifying" | "brief_ready" | "archived";
export type RequirementType =
  | "functional"
  | "non_functional"
  | "business"
  | "user"
  | "technical_constraint"
  | "assumption";
export type RequirementPriority = "high" | "medium" | "low";
export type RequirementStatus =
  | "confirmed"
  | "unclear"
  | "missing"
  | "assumption"
  | "pending_review"
  | "validated";
export type ResolutionStatus = "open" | "resolved" | "dismissed";
export type SeverityLevel = "high" | "medium" | "low";
export type AnalysisMode = "safe_merge" | "replace" | "preview";
export type ConversationInputType = "text" | "document";
export type BriefExportFormat = "pdf" | "docx" | "markdown";

export type BriefSectionName =
  | "project_overview"
  | "executive_summary"
  | "problem_statement"
  | "project_objectives"
  | "target_users"
  | "scope"
  | "out_of_scope"
  | "functional_requirements"
  | "non_functional_requirements"
  | "acceptance_criteria"
  | "implementation_considerations"
  | "assumptions"
  | "constraints"
  | "dependencies"
  | "unresolved_questions"
  | "risks_and_recommendations";

export type ProjectRecord = {
  id: number;
  user_id: number;
  organization_id?: number | null;
  project_name: string;
  project_description: string;
  project_status: ProjectStatus | string;
  archived_at?: string | null;
  effective_role?: string | null;
  created_at: string;
  updated_at: string;
};

export type ConversationRecord = {
  id: number;
  project_id: number;
  original_content: string;
  input_type: ConversationInputType | string;
  source_filename: string | null;
  created_at: string;
};

export type DocumentExtractionResult = {
  filename: string;
  size_bytes: number;
  extracted_text: string;
  conversation: ConversationRecord | null;
};

export type RequirementRecord = {
  id: number;
  project_id: number;
  conversation_id: number | null;
  requirement_title: string;
  requirement_description: string;
  requirement_type: RequirementType | string;
  category: string;
  priority: RequirementPriority;
  confidence_score: number;
  status: RequirementStatus;
  source_reference: string | null;
  original_statement?: string | null;
  evidence_source?: string | null;
  classification_reason?: string | null;
  recommended_clarification_question?: string | null;
  acceptance_criteria?: string[];
  manually_edited?: boolean;
  duplicate_warning?: string | null;
  change_history?: Array<Record<string, unknown>>;
  created_at: string;
  updated_at: string;
};

export type AmbiguityRecord = {
  id: number;
  project_id: number;
  requirement_id: number | null;
  ambiguous_statement: string;
  explanation: string;
  suggested_clarification: string;
  severity: SeverityLevel | string;
  resolution_status: ResolutionStatus | string;
  resolution_note?: string | null;
  resolved_at?: string | null;
  resolved_by_user_id?: number | null;
  created_at: string;
};

export type ConflictRecord = {
  id: number;
  project_id: number;
  requirement_id: number | null;
  conflicting_statement: string;
  explanation: string;
  severity: SeverityLevel | string;
  resolution_status: ResolutionStatus | string;
  resolution_note?: string | null;
  resolved_at?: string | null;
  resolved_by_user_id?: number | null;
  created_at: string;
};

export type ClarificationRecord = {
  id: number;
  project_id: number;
  requirement_id: number | null;
  question: string;
  reason: string;
  answer: string | null;
  status: "pending" | "answered" | "confirmed";
  contradiction_warning?: string | null;
  answered_at?: string | null;
  resolved_at?: string | null;
  history?: Array<Record<string, unknown>>;
  created_at: string;
  updated_at: string;
};

export type UploadedFileRecord = {
  id: number;
  project_id: number;
  user_id?: number | null;
  conversation_id?: number | null;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  sha256_checksum: string;
  created_at: string;
};

export type QualityMetrics = {
  clarity_score?: number;
  completeness_score?: number;
  testability_score?: number;
  clarity_explanation?: string;
  completeness_explanation?: string;
  testability_explanation?: string;
  improvement_actions?: string[];
  duplicate_count?: number;
  conflict_count?: number;
  ambiguity_count?: number;
  missing_count?: number;
  warnings?: string[];
};

export type AnalysisResultRecord = {
  project_id: number;
  project_summary: string;
  provider: string;
  is_fallback: boolean;
  fallback_reason?: string | null;
  mode?: AnalysisMode | string;
  preserved_confirmed_count?: number;
  confidence_note: string;
  requirements: RequirementRecord[];
  ambiguities: AmbiguityRecord[];
  conflicts: ConflictRecord[];
  clarification_questions: ClarificationRecord[];
  assumptions: string[];
  recommendations: string[];
  constraints?: string[];
  dependencies?: string[];
  user_roles?: string[];
  risks?: string[];
  acceptance_criteria?: string[];
  quality_metrics?: QualityMetrics;
  counts: {
    confirmed: number;
    unclear: number;
    missing: number;
    assumption?: number;
    pending_review: number;
  };
};

export type AnalysisHistoryRecord = {
  id: number;
  project_id: number;
  conversation_id: number | null;
  provider: string;
  is_fallback: boolean;
  mode?: AnalysisMode | string;
  version_number?: number;
  summary: string;
  result_snapshot: Record<string, unknown>;
  quality_metrics?: QualityMetrics;
  constraints?: string[];
  dependencies?: string[];
  user_roles?: string[];
  risks?: string[];
  created_at: string;
};

export type ProjectBriefRecord = {
  id: number;
  project_id: number;
  project_overview: string;
  executive_summary: string;
  problem_statement: string;
  project_objectives: string[];
  target_users: string[];
  scope: string[];
  out_of_scope: string[];
  functional_requirements: string[];
  non_functional_requirements: string[];
  acceptance_criteria?: string[];
  implementation_considerations?: string[];
  assumptions: string[];
  constraints: string[];
  dependencies: string[];
  unresolved_questions: string[];
  risks_and_recommendations: string[];
  edited_sections?: string[];
  section_sources?: Record<string, string>;
  incomplete_sections?: string[];
  approval_status?: "draft" | "approved" | string;
  approved_at?: string | null;
  approved_by_user_id?: number | null;
  version?: number;
  generated_by: string;
  generated_at: string;
  updated_at: string;
};

export type ProjectBriefUpdatePayload = Partial<
  Omit<
    ProjectBriefRecord,
    | "id"
    | "project_id"
    | "generated_by"
    | "generated_at"
    | "updated_at"
    | "edited_sections"
    | "section_sources"
    | "incomplete_sections"
    | "approval_status"
    | "approved_at"
    | "approved_by_user_id"
    | "version"
  >
> & {
  expected_version?: number;
};

export type BriefVersionRecord = {
  id: number;
  project_id: number;
  brief_id: number;
  version_number: number;
  change_note: string;
  created_by_user_id?: number | null;
  snapshot: Record<string, unknown>;
  created_at: string;
};

export type BriefSectionDiffRecord = {
  section: string;
  label: string;
  changed: boolean;
  from_value: unknown;
  to_value: unknown;
};

export type BriefVersionCompareRecord = {
  project_id: number;
  from_version: number;
  to_version: number;
  changed_count: number;
  diffs: BriefSectionDiffRecord[];
};

export type ActivityLogRecord = {
  id: number;
  user_id?: number | null;
  project_id?: number | null;
  organization_id?: number | null;
  action: string;
  entity_type: string;
  entity_id?: number | null;
  summary: string;
  metadata?: Record<string, unknown>;
  created_at: string;
};

export type WorkspaceDashboardRecord = {
  total_projects: number;
  active_projects: number;
  archived_projects: number;
  total_requirements: number;
  confirmed_requirements: number;
  unresolved_requirements: number;
  pending_clarifications: number;
  open_ambiguities: number;
  open_conflicts: number;
  recent_briefs: Array<{
    id: number;
    project_id: number;
    project_name: string;
    version: number;
    approval_status: string;
    updated_at: string;
  }>;
  recent_analyses: Array<{
    id: number;
    project_id: number;
    project_name: string;
    provider: string;
    mode: string;
    version_number: number;
    created_at: string;
  }>;
  recent_activity: ActivityLogRecord[];
};

export type ListProjectsParams = {
  q?: string;
  status?: string;
  organization_id?: number;
  include_archived?: boolean;
  sort_by?: "updated_at" | "created_at" | "project_name" | "id";
  sort_dir?: "asc" | "desc";
};

function buildQuery(params?: Record<string, string | number | boolean | undefined | null>): string {
  if (!params) return "";
  const search = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") {
      search.set(k, String(v));
    }
  }
  const qs = search.toString();
  return qs ? `?${qs}` : "";
}

export function listProjects(
  signalOrParams?: AbortSignal | ListProjectsParams,
  signal?: AbortSignal,
): Promise<ProjectRecord[]> {
  if (signalOrParams instanceof AbortSignal || signalOrParams === undefined) {
    return apiRequest<ProjectRecord[]>("/projects", { method: "GET", signal: signalOrParams });
  }
  const qs = buildQuery(signalOrParams);
  return apiRequest<ProjectRecord[]>(`/projects${qs}`, { method: "GET", signal });
}

export function createProject(payload: {
  project_name: string;
  project_description: string;
  organization_id?: number | null;
}): Promise<ProjectRecord> {
  return apiRequest<ProjectRecord>("/projects", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateProject(
  projectId: number,
  payload: {
    project_name?: string;
    project_description?: string;
    project_status?: ProjectStatus;
  },
): Promise<ProjectRecord> {
  return apiRequest<ProjectRecord>(`/projects/${projectId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function archiveProject(projectId: number): Promise<ProjectRecord> {
  return apiRequest<ProjectRecord>(`/projects/${projectId}/archive`, { method: "POST" });
}

export function unarchiveProject(projectId: number): Promise<ProjectRecord> {
  return apiRequest<ProjectRecord>(`/projects/${projectId}/unarchive`, { method: "POST" });
}

export function deleteProject(projectId: number): Promise<void> {
  return apiRequest<void>(`/projects/${projectId}`, { method: "DELETE" });
}

export function listConversations(
  projectId: number,
  signal?: AbortSignal,
): Promise<ConversationRecord[]> {
  return apiRequest<ConversationRecord[]>(`/projects/${projectId}/conversations`, {
    method: "GET",
    signal,
  });
}

export function uploadConversationDocument(
  projectId: number,
  file: File,
  saveImmediately = false,
  onProgress?: (percent: number) => void,
): Promise<DocumentExtractionResult> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("save_immediately", String(saveImmediately));
  if (onProgress) {
    return apiUploadWithProgress<DocumentExtractionResult>(
      `/projects/${projectId}/conversations/upload`,
      formData,
      { timeoutMs: 60_000, onProgress },
    );
  }
  return apiRequest<DocumentExtractionResult>(`/projects/${projectId}/conversations/upload`, {
    method: "POST",
    body: formData,
    timeoutMs: 60_000,
  });
}

export function listProjectFiles(
  projectId: number,
  signal?: AbortSignal,
): Promise<UploadedFileRecord[]> {
  return apiRequest<UploadedFileRecord[]>(`/projects/${projectId}/files`, {
    method: "GET",
    signal,
  });
}

export function deleteUploadedFile(fileId: number): Promise<void> {
  return apiRequest<void>(`/files/${fileId}`, { method: "DELETE" });
}

export function triggerAnalysis(
  projectId: number,
  payload: {
    content?: string;
    conversation_id?: number;
    input_type?: ConversationInputType;
    mode?: AnalysisMode;
    confirm_replace?: boolean;
  },
): Promise<AnalysisResultRecord> {
  return apiRequest<AnalysisResultRecord>(`/analysis/${projectId}`, {
    method: "POST",
    body: JSON.stringify(payload),
    timeoutMs: 120_000,
  });
}

export function previewAnalysis(
  projectId: number,
  payload: {
    content?: string;
    conversation_id?: number;
    input_type?: ConversationInputType;
  },
): Promise<AnalysisResultRecord> {
  return apiRequest<AnalysisResultRecord>(`/analysis/${projectId}/preview`, {
    method: "POST",
    body: JSON.stringify({ ...payload, mode: "preview" }),
    timeoutMs: 120_000,
  });
}

export function getLatestAnalysis(
  projectId: number,
  signal?: AbortSignal,
): Promise<AnalysisResultRecord> {
  return apiRequest<AnalysisResultRecord>(`/analysis/${projectId}`, { method: "GET", signal });
}

export function getAnalysisHistory(
  projectId: number,
  signal?: AbortSignal,
): Promise<AnalysisHistoryRecord[]> {
  return apiRequest<AnalysisHistoryRecord[]>(`/analysis/${projectId}/history`, {
    method: "GET",
    signal,
  });
}

export function listRequirements(
  projectId: number,
  params?: {
    q?: string;
    status?: string;
    category?: string;
    priority?: string;
    sort_by?: string;
    sort_dir?: "asc" | "desc";
  },
  signal?: AbortSignal,
): Promise<RequirementRecord[]> {
  const qs = buildQuery(params);
  return apiRequest<RequirementRecord[]>(`/projects/${projectId}/requirements${qs}`, {
    method: "GET",
    signal,
  });
}

export function createRequirement(
  projectId: number,
  payload: {
    requirement_title: string;
    requirement_description: string;
    requirement_type?: RequirementType;
    category?: string;
    priority?: RequirementPriority;
    status?: RequirementStatus;
    acceptance_criteria?: string[];
  },
): Promise<RequirementRecord> {
  return apiRequest<RequirementRecord>(`/projects/${projectId}/requirements`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateRequirement(
  requirementId: number,
  payload: {
    requirement_title?: string;
    requirement_description?: string;
    requirement_type?: RequirementType;
    priority?: RequirementPriority;
    status?: RequirementStatus;
    category?: string;
    acceptance_criteria?: string[];
  },
): Promise<RequirementRecord> {
  return apiRequest<RequirementRecord>(`/requirements/${requirementId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function validateRequirement(requirementId: number): Promise<RequirementRecord> {
  return apiRequest<RequirementRecord>(`/requirements/${requirementId}/validate`, {
    method: "POST",
  });
}

export function deleteRequirement(requirementId: number): Promise<void> {
  return apiRequest<void>(`/requirements/${requirementId}`, { method: "DELETE" });
}

export function createClarification(
  projectId: number,
  payload: { requirement_id?: number | null; question: string; reason?: string },
): Promise<ClarificationRecord> {
  return apiRequest<ClarificationRecord>(`/projects/${projectId}/clarifications`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateClarification(
  questionId: number,
  payload: { requirement_id?: number | null; question?: string; reason?: string },
): Promise<ClarificationRecord> {
  return apiRequest<ClarificationRecord>(`/clarifications/${questionId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function answerClarification(
  questionId: number,
  payload: { answer: string; confirm_requirement?: boolean },
): Promise<ClarificationRecord> {
  return apiRequest<ClarificationRecord>(`/clarifications/${questionId}/answer`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function reopenClarification(questionId: number): Promise<ClarificationRecord> {
  return apiRequest<ClarificationRecord>(`/clarifications/${questionId}/reopen`, {
    method: "POST",
  });
}

export function resolveAmbiguity(
  ambiguityId: number,
  resolutionNote?: string,
  options?: { updateLinkedRequirement?: boolean; confirmRequirement?: boolean },
): Promise<AmbiguityRecord> {
  return apiRequest<AmbiguityRecord>(`/ambiguities/${ambiguityId}/resolve`, {
    method: "POST",
    body: JSON.stringify({
      resolution_note: resolutionNote ?? null,
      update_linked_requirement: options?.updateLinkedRequirement ?? true,
      confirm_requirement: options?.confirmRequirement ?? true,
    }),
  });
}

export function updateAmbiguityStatus(
  ambiguityId: number,
  resolutionStatus: ResolutionStatus,
): Promise<AmbiguityRecord> {
  return apiRequest<AmbiguityRecord>(`/ambiguities/${ambiguityId}`, {
    method: "PUT",
    body: JSON.stringify({ resolution_status: resolutionStatus }),
  });
}

export function resolveConflict(
  conflictId: number,
  resolutionNote?: string,
): Promise<ConflictRecord> {
  return apiRequest<ConflictRecord>(`/conflicts/${conflictId}/resolve`, {
    method: "POST",
    body: JSON.stringify({ resolution_note: resolutionNote ?? null }),
  });
}

export function updateConflictStatus(
  conflictId: number,
  resolutionStatus: ResolutionStatus,
): Promise<ConflictRecord> {
  return apiRequest<ConflictRecord>(`/conflicts/${conflictId}`, {
    method: "PUT",
    body: JSON.stringify({ resolution_status: resolutionStatus }),
  });
}

export function generateProjectBrief(
  projectId: number,
  preserveManualEdits = true,
): Promise<ProjectBriefRecord> {
  return apiRequest<ProjectBriefRecord>(
    `/projects/${projectId}/brief/generate?preserve_manual_edits=${String(preserveManualEdits)}`,
    {
      method: "POST",
      timeoutMs: 120_000,
    },
  );
}

export function getProjectBrief(
  projectId: number,
  signal?: AbortSignal,
): Promise<ProjectBriefRecord> {
  return apiRequest<ProjectBriefRecord>(`/projects/${projectId}/brief`, { method: "GET", signal });
}

export function updateProjectBrief(
  projectId: number,
  payload: ProjectBriefUpdatePayload,
): Promise<ProjectBriefRecord> {
  return apiRequest<ProjectBriefRecord>(`/projects/${projectId}/brief`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function regenerateBriefSection(
  projectId: number,
  section: BriefSectionName,
): Promise<ProjectBriefRecord> {
  return apiRequest<ProjectBriefRecord>(`/projects/${projectId}/brief/regenerate-section`, {
    method: "POST",
    body: JSON.stringify({ section }),
    timeoutMs: 120_000,
  });
}

export function approveProjectBrief(projectId: number): Promise<ProjectBriefRecord> {
  return apiRequest<ProjectBriefRecord>(`/projects/${projectId}/brief/approve`, {
    method: "POST",
  });
}

export function listBriefVersions(
  projectId: number,
  signal?: AbortSignal,
): Promise<BriefVersionRecord[]> {
  return apiRequest<BriefVersionRecord[]>(`/projects/${projectId}/brief/versions`, {
    method: "GET",
    signal,
  });
}

export function compareBriefVersions(
  projectId: number,
  fromVersion: number,
  toVersion: number,
): Promise<BriefVersionCompareRecord> {
  return apiRequest<BriefVersionCompareRecord>(
    `/projects/${projectId}/brief/versions/compare?from_version=${fromVersion}&to_version=${toVersion}`,
    { method: "GET" },
  );
}

export function restoreBriefVersion(
  projectId: number,
  versionNumber: number,
): Promise<ProjectBriefRecord> {
  return apiRequest<ProjectBriefRecord>(
    `/projects/${projectId}/brief/versions/${versionNumber}/restore`,
    { method: "POST" },
  );
}

export function exportProjectBrief(
  projectId: number,
  format: BriefExportFormat = "pdf",
): Promise<Blob> {
  return apiDownloadBlob(`/projects/${projectId}/brief/export?format=${format}`, {
    timeoutMs: 120_000,
  });
}

export function exportProjectBriefPdf(projectId: number): Promise<Blob> {
  return exportProjectBrief(projectId, "pdf");
}

export function getWorkspaceDashboard(signal?: AbortSignal): Promise<WorkspaceDashboardRecord> {
  return apiRequest<WorkspaceDashboardRecord>("/workspace/dashboard", { method: "GET", signal });
}

export function getProjectActivity(
  projectId: number,
  limit = 25,
  signal?: AbortSignal,
): Promise<ActivityLogRecord[]> {
  return apiRequest<ActivityLogRecord[]>(`/projects/${projectId}/activity?limit=${limit}`, {
    method: "GET",
    signal,
  });
}

export function submitConversation(
  projectId: number,
  payload: {
    original_content: string;
    input_type?: ConversationInputType;
    source_filename?: string | null;
  },
): Promise<ConversationRecord> {
  return apiRequest<ConversationRecord>(`/projects/${projectId}/conversations`, {
    method: "POST",
    body: JSON.stringify({ input_type: "text", ...payload }),
  });
}

export function analyzeProject(projectId: number, content: string): Promise<AnalysisResultRecord> {
  return triggerAnalysis(projectId, { content });
}

export function generateBrief(projectId: number): Promise<ProjectBriefRecord> {
  return generateProjectBrief(projectId);
}

export function exportBriefPdf(projectId: number): Promise<Blob> {
  return exportProjectBriefPdf(projectId);
}
