"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useAuthModal } from "@/components/auth/auth-modal-provider";
import { ApiRequestError } from "@/lib/api/client";
import {
  acceptOrgInvitation,
  addProjectMember,
  createOrganization,
  inviteToOrganization,
  listOrganizations,
  listProjectMembers,
  removeProjectMember,
  type OrganizationRecord,
  type ProjectMemberRecord,
} from "@/lib/api/organizations";
import {
  answerClarification,
  approveProjectBrief,
  archiveProject,
  compareBriefVersions,
  createClarification,
  createProject,
  createRequirement,
  deleteProject,
  deleteRequirement,
  deleteUploadedFile,
  exportProjectBrief,
  generateProjectBrief,
  getAnalysisHistory,
  getLatestAnalysis,
  getProjectActivity,
  getProjectBrief,
  getWorkspaceDashboard,
  listBriefVersions,
  listConversations,
  listProjectFiles,
  listProjects,
  previewAnalysis,
  regenerateBriefSection,
  reopenClarification,
  resolveAmbiguity,
  resolveConflict,
  restoreBriefVersion,
  triggerAnalysis,
  unarchiveProject,
  updateAmbiguityStatus,
  updateClarification,
  updateConflictStatus,
  updateProject,
  updateProjectBrief,
  updateRequirement,
  uploadConversationDocument,
  validateRequirement,
  type ActivityLogRecord,
  type AmbiguityRecord,
  type AnalysisHistoryRecord,
  type AnalysisMode,
  type AnalysisResultRecord,
  type BriefExportFormat,
  type BriefSectionName,
  type BriefVersionCompareRecord,
  type BriefVersionRecord,
  type ClarificationRecord,
  type ConflictRecord,
  type ProjectBriefRecord,
  type ProjectBriefUpdatePayload,
  type ProjectRecord,
  type QualityMetrics,
  type RequirementPriority,
  type RequirementRecord,
  type RequirementStatus,
  type UploadedFileRecord,
  type WorkspaceDashboardRecord,
} from "@/lib/api/workspace";
import {
  CLARIFICATION_QUESTIONS,
  PROJECT_BRIEF,
  REQUIREMENTS,
  SAMPLE_CLIENT_REQUEST,
  type Classification,
  type Requirement,
} from "@/lib/sample-data";

export type DemoFilter = "all" | Classification;

type Revision = {
  answer: string;
  status: "pending" | "confirmed";
};

export type DemoRequirement = Requirement & {
  status: Classification;
  pendingReview: boolean;
  answer?: string;
  priority?: "high" | "medium" | "low";
  confidenceScore?: number;
  acceptanceCriteria?: string[];
  originalStatement?: string | null;
  evidenceSource?: string | null;
  classificationReason?: string | null;
  recommendedClarificationQuestion?: string | null;
  changeHistory?: Array<Record<string, unknown>>;
  manuallyEdited?: boolean;
  duplicateWarning?: string | null;
  changeHistoryCount?: number;
  backendId?: number;
};

export type DemoQuestion = {
  id: string;
  text: string;
  reason?: string;
  requirementId: string;
  sampleAnswer?: string;
  answer?: string | null;
  status?: "pending" | "answered" | "confirmed";
  contradictionWarning?: string | null;
  history?: Array<Record<string, unknown>>;
  backendId?: number;
};

export type AnalysisSignals = {
  constraints: string[];
  dependencies: string[];
  user_roles: string[];
  risks: string[];
  acceptance_criteria: string[];
};

const EMPTY_SIGNALS: AnalysisSignals = {
  constraints: [],
  dependencies: [],
  user_roles: [],
  risks: [],
  acceptance_criteria: [],
};

function mapBackendStatus(status: RequirementRecord["status"]): {
  status: Classification;
  pendingReview: boolean;
} {
  if (status === "confirmed" || status === "validated") {
    return { status: "confirmed", pendingReview: false };
  }
  if (status === "assumption") {
    return { status: "assumption", pendingReview: false };
  }
  if (status === "pending_review") {
    return { status: "unclear", pendingReview: true };
  }
  if (status === "missing") {
    return { status: "missing", pendingReview: false };
  }
  return { status: "unclear", pendingReview: false };
}

const ALLOWED_UPLOAD_EXTENSIONS = [".txt", ".md", ".csv", ".json", ".pdf", ".docx", ".xlsx"] as const;
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;

function validateClientFile(file: File): string | null {
  const name = file.name?.trim() || "";
  if (!name) return "Selected file must have a valid filename.";
  const dotIdx = name.lastIndexOf(".");
  const ext = dotIdx >= 0 ? name.slice(dotIdx).toLowerCase() : "";
  if (!(ALLOWED_UPLOAD_EXTENSIONS as readonly string[]).includes(ext)) {
    return `Unsupported file type '${ext || "unknown"}'. Allowed: ${ALLOWED_UPLOAD_EXTENSIONS.join(", ")}.`;
  }
  if (file.size <= 0) return "Selected file is empty.";
  if (file.size > MAX_UPLOAD_BYTES) return "File exceeds the 5.0 MB size limit.";
  return null;
}

