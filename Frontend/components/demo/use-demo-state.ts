"use client";

import { useCallback, useMemo, useState } from "react";
import {
  CLARIFICATION_QUESTIONS,
  REQUIREMENTS,
  type Classification,
  type Requirement,
} from "@/lib/sample-data";

export type DemoFilter = "all" | Classification;

type Revision = {
  answer: string;
  status: "pending" | "confirmed";
};

export type DemoRequirement = Requirement & {
  /** Effective status after any client response has been confirmed. */
  status: Classification;
  pendingReview: boolean;
  answer?: string;
};

/**
 * Frontend-only state for the demo. Client answers and confirmations are kept
 * in memory, never sent anywhere. Nothing here calls an AI or backend service.
 */
export function useDemoState() {
  const [selectedId, setSelectedId] = useState<string>(REQUIREMENTS[0].id);
  const [filter, setFilter] = useState<DemoFilter>("all");
  const [revisions, setRevisions] = useState<Record<string, Revision>>({});

  const items: DemoRequirement[] = useMemo(
    () =>
      REQUIREMENTS.map((requirement) => {
        const revision = revisions[requirement.id];
        return {
          ...requirement,
          status: revision?.status === "confirmed" ? "confirmed" : requirement.classification,
          pendingReview: revision?.status === "pending",
          answer: revision?.answer,
        };
      }),
    [revisions],
  );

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

  const selected = items.find((item) => item.id === selectedId) ?? items[0];

  const submitAnswer = useCallback((questionId: string, answer: string) => {
    const question = CLARIFICATION_QUESTIONS.find((q) => q.id === questionId);
    if (!question || !answer.trim()) return;
    setRevisions((prev) => ({
      ...prev,
      [question.requirementId]: { answer: answer.trim(), status: "pending" },
    }));
    setSelectedId(question.requirementId);
  }, []);

  const confirmRevision = useCallback((requirementId: string) => {
    setRevisions((prev) =>
      prev[requirementId] ? { ...prev, [requirementId]: { ...prev[requirementId], status: "confirmed" } } : prev,
    );
  }, []);

  return {
    items,
    visibleItems,
    counts,
    filter,
    setFilter,
    selected,
    setSelectedId,
    submitAnswer,
    confirmRevision,
    answers: revisions,
  };
}

export type DemoState = ReturnType<typeof useDemoState>;
