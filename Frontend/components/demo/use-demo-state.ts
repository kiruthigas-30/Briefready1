"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuthModal } from "@/components/auth/auth-modal-provider";
import { ApiRequestError } from "@/lib/api/client";
import {
  answerClarification,
  createClarification,
  createProject,
  createRequirement,
  deleteProject,
  deleteRequirement,
  exportProjectBriefPdf,
  generateProjectBrief,
  getAnalysisHistory,
  getLatestAnalysis,
  getProjectBrief,
  listConversations,
  listProjects,
  triggerAnalysis,
  updateProjectBrief,
  updateRequirement,
  uploadConversationDocument,
  validateRequirement,
  type AmbiguityRecord,
  type AnalysisHistoryRecord,
  type ClarificationRecord,
  type ConflictRecord,
  type ProjectBriefRecord,
  type ProjectRecord,
  type RequirementRecord,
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
  backendId?: number;
};

function mapBackendStatus(status: RequirementRecord["status"]): {
  status: Classification;
  pendingReview: boolean;
} {
  if (status === "confirmed" || status === "validated") {
    return { status: "confirmed", pendingReview: false };
  }
  if (status === "pending_review") {
    return { status: "unclear", pendingReview: true };
  }
  if (status === "missing") {
    return { status: "missing", pendingReview: false };
  }
  return { status: "unclear", pendingReview: false };
}