function computeLiveQualityMetrics(
  requirements: RequirementRecord[],
  ambiguities: AmbiguityRecord[],
  conflicts: ConflictRecord[],
  baseMetrics: QualityMetrics | null,
): QualityMetrics | null {
  if (requirements.length === 0) return baseMetrics;
  const total = Math.max(1, requirements.length);
  const confirmed = requirements.filter((r) => r.status === "confirmed" || r.status === "validated").length;
  const unclear = requirements.filter((r) => r.status === "unclear" || r.status === "pending_review").length;
  const missing = requirements.filter((r) => r.status === "missing").length;
  const assumptions = requirements.filter((r) => r.status === "assumption").length;
  const withCriteria = requirements.filter((r) => (r.acceptance_criteria?.length ?? 0) > 0).length;
  const openAmbiguities = ambiguities.filter((a) => a.resolution_status === "open").length;
  const openConflicts = conflicts.filter((c) => c.resolution_status === "open").length;

  const clarity_score = Number(
    Math.max(0.15, Math.min(1, 1 - openAmbiguities * 0.12 - unclear * 0.08)).toFixed(2),
  );
  const completeness_score = Number(
    Math.max(
      0.15,
      Math.min(1, (confirmed / total) * (1 - Math.min(0.5, (missing + assumptions * 0.5) * 0.1))),
    ).toFixed(2),
  );
  const testability_score = Number(
    Math.max(0.2, Math.min(1, (confirmed + withCriteria * 0.5) / total)).toFixed(2),
  );

  const improvement_actions: string[] = [];
  if (openAmbiguities > 0 || unclear > 0) {
    improvement_actions.push("Resolve open ambiguities and replace vague wording with measurable SLAs.");
  }
  if (missing > 0) {
    improvement_actions.push("Answer clarification questions for missing gateways, roles, budget, or dates.");
  }
  if (assumptions > 0) {
    improvement_actions.push("Confirm or reject inferred AI assumptions with the client.");
  }
  if (withCriteria < requirements.length) {
    improvement_actions.push("Add explicit acceptance criteria to requirements before generating the brief.");
  }
  if (openConflicts > 0) {
    improvement_actions.push("Resolve conflicting client statements before locking implementation scope.");
  }
  if (improvement_actions.length === 0) {
    improvement_actions.push("All requirements are confirmed and ready for brief sign-off.");
  }

  return {
    ...(baseMetrics ?? {}),
    clarity_score,
    completeness_score,
    testability_score,
    clarity_explanation: `Calculated from ${openAmbiguities} open ambiguity item(s) and ${unclear} unclear requirement(s) across ${requirements.length} total.`,
    completeness_explanation: `${confirmed} of ${requirements.length} requirement(s) confirmed; ${missing} missing area(s) and ${assumptions} assumption(s).`,
    testability_explanation: `${confirmed} confirmed requirement(s) and ${withCriteria} with verifiable acceptance criteria.`,
    improvement_actions,
    ambiguity_count: openAmbiguities,
    conflict_count: openConflicts,
    missing_count: missing,
  };
}

