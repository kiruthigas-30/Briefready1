"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, Pencil, Plus, RotateCcw } from "lucide-react";
import { cn } from "@/lib/utils";
import type { DemoState } from "./use-demo-state";

export function ClarificationCenter({ demo }: { demo: DemoState }) {
  const questions = demo.visibleQuestions;
  const [activeId, setActiveId] = useState<string>(questions[0]?.id ?? "");
  const [draft, setDraft] = useState("");
  const [confirmLinked, setConfirmLinked] = useState(false);
  const [editingAnswer, setEditingAnswer] = useState(false);
  const [addingQuestion, setAddingQuestion] = useState(false);
  const [newQuestion, setNewQuestion] = useState("");
  const [newReason, setNewReason] = useState("");

  useEffect(() => {
    setDraft("");
    setConfirmLinked(false);
    setEditingAnswer(false);
    setAddingQuestion(false);
    setNewQuestion("");
    setNewReason("");
    setActiveId("");
  }, [demo.activeProjectId, demo.isAuthenticated]);

  const question = questions.find((q) => q.id === activeId) ?? questions[0] ?? null;
  const linked = question?.requirementId
    ? demo.items.find((r) => r.id === question.requirementId)
    : undefined;
  const existingAnswer = question
    ? demo.isAuthenticated
      ? question.answer
      : demo.answers[question.requirementId]?.answer
    : undefined;

  const selectQuestion = (id: string) => {
    setActiveId(id);
    setDraft("");
    setEditingAnswer(false);
  };

  const submit = async () => {
    if (!question || !draft.trim() || demo.isSaving) return;
    const ok = await demo.submitAnswer(question.id, draft, confirmLinked);
    if (ok) {
      setDraft("");
      setEditingAnswer(false);
      setConfirmLinked(false);
    }
  };

  const submitNewQuestion = async () => {
    if (!newQuestion.trim() || demo.isSaving) return;
    const ok = await demo.addClarification(
      newQuestion.trim(),
      newReason.trim(),
      demo.selected?.backendId,
    );
    if (ok) {
      setNewQuestion("");
      setNewReason("");
      setAddingQuestion(false);
    }
  };

  return (
    <section
      aria-labelledby="clarify-heading"
      className="rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-7"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 id="clarify-heading" className="font-heading text-lg font-semibold">
            Clarification center
          </h3>
          <p className="mt-1.5 text-sm text-brand-deep/65">
            Send questions to the client and review their answers.
          </p>
        </div>
        {demo.isAuthenticated && demo.activeProject && (
          <button
            type="button"
            onClick={() => setAddingQuestion((v) => !v)}
            className="inline-flex items-center gap-1 rounded-full border border-brand-deep/15 px-3 py-1.5 text-xs font-semibold text-brand-deep transition hover:border-brand-purple"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" /> Add question
          </button>
        )}
      </div>

      {demo.isAuthenticated && demo.questions.length > 0 && (
        <div className="mt-4 inline-flex rounded-full bg-brand-bg p-1 text-xs">
          {(["all", "pending", "answered", "confirmed"] as const).map((statusTab) => {
            const active = demo.clarificationFilter === statusTab;
            return (
              <button
                key={statusTab}
                type="button"
                onClick={() => demo.setClarificationFilter(statusTab)}
                className={cn(
                  "rounded-full px-3 py-1 font-semibold capitalize transition",
                  active ? "bg-brand-deep text-white shadow" : "text-brand-deep/65 hover:text-brand-deep",
                )}
              >
                {statusTab}
              </button>
            );
          })}
        </div>
      )}

      {addingQuestion && demo.isAuthenticated && (
        <div className="mt-4 space-y-2 rounded-2xl bg-brand-bg p-4">
          <input
            type="text"
            value={newQuestion}
            onChange={(e) => setNewQuestion(e.target.value)}
            placeholder="Clarification question for the client..."
            className="w-full rounded-xl border border-brand-deep/15 bg-white px-3 py-2 text-sm outline-none focus:border-brand-purple"
          />
          <input
            type="text"
            value={newReason}
            onChange={(e) => setNewReason(e.target.value)}
            placeholder="Why this matters (optional)"
            className="w-full rounded-xl border border-brand-deep/15 bg-white px-3 py-2 text-sm outline-none focus:border-brand-purple"
          />
          <div className="flex gap-2">
            <button
              type="button"
              disabled={demo.isSaving || newQuestion.trim().length < 5}
              onClick={() => void submitNewQuestion()}
              className="rounded-full bg-brand-purple px-4 py-1.5 text-xs font-semibold text-white disabled:opacity-40"
            >
              Save question
            </button>
            <button
              type="button"
              onClick={() => setAddingQuestion(false)}
              className="rounded-full border border-brand-deep/15 bg-white px-3 py-1.5 text-xs font-semibold text-brand-deep"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {questions.length > 0 ? (
        <>
          <div className="mt-5 flex flex-col gap-2">
            {questions.map((q, index) => {
              const answered = demo.isAuthenticated
                ? !!q.answer
                : !!demo.answers[q.requirementId];
              const isActive = question?.id === q.id;
              return (
                <button
                  key={q.id}
                  type="button"
                  onClick={() => selectQuestion(q.id)}
                  aria-pressed={isActive}
                  className={`flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-left text-sm transition ${
                    isActive
                      ? "border-brand-purple/40 bg-brand-violet/10"
                      : "border-brand-deep/10 hover:border-brand-violet/40"
                  }`}
                >
                  <span>
                    <span className="mr-2 font-heading text-xs font-bold text-brand-purple">
                      Q{index + 1}
                    </span>
                    {q.text}
                  </span>
                  {answered && (
                    <span className="shrink-0 rounded-full bg-status-confirmed/15 px-2 py-0.5 text-[10px] font-semibold text-status-confirmed">
                      {q.status === "confirmed" ? "Confirmed" : "Answered"}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          {question && (
            <div className="mt-5 rounded-2xl bg-brand-bg p-4">
              {linked && (
                <p className="text-xs text-brand-deep/60">
                  Linked to: <span className="font-semibold text-brand-deep">{linked.title}</span>
                </p>
              )}
              {question.reason && (
                <p className="mt-1 text-xs text-brand-deep/65">{question.reason}</p>
              )}

              {question.contradictionWarning && (
                <p className="mt-2 flex items-center gap-1.5 rounded-lg bg-status-missing/10 px-3 py-1.5 text-xs font-medium text-status-missing">
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  {question.contradictionWarning}
                </p>
              )}

              {existingAnswer && !editingAnswer ? (
                <div className="mt-3 rounded-xl bg-white p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-xs font-semibold text-brand-purple">Client answered</p>
                    {demo.isAuthenticated && question.backendId && (
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => {
                            setDraft(existingAnswer);
                            setEditingAnswer(true);
                          }}
                          className="inline-flex items-center gap-1 text-[11px] font-semibold text-brand-deep/75 hover:text-brand-purple"
                        >
                          <Pencil className="h-3 w-3" aria-hidden="true" /> Edit answer
                        </button>
                        {question.status !== "pending" && (
                          <button
                            type="button"
                            disabled={demo.isSaving}
                            onClick={() => void demo.reopenClarification(question.backendId!)}
                            className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#A16207] hover:underline"
                          >
                            <RotateCcw className="h-3 w-3" aria-hidden="true" /> Reopen
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                  <p className="mt-1 text-sm text-brand-deep/85">&ldquo;{existingAnswer}&rdquo;</p>
                </div>
              ) : (
                <>
                  <label htmlFor="clarify-answer" className="sr-only">
                    Client answer
                  </label>
                  <textarea
                    id="clarify-answer"
                    rows={3}
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    placeholder="Type the client's answer, or insert the sample response."
                    className="mt-3 w-full resize-none rounded-xl border border-brand-deep/15 bg-white p-3 text-sm outline-none transition focus:border-brand-purple focus:ring-4 focus:ring-brand-violet/25"
                  />
                  {demo.isAuthenticated && question.requirementId && (
                    <label className="mt-2 inline-flex cursor-pointer items-center gap-1.5 text-xs text-brand-deep/75">
                      <input
                        type="checkbox"
                        checked={confirmLinked}
                        onChange={(e) => setConfirmLinked(e.target.checked)}
                        className="rounded border-brand-deep/25 accent-brand-purple"
                      />
                      Confirm linked requirement upon saving
                    </label>
                  )}
                  <div className="mt-3 flex flex-wrap gap-2">
                    {question.sampleAnswer && (
                      <button
                        type="button"
                        onClick={() => setDraft(question.sampleAnswer ?? "")}
                        className="rounded-full border border-brand-deep/15 bg-white px-3.5 py-2 text-xs font-semibold text-brand-deep transition hover:border-brand-purple"
                      >
                        Insert sample answer
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => void submit()}
                      disabled={!draft.trim() || demo.isSaving}
                      className="rounded-full bg-brand-purple px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-deep disabled:opacity-40"
                    >
                      {editingAnswer ? "Update answer" : "Submit answer"}
                    </button>
                    {editingAnswer && (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingAnswer(false);
                          setDraft("");
                        }}
                        className="rounded-full border border-brand-deep/15 bg-white px-3 py-2 text-xs font-semibold text-brand-deep"
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                </>
              )}
            </div>
          )}
        </>
      ) : (
        <p className="mt-5 rounded-2xl bg-brand-bg p-4 text-sm text-brand-deep/65">
          {demo.isAuthenticated
            ? "No clarification questions matching this filter."
            : "No clarification questions available."}
        </p>
      )}
    </section>
  );
}
