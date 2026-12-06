"use client";

import { useState } from "react";
import { Plus } from "lucide-react";
import type { DemoState } from "./use-demo-state";

export function ClarificationCenter({ demo }: { demo: DemoState }) {
  const questions = demo.questions;
  const [activeId, setActiveId] = useState<string>(questions[0]?.id ?? "");
  const [draft, setDraft] = useState("");
  const [addingQuestion, setAddingQuestion] = useState(false);
  const [newQuestion, setNewQuestion] = useState("");
  const [newReason, setNewReason] = useState("");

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
  };

  const submit = async () => {
    if (!question || !draft.trim()) return;
    await demo.submitAnswer(question.id, draft);
    setDraft("");
  };

  const submitNewQuestion = async () => {
    if (!newQuestion.trim()) return;
    await demo.addClarification(newQuestion.trim(), newReason.trim(), demo.selected?.backendId);
    setNewQuestion("");
    setNewReason("");
    setAddingQuestion(false);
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
                      Answered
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

              {existingAnswer ? (
                <div className="mt-3 rounded-xl bg-white p-3.5">
                  <p className="text-xs font-semibold text-brand-purple">Client answered</p>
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
                      Submit response
                    </button>
                  </div>
                </>
              )}
            </div>
          )}
        </>
      ) : (
        <p className="mt-5 rounded-2xl bg-brand-bg p-4 text-sm text-brand-deep/60">
          Run AI analysis on a client request to generate targeted clarification questions.
        </p>
      )}
    </section>
  );
}