export function useDemoState() {
  const { isAuthenticated } = useAuthModal();

  // Public preview state (unauthenticated)
  const [selectedId, setSelectedId] = useState<string>(REQUIREMENTS[0].id);
  const [filter, setFilter] = useState<DemoFilter>("all");
  const [revisions, setRevisions] = useState<Record<string, Revision>>({});

  // Project filtering & sorting state
  const [projectSearch, setProjectSearch] = useState<string>("");
  const [projectStatusFilter, setProjectStatusFilter] = useState<string>("all");
  const [includeArchived, setIncludeArchived] = useState<boolean>(false);
  const [projectSortBy, setProjectSortBy] = useState<"updated_at" | "created_at" | "project_name">("updated_at");

  // Requirement & clarification filter state
  const [reqSearch, setReqSearch] = useState<string>("");
  const [reqCategory, setReqCategory] = useState<string>("all");
  const [reqPriority, setReqPriority] = useState<"all" | RequirementPriority>("all");
  const [clarificationFilter, setClarificationFilter] = useState<"all" | "pending" | "answered" | "confirmed">("all");

  // Authenticated backend state
  const [projects, setProjects] = useState<ProjectRecord[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<number | null>(null);
  const [requestText, setRequestText] = useState<string>(SAMPLE_CLIENT_REQUEST);
  const [backendRequirements, setBackendRequirements] = useState<RequirementRecord[]>([]);
  const [backendAmbiguities, setBackendAmbiguities] = useState<AmbiguityRecord[]>([]);
  const [backendConflicts, setBackendConflicts] = useState<ConflictRecord[]>([]);
  const [backendQuestions, setBackendQuestions] = useState<ClarificationRecord[]>([]);
  const [backendBrief, setBackendBrief] = useState<ProjectBriefRecord | null>(null);
  const [briefVersions, setBriefVersions] = useState<BriefVersionRecord[]>([]);
  const [briefDiff, setBriefDiff] = useState<BriefVersionCompareRecord | null>(null);

  const [analysisProvider, setAnalysisProvider] = useState<string>("none");
  const [analysisFallback, setAnalysisFallback] = useState<boolean>(false);
  const [fallbackReason, setFallbackReason] = useState<string | null>(null);
  const [analysisHistory, setAnalysisHistory] = useState<AnalysisHistoryRecord[]>([]);
  const [analysisMode, setAnalysisMode] = useState<AnalysisMode>("safe_merge");
  const [previewResult, setPreviewResult] = useState<AnalysisResultRecord | null>(null);
  const [qualityMetrics, setQualityMetrics] = useState<QualityMetrics | null>(null);
  const [analysisSignals, setAnalysisSignals] = useState<AnalysisSignals>(EMPTY_SIGNALS);

  const [dashboard, setDashboard] = useState<WorkspaceDashboardRecord | null>(null);
  const [projectActivity, setProjectActivity] = useState<ActivityLogRecord[]>([]);
  const [organizations, setOrganizations] = useState<OrganizationRecord[]>([]);
  const [projectMembers, setProjectMembers] = useState<ProjectMemberRecord[]>([]);
  const [uploadedFiles, setUploadedFiles] = useState<UploadedFileRecord[]>([]);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [extractedFilePreview, setExtractedFilePreview] = useState<{
    filename: string;
    sizeBytes: number;
    text: string;
  } | null>(null);

  const [isLoadingWorkspace, setIsLoadingWorkspace] = useState<boolean>(false);
  const [hasLoadedProjects, setHasLoadedProjects] = useState<boolean>(false);
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [isSaving, setIsSaving] = useState<boolean>(false);
  const [isExporting, setIsExporting] = useState<boolean>(false);
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);
  const [workspaceNotice, setWorkspaceNotice] = useState<string | null>(null);

  const activeProjectIdRef = useRef<number | null>(null);
  const workspaceEpochRef = useRef<number>(0);
  const projectLoadControllerRef = useRef<AbortController | null>(null);
  const mountedRef = useRef<boolean>(true);

  useEffect(() => {
    activeProjectIdRef.current = activeProjectId;
  }, [activeProjectId]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      projectLoadControllerRef.current?.abort();
    };
  }, []);

  const refreshOverview = useCallback(
    async (signal?: AbortSignal) => {
      if (!isAuthenticated) return;
      try {
        const [dash, orgs] = await Promise.all([
          getWorkspaceDashboard(signal),
          listOrganizations(signal),
        ]);
        if (signal?.aborted || !mountedRef.current) return;
        setDashboard(dash);
        setOrganizations(orgs);
      } catch {
        // Non-blocking overview load
      }
    },
    [isAuthenticated],
  );

  const loadProjectData = useCallback(async (projectId: number) => {
    projectLoadControllerRef.current?.abort();
    const controller = new AbortController();
    projectLoadControllerRef.current = controller;
    const epoch = ++workspaceEpochRef.current;

    setIsLoadingWorkspace(true);
    setWorkspaceError(null);
    setBriefDiff(null);
    setPreviewResult(null);
    try {
      const [analysis, conversations, history, brief, versions, activity, members, files] = await Promise.all([
        getLatestAnalysis(projectId, controller.signal).catch((err) => {
          if (err instanceof ApiRequestError && err.status === 404) {
            return null;
          }
          throw err;
        }),
        listConversations(projectId, controller.signal),
        getAnalysisHistory(projectId, controller.signal),
        getProjectBrief(projectId, controller.signal).catch((err) => {
          if (err instanceof ApiRequestError && err.status === 404) {
            return null;
          }
          throw err;
        }),
        listBriefVersions(projectId, controller.signal).catch(() => [] as BriefVersionRecord[]),
        getProjectActivity(projectId, 20, controller.signal).catch(() => [] as ActivityLogRecord[]),
        listProjectMembers(projectId, controller.signal).catch(() => [] as ProjectMemberRecord[]),
        listProjectFiles(projectId, controller.signal).catch(() => [] as UploadedFileRecord[]),
      ]);

      if (controller.signal.aborted || !mountedRef.current || epoch !== workspaceEpochRef.current) {
        return;
      }

      if (analysis) {
        setBackendRequirements(analysis.requirements);
        setBackendAmbiguities(analysis.ambiguities);
        setBackendConflicts(analysis.conflicts);
        setBackendQuestions(analysis.clarification_questions);
        setAnalysisProvider(analysis.provider);
        setAnalysisFallback(analysis.is_fallback);
        setFallbackReason(analysis.fallback_reason ?? null);
        setQualityMetrics(analysis.quality_metrics ?? null);
        setAnalysisSignals({
          constraints: analysis.constraints ?? [],
          dependencies: analysis.dependencies ?? [],
          user_roles: analysis.user_roles ?? [],
          risks: analysis.risks ?? [],
          acceptance_criteria: analysis.acceptance_criteria ?? [],
        });
        if (analysis.requirements[0]) {
          setSelectedId(String(analysis.requirements[0].id));
        }
      } else {
        setBackendRequirements([]);
        setBackendAmbiguities([]);
        setBackendConflicts([]);
        setBackendQuestions([]);
        setAnalysisProvider("none");
        setAnalysisFallback(false);
        setFallbackReason(null);
        setQualityMetrics(null);
        setAnalysisSignals(EMPTY_SIGNALS);
      }
      setAnalysisHistory(history);
      setRequestText(conversations[0]?.original_content ?? "");
      setBackendBrief(brief);
      setBriefVersions(versions);
      setProjectActivity(activity);
      setProjectMembers(members);
      setUploadedFiles(files);
      setUploadError(null);
      setUploadProgress(null);
      setExtractedFilePreview(null);
    } catch (err) {
      if (
        (err instanceof DOMException && err.name === "AbortError") ||
        controller.signal.aborted ||
        !mountedRef.current ||
        epoch !== workspaceEpochRef.current
      ) {
        return;
      }
      setWorkspaceError(err instanceof Error ? err.message : "Failed to load project workspace.");
    } finally {
      if (mountedRef.current && epoch === workspaceEpochRef.current) {
        setIsLoadingWorkspace(false);
      }
    }
  }, []);

  const refreshProjects = useCallback(
    async (preferredId?: number, signal?: AbortSignal) => {
      if (!isAuthenticated) return;
      const epoch = ++workspaceEpochRef.current;
      setIsLoadingWorkspace(true);
      setWorkspaceError(null);
      try {
        const list = await listProjects(
          {
            q: projectSearch.trim() || undefined,
            status: projectStatusFilter !== "all" ? projectStatusFilter : undefined,
            include_archived: includeArchived || projectStatusFilter === "archived",
            sort_by: projectSortBy,
            sort_dir: projectSortBy === "project_name" ? "asc" : "desc",
          },
          signal,
        );
        if (signal?.aborted || !mountedRef.current || epoch !== workspaceEpochRef.current) {
          return;
        }
        setProjects(list);
        const currentId = activeProjectIdRef.current;
        const targetId =
          preferredId ?? (list.some((p) => p.id === currentId) ? currentId : list[0]?.id ?? null);
        setActiveProjectId(targetId);
        activeProjectIdRef.current = targetId;
        void refreshOverview(signal);
        if (targetId !== null) {
          await loadProjectData(targetId);
        } else {
          setBackendRequirements([]);
          setBackendAmbiguities([]);
          setBackendConflicts([]);
          setBackendQuestions([]);
          setBackendBrief(null);
          setBriefVersions([]);
          setBriefDiff(null);
          setAnalysisHistory([]);
          setProjectActivity([]);
          setProjectMembers([]);
          setQualityMetrics(null);
          setAnalysisSignals(EMPTY_SIGNALS);
          setRequestText("");
        }
      } catch (err) {
        if (
          (err instanceof DOMException && err.name === "AbortError") ||
          signal?.aborted ||
          !mountedRef.current
        ) {
          return;
        }
        setWorkspaceError(err instanceof Error ? err.message : "Unable to load projects.");
      } finally {
        if (mountedRef.current && !signal?.aborted) {
          setIsLoadingWorkspace(false);
          setHasLoadedProjects(true);
        }
      }
    },
    [
      includeArchived,
      isAuthenticated,
      loadProjectData,
      projectSearch,
      projectSortBy,
      projectStatusFilter,
      refreshOverview,
    ],
  );

  useEffect(() => {
    const controller = new AbortController();
    if (isAuthenticated) {
      void refreshProjects(undefined, controller.signal);
    } else {
      workspaceEpochRef.current += 1;
      projectLoadControllerRef.current?.abort();
      activeProjectIdRef.current = null;
      setHasLoadedProjects(false);
      setProjects([]);
      setActiveProjectId(null);
      setBackendRequirements([]);
      setBackendAmbiguities([]);
      setBackendConflicts([]);
      setBackendQuestions([]);
      setBackendBrief(null);
      setBriefVersions([]);
      setBriefDiff(null);
      setAnalysisHistory([]);
      setAnalysisProvider("none");
      setAnalysisFallback(false);
      setFallbackReason(null);
      setQualityMetrics(null);
      setAnalysisSignals(EMPTY_SIGNALS);
      setPreviewResult(null);
      setDashboard(null);
      setProjectActivity([]);
      setOrganizations([]);
      setProjectMembers([]);
      setUploadedFiles([]);
      setUploadProgress(null);
      setUploadError(null);
      setExtractedFilePreview(null);
      setRequestText(SAMPLE_CLIENT_REQUEST);
      setSelectedId(REQUIREMENTS[0].id);
      setWorkspaceError(null);
      setWorkspaceNotice(null);
    }
    return () => {
      controller.abort();
    };
  }, [isAuthenticated, refreshProjects]);

  const selectProject = useCallback(
    async (projectId: number) => {
      setActiveProjectId(projectId);
      activeProjectIdRef.current = projectId;
      await loadProjectData(projectId);
    },
    [loadProjectData],
  );

  const runSavingAction = useCallback(
    async <T>(action: () => Promise<T>, fallbackError: string): Promise<T | null> => {
      setIsSaving(true);
      setWorkspaceError(null);
      try {
        return await action();
      } catch (err) {
        if (mountedRef.current) {
          setWorkspaceError(err instanceof Error ? err.message : fallbackError);
        }
        return null;
      } finally {
        if (mountedRef.current) {
          setIsSaving(false);
        }
      }
    },
    [],
  );

  const handleCreateProject = useCallback(
    async (name: string, description: string, organizationId?: number | null) => {
      setWorkspaceNotice(null);
      return runSavingAction(async () => {
        const created = await createProject({
          project_name: name,
          project_description: description,
          organization_id: organizationId ?? null,
        });
        setWorkspaceNotice(`Project "${created.project_name}" created.`);
        await refreshProjects(created.id);
        return created;
      }, "Failed to create project.");
    },
    [refreshProjects, runSavingAction],
  );

  const handleEditProject = useCallback(
    async (projectId: number, name: string, description: string): Promise<boolean> => {
      const ok = await runSavingAction(async () => {
        const updated = await updateProject(projectId, {
          project_name: name,
          project_description: description,
        });
        setWorkspaceNotice(`Updated project "${updated.project_name}".`);
        await refreshProjects(updated.id);
        return true;
      }, "Failed to update project.");
      return ok === true;
    },
    [refreshProjects, runSavingAction],
  );

  const handleArchiveProject = useCallback(
    async (projectId: number) => {
      await runSavingAction(async () => {
        const updated = await archiveProject(projectId);
        setWorkspaceNotice(`Archived "${updated.project_name}".`);
        await refreshProjects();
        return true;
      }, "Failed to archive project.");
    },
    [refreshProjects, runSavingAction],
  );

  const handleUnarchiveProject = useCallback(
    async (projectId: number) => {
      await runSavingAction(async () => {
        const updated = await unarchiveProject(projectId);
        setWorkspaceNotice(`Restored "${updated.project_name}".`);
        await refreshProjects(updated.id);
        return true;
      }, "Failed to restore archived project.");
    },
    [refreshProjects, runSavingAction],
  );

  const handleDeleteProject = useCallback(
    async (projectId: number) => {
      setWorkspaceNotice(null);
      await runSavingAction(async () => {
        await deleteProject(projectId);
        setWorkspaceNotice("Project deleted.");
        await refreshProjects();
        return true;
      }, "Failed to delete project.");
    },
    [refreshProjects, runSavingAction],
  );

  const handleUploadDocument = useCallback(
    async (file: File) => {
      if (activeProjectId === null) return null;
      const validationError = validateClientFile(file);
      if (validationError) {
        setUploadError(validationError);
        setWorkspaceError(validationError);
        return null;
      }
      setWorkspaceNotice(null);
      setUploadError(null);
      setUploadProgress(5);
      return runSavingAction(async () => {
        try {
          const result = await uploadConversationDocument(
            activeProjectId,
            file,
            true,
            (pct) => {
              if (mountedRef.current) setUploadProgress(pct);
            },
          );
          if (!mountedRef.current) return null;
          setRequestText(result.extracted_text);
          setExtractedFilePreview({
            filename: result.filename,
            sizeBytes: result.size_bytes,
            text: result.extracted_text,
          });
          const files = await listProjectFiles(activeProjectId).catch(() => [] as UploadedFileRecord[]);
          if (mountedRef.current) {
            setUploadedFiles(files);
          }
          setWorkspaceNotice(
            `Processed "${result.filename}" (${result.size_bytes} bytes). Review the extracted text and click "Analyse with AI".`,
          );
          return result.extracted_text;
        } catch (err) {
          if (mountedRef.current) {
            setUploadError(err instanceof Error ? err.message : "Failed to extract document text.");
          }
          throw err;
        } finally {
          if (mountedRef.current) {
            setUploadProgress(null);
          }
        }
      }, "Failed to extract document text.");
    },
    [activeProjectId, runSavingAction],
  );

  const handleDeleteUploadedFile = useCallback(
    async (fileId: number) => {
      await runSavingAction(async () => {
        await deleteUploadedFile(fileId);
        setUploadedFiles((prev) => prev.filter((f) => f.id !== fileId));
        setExtractedFilePreview(null);
        setWorkspaceNotice("Uploaded file removed.");
        return true;
      }, "Failed to remove uploaded file.");
    },
    [runSavingAction],
  );

  const handleRunAnalysis = useCallback(
    async (content: string, modeOverride?: AnalysisMode) => {
      if (activeProjectId === null || isAnalyzing) return;
      const modeToRun = modeOverride ?? analysisMode;
      setIsAnalyzing(true);
      setWorkspaceError(null);
      setWorkspaceNotice(null);
      try {
        if (modeToRun === "preview") {
          const preview = await previewAnalysis(activeProjectId, {
            content,
            input_type: "text",
          });
          if (!mountedRef.current) return;
          setPreviewResult(preview);
          setRequestText(content);
          setWorkspaceNotice(
            `Preview generated (${preview.requirements.length} requirements detected). Saved requirements were not modified.`,
          );
          return;
        }

        const result = await triggerAnalysis(activeProjectId, {
          content,
          input_type: "text",
          mode: modeToRun,
          confirm_replace: modeToRun === "replace",
        });
        if (!mountedRef.current) return;
        setPreviewResult(null);
        setBackendRequirements(result.requirements);
        setBackendAmbiguities(result.ambiguities);
        setBackendConflicts(result.conflicts);
        setBackendQuestions(result.clarification_questions);
        setAnalysisProvider(result.provider);
        setAnalysisFallback(result.is_fallback);
        setFallbackReason(result.fallback_reason ?? null);
        setQualityMetrics(result.quality_metrics ?? null);
        setAnalysisSignals({
          constraints: result.constraints ?? [],
          dependencies: result.dependencies ?? [],
          user_roles: result.user_roles ?? [],
          risks: result.risks ?? [],
          acceptance_criteria: result.acceptance_criteria ?? [],
        });
        setRequestText(content);
        if (result.requirements[0]) {
          setSelectedId(String(result.requirements[0].id));
        }
        try {
          const [history, activity] = await Promise.all([
            getAnalysisHistory(activeProjectId),
            getProjectActivity(activeProjectId, 20),
          ]);
          if (mountedRef.current) {
            setAnalysisHistory(history);
            setProjectActivity(activity);
          }
          void refreshOverview();
        } catch {
          // Non-critical history refresh failure should not mask successful analysis.
        }
        setWorkspaceNotice(
          result.is_fallback
            ? `Deterministic fallback used (${result.fallback_reason ?? "LLM provider unavailable"}).`
            : `AI analysis complete via ${result.provider}.`,
        );
      } catch (err) {
        if (mountedRef.current) {
          setWorkspaceError(err instanceof Error ? err.message : "Analysis failed.");
        }
      } finally {
        if (mountedRef.current) {
          setIsAnalyzing(false);
        }
      }
    },
    [activeProjectId, analysisMode, isAnalyzing, refreshOverview],
  );

  const handleAddRequirement = useCallback(
    async (payload: {
      requirement_title: string;
      requirement_description: string;
      priority: RequirementPriority;
      category: string;
      acceptance_criteria?: string[];
    }): Promise<boolean> => {
      if (activeProjectId === null) return false;
      const result = await runSavingAction(async () => {
        const created = await createRequirement(activeProjectId, {
          ...payload,
          requirement_type: payload.category.toLowerCase().includes("non")
            ? "non_functional"
            : "functional",
          status: "confirmed",
        });
        setBackendRequirements((prev) => [...prev, created]);
        setSelectedId(String(created.id));
        setWorkspaceNotice(
          created.duplicate_warning
            ? `Added "${created.requirement_title}" (${created.duplicate_warning})`
            : `Requirement "${created.requirement_title}" added.`,
        );
        void refreshOverview();
        return true;
      }, "Failed to add requirement.");
      return result === true;
    },
    [activeProjectId, refreshOverview, runSavingAction],
  );

  const handleUpdateRequirementDetails = useCallback(
    async (
      requirementId: number,
      payload: {
        requirement_title?: string;
        requirement_description?: string;
        priority?: RequirementPriority;
        status?: RequirementStatus;
        category?: string;
        acceptance_criteria?: string[];
      },
    ): Promise<boolean> => {
      const result = await runSavingAction(async () => {
        const updated = await updateRequirement(requirementId, payload);
        setBackendRequirements((prev) => prev.map((r) => (r.id === requirementId ? updated : r)));
        setWorkspaceNotice(`Updated "${updated.requirement_title}".`);
        if (activeProjectId !== null) {
          void getProjectActivity(activeProjectId, 20).then(setProjectActivity).catch(() => {});
        }
        return true;
      }, "Failed to update requirement.");
      return result === true;
    },
    [activeProjectId, runSavingAction],
  );

  const handleUpdateRequirementPriority = useCallback(
    async (requirementId: number, priority: RequirementPriority) => {
      await handleUpdateRequirementDetails(requirementId, { priority });
    },
    [handleUpdateRequirementDetails],
  );

  const handleDeleteRequirement = useCallback(
    async (requirementId: number) => {
      await runSavingAction(async () => {
        await deleteRequirement(requirementId);
        setBackendRequirements((prev) => prev.filter((r) => r.id !== requirementId));
        setWorkspaceNotice("Requirement deleted.");
        void refreshOverview();
        return true;
      }, "Failed to delete requirement.");
    },
    [refreshOverview, runSavingAction],
  );

  const handleResolveAmbiguity = useCallback(
    async (
      ambiguityId: number,
      action: "resolved" | "dismissed",
      note?: string,
      options?: { updateLinkedRequirement?: boolean; confirmRequirement?: boolean },
    ) => {
      if (activeProjectId === null) return false;
      const result = await runSavingAction(async () => {
        if (action === "resolved") {
          await resolveAmbiguity(ambiguityId, note, options);
          await loadProjectData(activeProjectId);
        } else {
          // Dismissal never confirms or alters the linked requirement status.
          const updated = await updateAmbiguityStatus(ambiguityId, "dismissed");
          setBackendAmbiguities((prev) => prev.map((a) => (a.id === ambiguityId ? updated : a)));
        }
        setWorkspaceNotice(`Ambiguity marked ${action}.`);
        void refreshOverview();
        return true;
      }, "Failed to update ambiguity.");
      return result === true;
    },
    [activeProjectId, loadProjectData, refreshOverview, runSavingAction],
  );

  const handleResolveConflict = useCallback(
    async (conflictId: number, action: "resolved" | "dismissed", note?: string) => {
      await runSavingAction(async () => {
        const updated =
          action === "resolved"
            ? await resolveConflict(conflictId, note)
            : await updateConflictStatus(conflictId, "dismissed");
        setBackendConflicts((prev) => prev.map((c) => (c.id === conflictId ? updated : c)));
        setWorkspaceNotice(`Conflict marked ${action}.`);
        void refreshOverview();
        return true;
      }, "Failed to update conflict.");
    },
    [refreshOverview, runSavingAction],
  );

  const handleAddClarification = useCallback(
    async (question: string, reason: string, requirementId?: number): Promise<boolean> => {
      if (activeProjectId === null) return false;
      const result = await runSavingAction(async () => {
        const created = await createClarification(activeProjectId, {
          question,
          reason,
          requirement_id: requirementId ?? null,
        });
        setBackendQuestions((prev) => [...prev, created]);
        setWorkspaceNotice("Clarification question added.");
        return true;
      }, "Failed to add question.");
      return result === true;
    },
    [activeProjectId, runSavingAction],
  );

  const handleUpdateClarification = useCallback(
    async (
      questionId: number,
      payload: { question?: string; reason?: string; requirement_id?: number | null },
    ): Promise<boolean> => {
      if (activeProjectId === null) return false;
      const result = await runSavingAction(async () => {
        const updated = await updateClarification(questionId, payload);
        setBackendQuestions((prev) => prev.map((q) => (q.id === questionId ? updated : q)));
        setWorkspaceNotice("Clarification question updated.");
        return true;
      }, "Failed to update clarification question.");
      return result === true;
    },
    [activeProjectId, runSavingAction],
  );

  const handleReopenClarification = useCallback(
    async (questionId: number): Promise<boolean> => {
      if (activeProjectId === null) return false;
      const result = await runSavingAction(async () => {
        await reopenClarification(questionId);
        await loadProjectData(activeProjectId);
        setWorkspaceNotice("Clarification reopened for follow-up.");
        return true;
      }, "Failed to reopen clarification.");
      return result === true;
    },
    [activeProjectId, loadProjectData, runSavingAction],
  );

  const handleGenerateBrief = useCallback(async () => {
    if (activeProjectId === null) return;
    setWorkspaceNotice(null);
    await runSavingAction(async () => {
      const brief = await generateProjectBrief(activeProjectId, true);
      setBackendBrief(brief);
      const versions = await listBriefVersions(activeProjectId).catch(() => [] as BriefVersionRecord[]);
      setBriefVersions(versions);
      setWorkspaceNotice(`Project brief v${brief.version ?? 1} generated from current requirements.`);
      void refreshOverview();
      return true;
    }, "Failed to generate project brief.");
  }, [activeProjectId, refreshOverview, runSavingAction]);

  const handleUpdateBrief = useCallback(
    async (payload: ProjectBriefUpdatePayload): Promise<boolean> => {
      if (activeProjectId === null) return false;
      const result = await runSavingAction(async () => {
        const updated = await updateProjectBrief(activeProjectId, {
          ...payload,
          expected_version: payload.expected_version ?? backendBrief?.version,
        });
        setBackendBrief(updated);
        const versions = await listBriefVersions(activeProjectId).catch(() => [] as BriefVersionRecord[]);
        setBriefVersions(versions);
        setWorkspaceNotice(`Project brief updated to v${updated.version ?? 1}.`);
        return true;
      }, "Failed to update project brief.");
      return result === true;
    },
    [activeProjectId, backendBrief?.version, runSavingAction],
  );

  const handleRegenerateBriefSection = useCallback(
    async (section: BriefSectionName): Promise<boolean> => {
      if (activeProjectId === null) return false;
      const result = await runSavingAction(async () => {
        const updated = await regenerateBriefSection(activeProjectId, section);
        setBackendBrief(updated);
        const versions = await listBriefVersions(activeProjectId).catch(() => [] as BriefVersionRecord[]);
        setBriefVersions(versions);
        setWorkspaceNotice(`Regenerated section "${section}" (v${updated.version ?? 1}).`);
        return true;
      }, "Failed to regenerate brief section.");
      return result === true;
    },
    [activeProjectId, runSavingAction],
  );

  const handleApproveBrief = useCallback(async (): Promise<boolean> => {
    if (activeProjectId === null) return false;
    const result = await runSavingAction(async () => {
      const approved = await approveProjectBrief(activeProjectId);
      setBackendBrief(approved);
      const versions = await listBriefVersions(activeProjectId).catch(() => [] as BriefVersionRecord[]);
      setBriefVersions(versions);
      setWorkspaceNotice(`Brief v${approved.version ?? 1} approved.`);
      void refreshOverview();
      return true;
    }, "Failed to approve brief.");
    return result === true;
  }, [activeProjectId, refreshOverview, runSavingAction]);

  const handleCompareBriefVersions = useCallback(
    async (fromVersion: number, toVersion: number) => {
      if (activeProjectId === null) return null;
      return runSavingAction(async () => {
        const diff = await compareBriefVersions(activeProjectId, fromVersion, toVersion);
        setBriefDiff(diff);
        return diff;
      }, "Failed to compare brief versions.");
    },
    [activeProjectId, runSavingAction],
  );

  const handleRestoreBriefVersion = useCallback(
    async (versionNumber: number): Promise<boolean> => {
      if (activeProjectId === null) return false;
      const result = await runSavingAction(async () => {
        const restored = await restoreBriefVersion(activeProjectId, versionNumber);
        setBackendBrief(restored);
        setBriefDiff(null);
        const versions = await listBriefVersions(activeProjectId).catch(() => [] as BriefVersionRecord[]);
        setBriefVersions(versions);
        setWorkspaceNotice(`Restored brief from v${versionNumber} as v${restored.version ?? 1}.`);
        return true;
      }, "Failed to restore brief version.");
      return result === true;
    },
    [activeProjectId, runSavingAction],
  );

  const handleExportBrief = useCallback(
    async (format: BriefExportFormat = "pdf") => {
      if (activeProjectId === null || isExporting) return;
      setIsExporting(true);
      setWorkspaceError(null);
      try {
        const blob = await exportProjectBrief(activeProjectId, format);
        const url = URL.createObjectURL(blob);
        const anchor = document.createElement("a");
        const activeProject = projects.find((p) => p.id === activeProjectId);
        const safeSlug = (activeProject?.project_name || "briefready")
          .toLowerCase()
          .replace(/[^a-z0-9]+/g, "_");
        const ext = format === "markdown" ? "md" : format;
        anchor.href = url;
        anchor.download = `${safeSlug}_brief.${ext}`;
        document.body.appendChild(anchor);
        anchor.click();
        anchor.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        if (mountedRef.current) {
          setWorkspaceNotice(`Project brief ${format.toUpperCase()} exported.`);
        }
      } catch (err) {
        if (mountedRef.current) {
          setWorkspaceError(err instanceof Error ? err.message : `Failed to export ${format.toUpperCase()}.`);
        }
      } finally {
        if (mountedRef.current) {
          setIsExporting(false);
        }
      }
    },
    [activeProjectId, isExporting, projects],
  );

  const handleExportBriefPdf = useCallback(() => handleExportBrief("pdf"), [handleExportBrief]);

  const handleCreateOrganization = useCallback(
    async (name: string) => {
      return runSavingAction(async () => {
        const org = await createOrganization(name);
        setOrganizations((prev) => [org, ...prev]);
        setWorkspaceNotice(`Organization "${org.name}" created.`);
        return org;
      }, "Failed to create organization.");
    },
    [runSavingAction],
  );

  const handleInviteOrgMember = useCallback(
    async (orgId: number, email: string, role: string) => {
      return runSavingAction(async () => {
        const invite = await inviteToOrganization(orgId, { email, role });
        setWorkspaceNotice(`Invitation created for ${invite.email} (${invite.role}).`);
        return invite;
      }, "Failed to create invitation.");
    },
    [runSavingAction],
  );

  const handleAcceptInviteToken = useCallback(
    async (token: string) => {
      return runSavingAction(async () => {
        const member = await acceptOrgInvitation(token);
        setWorkspaceNotice(`Joined organization as ${member.role}.`);
        await refreshProjects();
        return member;
      }, "Failed to accept invitation.");
    },
    [refreshProjects, runSavingAction],
  );

  const handleAddCollaborator = useCallback(
    async (email: string, role: string) => {
      if (activeProjectId === null) return null;
      return runSavingAction(async () => {
        const member = await addProjectMember(activeProjectId, { email, role });
        setProjectMembers((prev) => {
          const rest = prev.filter((m) => m.user_id !== member.user_id);
          return [...rest, member];
        });
        setWorkspaceNotice(`Shared project with ${member.email} as ${member.role}.`);
        return member;
      }, "Failed to share project.");
    },
    [activeProjectId, runSavingAction],
  );

  const handleRemoveCollaborator = useCallback(
    async (memberUserId: number) => {
      if (activeProjectId === null) return;
      await runSavingAction(async () => {
        await removeProjectMember(activeProjectId, memberUserId);
        setProjectMembers((prev) => prev.filter((m) => m.user_id !== memberUserId));
        setWorkspaceNotice("Collaborator removed from project.");
        return true;
      }, "Failed to remove collaborator.");
    },
    [activeProjectId, runSavingAction],
  );

  const items: DemoRequirement[] = useMemo(() => {
    if (!isAuthenticated) {
      return REQUIREMENTS.map((requirement) => {
        const revision = revisions[requirement.id];
        return {
          ...requirement,
          status: revision?.status === "confirmed" ? "confirmed" : requirement.classification,
          pendingReview: revision?.status === "pending",
          answer: revision?.answer,
        };
      });
    }

    return backendRequirements.map((req) => {
      const mapped = mapBackendStatus(req.status);
      const linkedQ = backendQuestions.find((q) => q.requirement_id === req.id && q.answer);
      const origStmt = req.original_statement ?? req.source_reference;
      return {
        id: String(req.id),
        backendId: req.id,
        title: req.requirement_title,
        category: req.category,
        classification: mapped.status,
        highlight: origStmt,
        explanation: req.requirement_description,
        evidence: origStmt
          ? `Source: "${origStmt}"`
          : "No direct source quote found in the input.",
        originalStatement: origStmt,
        evidenceSource: req.evidence_source ?? (origStmt ? "Original client request" : "Missing from input"),
        classificationReason: req.classification_reason ?? null,
        recommendedClarificationQuestion: req.recommended_clarification_question ?? null,
        changeHistory: req.change_history ?? [],
        status: mapped.status,
        pendingReview: mapped.pendingReview,
        answer: linkedQ?.answer ?? undefined,
        priority: req.priority,
        confidenceScore: req.confidence_score,
        acceptanceCriteria: req.acceptance_criteria ?? [],
        manuallyEdited: req.manually_edited ?? false,
        duplicateWarning: req.duplicate_warning ?? null,
        changeHistoryCount: req.change_history?.length ?? 0,
      };
    });
  }, [backendQuestions, backendRequirements, isAuthenticated, revisions]);

  const categories = useMemo(
    () => Array.from(new Set(items.map((item) => item.category).filter(Boolean))),
    [items],
  );

  const questions: DemoQuestion[] = useMemo(() => {
    if (!isAuthenticated) {
      return CLARIFICATION_QUESTIONS.map((q) => ({
        id: q.id,
        text: q.text,
        requirementId: q.requirementId,
        sampleAnswer: q.sampleAnswer,
        answer: revisions[q.requirementId]?.answer ?? null,
        status: revisions[q.requirementId] ? "answered" : "pending",
      }));
    }

    return backendQuestions.map((q) => ({
      id: String(q.id),
      backendId: q.id,
      text: q.question,
      reason: q.reason,
      requirementId: q.requirement_id ? String(q.requirement_id) : "",
      answer: q.answer,
      status: q.status,
      contradictionWarning: q.contradiction_warning ?? null,
      history: q.history ?? [],
    }));
  }, [backendQuestions, isAuthenticated, revisions]);

  const visibleQuestions = useMemo(() => {
    if (!isAuthenticated || clarificationFilter === "all") return questions;
    return questions.filter((q) => q.status === clarificationFilter);
  }, [clarificationFilter, isAuthenticated, questions]);

  const counts = useMemo(
    () => ({
      confirmed: items.filter((item) => item.status === "confirmed").length,
      unclear: items.filter((item) => item.status === "unclear").length,
      missing: items.filter((item) => item.status === "missing").length,
      assumption: items.filter((item) => item.status === "assumption").length,
    }),
    [items],
  );

  const liveQualityMetrics = useMemo(() => {
    if (!isAuthenticated) return null;
    return computeLiveQualityMetrics(
      backendRequirements,
      backendAmbiguities,
      backendConflicts,
      qualityMetrics,
    );
  }, [backendAmbiguities, backendConflicts, backendRequirements, isAuthenticated, qualityMetrics]);

  const visibleItems = useMemo(() => {
    const query = reqSearch.trim().toLowerCase();
    return items.filter((item) => {
      if (filter !== "all" && item.status !== filter) return false;
      if (reqCategory !== "all" && item.category.toLowerCase() !== reqCategory.toLowerCase()) return false;
      if (reqPriority !== "all" && (item.priority ?? "medium") !== reqPriority) return false;
      if (
        query &&
        !item.title.toLowerCase().includes(query) &&
        !item.explanation.toLowerCase().includes(query) &&
        !item.category.toLowerCase().includes(query)
      ) {
        return false;
      }
      return true;
    });
  }, [filter, items, reqCategory, reqPriority, reqSearch]);

  const selected = items.find((item) => item.id === selectedId) ?? items[0] ?? null;

  const submitAnswer = useCallback(
    async (questionId: string, answer: string, confirmRequirement = false): Promise<boolean> => {
      if (!answer.trim() || isSaving) return false;
      if (!isAuthenticated) {
        const question = CLARIFICATION_QUESTIONS.find((q) => q.id === questionId);
        if (!question) return false;
        setRevisions((prev) => ({
          ...prev,
          [question.requirementId]: { answer: answer.trim(), status: "pending" },
        }));
        setSelectedId(question.requirementId);
        return true;
      }

      const numericId = Number(questionId);
      if (Number.isNaN(numericId) || activeProjectId === null) return false;
      const result = await runSavingAction(async () => {
        const updated = await answerClarification(numericId, {
          answer: answer.trim(),
          confirm_requirement: confirmRequirement,
        });
        await loadProjectData(activeProjectId);
        setWorkspaceNotice(
          updated.contradiction_warning
            ? `Answer saved with warning: ${updated.contradiction_warning}`
            : "Clarification answer saved.",
        );
        void refreshOverview();
        return true;
      }, "Failed to save answer.");
      return result === true;
    },
    [activeProjectId, isAuthenticated, isSaving, loadProjectData, refreshOverview, runSavingAction],
  );

  const confirmRevision = useCallback(
    async (requirementId: string): Promise<boolean> => {
      if (isSaving) return false;
      if (!isAuthenticated) {
        setRevisions((prev) =>
          prev[requirementId]
            ? { ...prev, [requirementId]: { ...prev[requirementId], status: "confirmed" } }
            : prev,
        );
        return true;
      }

      const numericId = Number(requirementId);
      if (Number.isNaN(numericId) || activeProjectId === null) return false;
      const result = await runSavingAction(async () => {
        await validateRequirement(numericId);
        await loadProjectData(activeProjectId);
        setWorkspaceNotice("Requirement confirmed.");
        void refreshOverview();
        return true;
      }, "Failed to confirm requirement.");
      return result === true;
    },
    [activeProjectId, isAuthenticated, isSaving, loadProjectData, refreshOverview, runSavingAction],
  );

  const answersMap = useMemo(() => {
    const map: Record<string, Revision> = {};
    if (!isAuthenticated) {
      return revisions;
    }
    for (const q of backendQuestions) {
      if (q.answer) {
        const key = q.requirement_id ? String(q.requirement_id) : `q-${q.id}`;
        map[key] = {
          answer: q.answer,
          status: q.status === "confirmed" ? "confirmed" : "pending",
        };
      }
    }
    return map;
  }, [backendQuestions, isAuthenticated, revisions]);

  const activeProject = projects.find((p) => p.id === activeProjectId) ?? null;

  return {
    isAuthenticated,
    projects,
    activeProject,
    activeProjectId,
    projectSearch,
    setProjectSearch,
    projectStatusFilter,
    setProjectStatusFilter,
    includeArchived,
    setIncludeArchived,
    projectSortBy,
    setProjectSortBy,
    selectProject,
    createProject: handleCreateProject,
    editProject: handleEditProject,
    archiveProject: handleArchiveProject,
    unarchiveProject: handleUnarchiveProject,
    deleteProject: handleDeleteProject,
    requestText,
    setRequestText,
    uploadDocument: handleUploadDocument,
    uploadedFiles,
    deleteUploadedFile: handleDeleteUploadedFile,
    uploadProgress,
    uploadError,
    clearUploadError: () => setUploadError(null),
    extractedFilePreview,
    clearExtractedFilePreview: () => setExtractedFilePreview(null),
    runAnalysis: handleRunAnalysis,
    analysisMode,
    setAnalysisMode,
    previewResult,
    clearPreviewResult: () => setPreviewResult(null),
    qualityMetrics: liveQualityMetrics ?? qualityMetrics,
    analysisSignals,
    items,
    visibleItems,
    categories,
    reqSearch,
    setReqSearch,
    reqCategory,
    setReqCategory,
    reqPriority,
    setReqPriority,
    questions,
    visibleQuestions,
    clarificationFilter,
    setClarificationFilter,
    reopenClarification: handleReopenClarification,
    ambiguities: backendAmbiguities,
    conflicts: backendConflicts,
    resolveAmbiguity: handleResolveAmbiguity,
    resolveConflict: handleResolveConflict,
    brief: backendBrief,
    briefVersions,
    briefDiff,
    sampleBrief: PROJECT_BRIEF,
    analysisProvider,
    analysisFallback,
    fallbackReason,
    analysisHistory,
    dashboard,
    projectActivity,
    organizations,
    projectMembers,
    createOrganization: handleCreateOrganization,
    inviteOrgMember: handleInviteOrgMember,
    acceptInviteToken: handleAcceptInviteToken,
    addCollaborator: handleAddCollaborator,
    removeCollaborator: handleRemoveCollaborator,
    counts,
    filter,
    setFilter,
    selected,
    setSelectedId,
    submitAnswer,
    confirmRevision,
    addRequirement: handleAddRequirement,
    updateRequirementDetails: handleUpdateRequirementDetails,
    updateRequirementPriority: handleUpdateRequirementPriority,
    deleteRequirement: handleDeleteRequirement,
    addClarification: handleAddClarification,
    updateClarification: handleUpdateClarification,
    generateBrief: handleGenerateBrief,
    updateBrief: handleUpdateBrief,
    regenerateBriefSection: handleRegenerateBriefSection,
    approveBrief: handleApproveBrief,
    compareBriefVersions: handleCompareBriefVersions,
    restoreBriefVersion: handleRestoreBriefVersion,
    exportBrief: handleExportBrief,
    exportBriefPdf: handleExportBriefPdf,
    answers: answersMap,
    isLoadingWorkspace,
    hasLoadedProjects,
    isAnalyzing,
    isSaving,
    isExporting,
    workspaceError,
    workspaceNotice,
  };
}

export type DemoState = ReturnType<typeof useDemoState>;