export function useDemoState() {
  const { isAuthenticated } = useAuthModal();

  // Public preview state (unauthenticated)
  const [selectedId, setSelectedId] = useState<string>(REQUIREMENTS[0].id);
  const [filter, setFilter] = useState<DemoFilter>("all");
  const [revisions, setRevisions] = useState<Record<string, Revision>>({});

  // Authenticated backend state
  const [projects, setProjects] = useState<ProjectRecord[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<number | null>(null);
  const [requestText, setRequestText] = useState<string>(SAMPLE_CLIENT_REQUEST);
  const [backendRequirements, setBackendRequirements] = useState<RequirementRecord[]>([]);
  const [backendAmbiguities, setBackendAmbiguities] = useState<AmbiguityRecord[]>([]);
  const [backendConflicts, setBackendConflicts] = useState<ConflictRecord[]>([]);
  const [backendQuestions, setBackendQuestions] = useState<ClarificationRecord[]>([]);
  const [backendBrief, setBackendBrief] = useState<ProjectBriefRecord | null>(null);
  const [analysisProvider, setAnalysisProvider] = useState<string>("none");
  const [analysisFallback, setAnalysisFallback] = useState<boolean>(false);
  const [fallbackReason, setFallbackReason] = useState<string | null>(null);
  const [analysisHistory, setAnalysisHistory] = useState<AnalysisHistoryRecord[]>([]);

  const [isLoadingWorkspace, setIsLoadingWorkspace] = useState<boolean>(false);
  const [hasLoadedProjects, setHasLoadedProjects] = useState<boolean>(false);
  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [isSaving, setIsSaving] = useState<boolean>(false);
  const [isExporting, setIsExporting] = useState<boolean>(false);
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);
  const [workspaceNotice, setWorkspaceNotice] = useState<string | null>(null);

  const loadProjectData = useCallback(async (projectId: number) => {
    setIsLoadingWorkspace(true);
    setWorkspaceError(null);
    try {
      const [analysis, conversations, history] = await Promise.all([
        getLatestAnalysis(projectId),
        listConversations(projectId),
        getAnalysisHistory(projectId),
      ]);
      setBackendRequirements(analysis.requirements);
      setBackendAmbiguities(analysis.ambiguities);
      setBackendConflicts(analysis.conflicts);
      setBackendQuestions(analysis.clarification_questions);
      setAnalysisProvider(analysis.provider);
      setAnalysisFallback(analysis.is_fallback);
      setFallbackReason(analysis.fallback_reason ?? null);
      setAnalysisHistory(history);
      setRequestText(conversations[0]?.original_content ?? "");
      if (analysis.requirements[0]) {
        setSelectedId(String(analysis.requirements[0].id));
      }

      try {
        const brief = await getProjectBrief(projectId);
        setBackendBrief(brief);
      } catch (err) {
        if (err instanceof ApiRequestError && err.status === 404) {
          setBackendBrief(null);
        } else {
          throw err;
        }
      }
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : "Failed to load project workspace.");
    } finally {
      setIsLoadingWorkspace(false);
    }
  }, []);

  const refreshProjects = useCallback(
    async (preferredId?: number) => {
      if (!isAuthenticated) return;
      setIsLoadingWorkspace(true);
      setWorkspaceError(null);
      try {
        const list = await listProjects();
        setProjects(list);
        const targetId =
          preferredId ??
          (list.some((p) => p.id === activeProjectId) ? activeProjectId : list[0]?.id ?? null);
        setActiveProjectId(targetId);
        if (targetId !== null) {
          await loadProjectData(targetId);
        } else {
          setBackendRequirements([]);
          setBackendAmbiguities([]);
          setBackendConflicts([]);
          setBackendQuestions([]);
          setBackendBrief(null);
          setAnalysisHistory([]);
          setRequestText("");
        }
      } catch (err) {
        setWorkspaceError(err instanceof Error ? err.message : "Unable to load projects.");
      } finally {
        setIsLoadingWorkspace(false);
        setHasLoadedProjects(true);
      }
    },
    [activeProjectId, isAuthenticated, loadProjectData],
  );

  useEffect(() => {
    if (isAuthenticated) {
      void refreshProjects();
    } else {
      setHasLoadedProjects(false);
      setProjects([]);
      setActiveProjectId(null);
      setBackendRequirements([]);
      setBackendAmbiguities([]);
      setBackendConflicts([]);
      setBackendQuestions([]);
      setBackendBrief(null);
      setAnalysisHistory([]);
      setRequestText(SAMPLE_CLIENT_REQUEST);
      setSelectedId(REQUIREMENTS[0].id);
      setWorkspaceError(null);
      setWorkspaceNotice(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isAuthenticated]);

  const selectProject = useCallback(
    async (projectId: number) => {
      setActiveProjectId(projectId);
      await loadProjectData(projectId);
    },
    [loadProjectData],
  );

  const handleCreateProject = useCallback(
    async (name: string, description: string) => {
      setIsSaving(true);
      setWorkspaceError(null);
      setWorkspaceNotice(null);
      try {
        const created = await createProject({
          project_name: name,
          project_description: description,
        });
        setWorkspaceNotice(`Project "${created.project_name}" created.`);
        await refreshProjects(created.id);
        return created;
      } catch (err) {
        setWorkspaceError(err instanceof Error ? err.message : "Failed to create project.");
        return null;
      } finally {
        setIsSaving(false);
      }
    },
    [refreshProjects],
  );

  const handleDeleteProject = useCallback(
    async (projectId: number) => {
      setIsSaving(true);
      setWorkspaceError(null);
      setWorkspaceNotice(null);
      try {
        await deleteProject(projectId);
        setWorkspaceNotice("Project deleted.");
        await refreshProjects();
      } catch (err) {
        setWorkspaceError(err instanceof Error ? err.message : "Failed to delete project.");
      } finally {
        setIsSaving(false);
      }
    },
    [refreshProjects],
  );

  const handleUploadDocument = useCallback(
    async (file: File) => {
      if (activeProjectId === null) return null;
      setIsSaving(true);
      setWorkspaceError(null);
      setWorkspaceNotice(null);
      try {
        const result = await uploadConversationDocument(activeProjectId, file, false);
        setRequestText(result.extracted_text);
        setWorkspaceNotice(
          `Extracted text from "${result.filename}". Review it below and click "Analyse with AI".`,
        );
        return result.extracted_text;
      } catch (err) {
        setWorkspaceError(err instanceof Error ? err.message : "Failed to extract document text.");
        return null;
      } finally {
        setIsSaving(false);
      }
    },
    [activeProjectId],
  );

  const handleRunAnalysis = useCallback(
    async (content: string) => {
      if (activeProjectId === null) return;
      setIsAnalyzing(true);
      setWorkspaceError(null);
      setWorkspaceNotice(null);
      try {
        const result = await triggerAnalysis(activeProjectId, {
          content,
          input_type: "text",
        });
        setBackendRequirements(result.requirements);
        setBackendAmbiguities(result.ambiguities);
        setBackendConflicts(result.conflicts);
        setBackendQuestions(result.clarification_questions);
        setAnalysisProvider(result.provider);
        setAnalysisFallback(result.is_fallback);
        setFallbackReason(result.fallback_reason ?? null);
        setRequestText(content);
        if (result.requirements[0]) {
          setSelectedId(String(result.requirements[0].id));
        }
        const history = await getAnalysisHistory(activeProjectId);
        setAnalysisHistory(history);
        setWorkspaceNotice(
          result.is_fallback
            ? `Deterministic fallback used (${result.fallback_reason ?? "LLM provider unavailable"}).`
            : `AI analysis complete via ${result.provider}.`,
        );
      } catch (err) {
        setWorkspaceError(err instanceof Error ? err.message : "Analysis failed.");
      } finally {
        setIsAnalyzing(false);
      }
    },
    [activeProjectId],
  );

  const handleAddRequirement = useCallback(
    async (payload: {
      requirement_title: string;
      requirement_description: string;
      priority: "high" | "medium" | "low";
      category: string;
    }) => {
      if (activeProjectId === null) return;
      setIsSaving(true);
      setWorkspaceError(null);
      try {
        const created = await createRequirement(activeProjectId, {
          ...payload,
          requirement_type: payload.category.toLowerCase().includes("non")
            ? "non_functional"
            : "functional",
          status: "confirmed",
        });
        setBackendRequirements((prev) => [...prev, created]);
        setSelectedId(String(created.id));
        setWorkspaceNotice(`Requirement "${created.requirement_title}" added.`);
      } catch (err) {
        setWorkspaceError(err instanceof Error ? err.message : "Failed to add requirement.");
      } finally {
        setIsSaving(false);
      }
    },
    [activeProjectId],
  );

  const handleUpdateRequirementDetails = useCallback(
    async (
      requirementId: number,
      payload: {
        requirement_title?: string;
        requirement_description?: string;
        priority?: "high" | "medium" | "low";
        status?: string;
        category?: string;
      },
    ) => {
      setIsSaving(true);
      setWorkspaceError(null);
      try {
        const updated = await updateRequirement(requirementId, payload);
        setBackendRequirements((prev) => prev.map((r) => (r.id === requirementId ? updated : r)));
        setWorkspaceNotice(`Updated "${updated.requirement_title}".`);
      } catch (err) {
        setWorkspaceError(err instanceof Error ? err.message : "Failed to update requirement.");
      } finally {
        setIsSaving(false);
      }
    },
    [],
  );

  const handleUpdateRequirementPriority = useCallback(
    async (requirementId: number, priority: "high" | "medium" | "low") => {
      await handleUpdateRequirementDetails(requirementId, { priority });
    },
    [handleUpdateRequirementDetails],
  );

  const handleDeleteRequirement = useCallback(async (requirementId: number) => {
    setIsSaving(true);
    setWorkspaceError(null);
    try {
      await deleteRequirement(requirementId);
      setBackendRequirements((prev) => prev.filter((r) => r.id !== requirementId));
      setWorkspaceNotice("Requirement deleted.");
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : "Failed to delete requirement.");
    } finally {
      setIsSaving(false);
    }
  }, []);

  const handleAddClarification = useCallback(
    async (question: string, reason: string, requirementId?: number) => {
      if (activeProjectId === null) return;
      setIsSaving(true);
      setWorkspaceError(null);
      try {
        const created = await createClarification(activeProjectId, {
          question,
          reason,
          requirement_id: requirementId ?? null,
        });
        setBackendQuestions((prev) => [...prev, created]);
        setWorkspaceNotice("Clarification question added.");
      } catch (err) {
        setWorkspaceError(err instanceof Error ? err.message : "Failed to add question.");
      } finally {
        setIsSaving(false);
      }
    },
    [activeProjectId],
  );

  const handleGenerateBrief = useCallback(async () => {
    if (activeProjectId === null) return;
    setIsSaving(true);
    setWorkspaceError(null);
    setWorkspaceNotice(null);
    try {
      const brief = await generateProjectBrief(activeProjectId);
      setBackendBrief(brief);
      setWorkspaceNotice("Project brief generated from current requirements.");
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : "Failed to generate project brief.");
    } finally {
      setIsSaving(false);
    }
  }, [activeProjectId]);

  const handleUpdateBrief = useCallback(
    async (payload: Partial<ProjectBriefRecord>) => {
      if (activeProjectId === null) return;
      setIsSaving(true);
      setWorkspaceError(null);
      try {
        const updated = await updateProjectBrief(activeProjectId, payload);
        setBackendBrief(updated);
        setWorkspaceNotice("Project brief updated.");
      } catch (err) {
        setWorkspaceError(err instanceof Error ? err.message : "Failed to update project brief.");
      } finally {
        setIsSaving(false);
      }
    },
    [activeProjectId],
  );

  const handleExportBriefPdf = useCallback(async () => {
    if (activeProjectId === null) return;
    setIsExporting(true);
    setWorkspaceError(null);
    try {
      const blob = await exportProjectBriefPdf(activeProjectId);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      const activeProject = projects.find((p) => p.id === activeProjectId);
      const safeSlug = (activeProject?.project_name || "briefready")
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, "_");
      anchor.href = url;
      anchor.download = `${safeSlug}_brief.pdf`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setWorkspaceNotice("Project brief PDF exported.");
    } catch (err) {
      setWorkspaceError(err instanceof Error ? err.message : "Failed to export PDF.");
    } finally {
      setIsExporting(false);
    }
  }, [activeProjectId, projects]);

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
      return {
        id: String(req.id),
        backendId: req.id,
        title: req.requirement_title,
        category: req.category,
        classification: mapped.status,
        highlight: req.source_reference,
        explanation: req.requirement_description,
        evidence: req.source_reference
          ? `Source: "${req.source_reference}"`
          : "No direct source quote found in the input.",
        status: mapped.status,
        pendingReview: mapped.pendingReview,
        answer: linkedQ?.answer ?? undefined,
        priority: req.priority,
        confidenceScore: req.confidence_score,
      };
    });
  }, [backendQuestions, backendRequirements, isAuthenticated, revisions]);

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
    }));
  }, [backendQuestions, isAuthenticated, revisions]);

  const counts = useMemo(
    () => ({
      confirmed: items.filter((item) => item.status === "confirmed").length,
      unclear: items.filter((item) => item.status === "unclear").length,
      missing: items.filter((item) => item.status === "missing").length,
    }),
    [items],
  );

  const visibleItems = useMemo(
    () => (filter === "all" ? items : items.filter((item) => item.status === filter)),
    [items, filter],
  );

  const selected = items.find((item) => item.id === selectedId) ?? items[0] ?? null;

  const submitAnswer = useCallback(
    async (questionId: string, answer: string) => {
      if (!answer.trim()) return;
      if (!isAuthenticated) {
        const question = CLARIFICATION_QUESTIONS.find((q) => q.id === questionId);
        if (!question) return;
        setRevisions((prev) => ({
          ...prev,
          [question.requirementId]: { answer: answer.trim(), status: "pending" },
        }));
        setSelectedId(question.requirementId);
        return;
      }

      const numericId = Number(questionId);
      if (Number.isNaN(numericId) || activeProjectId === null) return;
      setIsSaving(true);
      setWorkspaceError(null);
      try {
        await answerClarification(numericId, {
          answer: answer.trim(),
          confirm_requirement: false,
        });
        await loadProjectData(activeProjectId);
        setWorkspaceNotice("Clarification answer saved.");
      } catch (err) {
        setWorkspaceError(err instanceof Error ? err.message : "Failed to save answer.");
      } finally {
        setIsSaving(false);
      }
    },
    [activeProjectId, isAuthenticated, loadProjectData],
  );

  const confirmRevision = useCallback(
    async (requirementId: string) => {
      if (!isAuthenticated) {
        setRevisions((prev) =>
          prev[requirementId]
            ? { ...prev, [requirementId]: { ...prev[requirementId], status: "confirmed" } }
            : prev,
        );
        return;
      }

      const numericId = Number(requirementId);
      if (Number.isNaN(numericId) || activeProjectId === null) return;
      setIsSaving(true);
      setWorkspaceError(null);
      try {
        await validateRequirement(numericId);
        await loadProjectData(activeProjectId);
        setWorkspaceNotice("Requirement confirmed.");
      } catch (err) {
        setWorkspaceError(err instanceof Error ? err.message : "Failed to confirm requirement.");
      } finally {
        setIsSaving(false);
      }
    },
    [activeProjectId, isAuthenticated, loadProjectData],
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
    selectProject,
    createProject: handleCreateProject,
    deleteProject: handleDeleteProject,
    requestText,
    setRequestText,
    uploadDocument: handleUploadDocument,
    runAnalysis: handleRunAnalysis,
    items,
    visibleItems,
    questions,
    ambiguities: backendAmbiguities,
    conflicts: backendConflicts,
    brief: backendBrief,
    sampleBrief: PROJECT_BRIEF,
    analysisProvider,
    analysisFallback,
    fallbackReason,
    analysisHistory,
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
    generateBrief: handleGenerateBrief,
    updateBrief: handleUpdateBrief,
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
