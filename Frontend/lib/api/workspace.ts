import { apiDownloadBlob, apiRequest } from "@/lib/api/client";

export type ProjectRecord = {
  id: number;
  user_id: number;
  project_name: string;
  project_description: string;
  project_status: string;
  created_at: string;
  updated_at: string;
};

export type ConversationRecord = {
  id: number;
  project_id: number;
  original_content: string;
  input_type: string;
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
  requirement_type: string;
  category: string;
  priority: "high" | "medium" | "low";
  confidence_score: number;
  status: "confirmed" | "unclear" | "missing" | "pending_review" | "validated";
  source_reference: string | null;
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
  severity: string;
  resolution_status: string;
  created_at: string;
};

export type ConflictRecord = {
  id: number;
  project_id: number;
  requirement_id: number | null;
  conflicting_statement: string;
  explanation: string;
  severity: string;
  resolution_status: string;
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
  created_at: string;
  updated_at: string;
};

export type AnalysisResultRecord = {
  project_id: number;
  project_summary: string;
  provider: string;
  is_fallback: boolean;
  fallback_reason?: string | null;
  confidence_note: string;
  requirements: RequirementRecord[];
  ambiguities: AmbiguityRecord[];
  conflicts: ConflictRecord[];
  clarification_questions: ClarificationRecord[];
  assumptions: string[];
  recommendations: string[];
  counts: {
    confirmed: number;
    unclear: number;
    missing: number;
    pending_review: number;
  };
};

export type AnalysisHistoryRecord = {
  id: number;
  project_id: number;
  conversation_id: number | null;
  provider: string;
  is_fallback: boolean;
  summary: string;
  result_snapshot: Record<string, unknown>;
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
  assumptions: string[];
  constraints: string[];
  dependencies: string[];
  unresolved_questions: string[];
  risks_and_recommendations: string[];
  generated_by: string;
  generated_at: string;
  updated_at: string;
};

export function listProjects(): Promise<ProjectRecord[]> {
  return apiRequest<ProjectRecord[]>("/projects", { method: "GET" });
}

export function createProject(payload: {
  project_name: string;
  project_description: string;
}): Promise<ProjectRecord> {
  return apiRequest<ProjectRecord>("/projects", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateProject(
  projectId: number,
  payload: { project_name?: string; project_description?: string; project_status?: string },
): Promise<ProjectRecord> {
  return apiRequest<ProjectRecord>(`/projects/${projectId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function deleteProject(projectId: number): Promise<void> {
  return apiRequest<void>(`/projects/${projectId}`, { method: "DELETE" });
}

export function listConversations(projectId: number): Promise<ConversationRecord[]> {
  return apiRequest<ConversationRecord[]>(`/projects/${projectId}/conversations`, {
    method: "GET",
  });
}

export function uploadConversationDocument(
  projectId: number,
  file: File,
  saveImmediately = false,
): Promise<DocumentExtractionResult> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("save_immediately", String(saveImmediately));
  return apiRequest<DocumentExtractionResult>(`/projects/${projectId}/conversations/upload`, {
    method: "POST",
    body: formData,
  });
}

export function triggerAnalysis(
  projectId: number,
  payload: { content?: string; conversation_id?: number; input_type?: string },
): Promise<AnalysisResultRecord> {
  return apiRequest<AnalysisResultRecord>(`/analysis/${projectId}`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getLatestAnalysis(projectId: number): Promise<AnalysisResultRecord> {
  return apiRequest<AnalysisResultRecord>(`/analysis/${projectId}`, { method: "GET" });
}

export function getAnalysisHistory(projectId: number): Promise<AnalysisHistoryRecord[]> {
  return apiRequest<AnalysisHistoryRecord[]>(`/analysis/${projectId}/history`, { method: "GET" });
}

export function createRequirement(
  projectId: number,
  payload: {
    requirement_title: string;
    requirement_description: string;
    requirement_type?: string;
    category?: string;
    priority?: "high" | "medium" | "low";
    status?: string;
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
    priority?: "high" | "medium" | "low";
    status?: string;
    category?: string;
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

export function answerClarification(
  questionId: number,
  payload: { answer: string; confirm_requirement?: boolean },
): Promise<ClarificationRecord> {
  return apiRequest<ClarificationRecord>(`/clarifications/${questionId}/answer`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function generateProjectBrief(projectId: number): Promise<ProjectBriefRecord> {
  return apiRequest<ProjectBriefRecord>(`/projects/${projectId}/brief/generate`, {
    method: "POST",
  });
}

export function getProjectBrief(projectId: number): Promise<ProjectBriefRecord> {
  return apiRequest<ProjectBriefRecord>(`/projects/${projectId}/brief`, { method: "GET" });
}

export function updateProjectBrief(
  projectId: number,
  payload: Partial<ProjectBriefRecord>,
): Promise<ProjectBriefRecord> {
  return apiRequest<ProjectBriefRecord>(`/projects/${projectId}/brief`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function exportProjectBriefPdf(projectId: number): Promise<Blob> {
  return apiDownloadBlob(`/projects/${projectId}/brief/export`);
}
