"use client";

import { useState } from "react";
import { CLARIFICATION_QUESTIONS, REQUIREMENTS } from "@/lib/sample-data";
import type { DemoState } from "./use-demo-state";

export function ClarificationCenter({ demo }: { demo: DemoState }) {
  const [activeId, setActiveId] = useState(CLARIFICATION_QUESTIONS[0].id);
  const [draft, setDraft] = useState("");

  const question = CLARIFICATION_QUESTIONS.find((q) => q.id === activeId) ?? CLARIFICATION_QUESTIONS[0];
  const linked = REQUIREMENTS.find((r) => r.id === question.requirementId);
  const existing = demo.answers[question.requirementId];

  const selectQuestion = (id: string) => {
    setActiveId(id);
    setDraft("");
  };

  const submit = () => {
    if (!draft.trim()) return;
    demo.submitAnswer(question.id, draft);
    setDraft("");
  };

  return (
    <section aria-labelledby="clarify-heading" className="rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-7">
      <h3 id="clarify-heading" className="font-heading text-lg font-semibold">
        Clarification center
      </h3>
      <p className="mt-1.5 text-sm text-brand-deep/65">Send questions to the client and review their answers.</p>

      <div className="mt-5 flex flex-col gap-2">
        {CLARIFICATION_QUESTIONS.map((q, index) => {
          const answered = !!demo.answers[q.requirementId];
          const isActive = q.id === question.id;
          return (
            <button
              key={q.id}
              type="button"
              onClick={() => selectQuestion(q.id)}
              aria-pressed={isActive}
              className={`flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-left text-sm transition ${
                isActive ? "border-brand-purple/40 bg-brand-violet/10" : "border-brand-deep/10 hover:border-brand-violet/40"
              }`}
            >
              <span>
                <span className="mr-2 font-heading text-xs font-bold text-brand-purple">Q{index + 1}</span>
                {q.text}
              </span>
              {answered && <span className="shrink-0 rounded-full bg-status-confirmed/15 px-2 py-0.5 text-[10px] font-semibold text-status-confirmed">Answered</span>}
            </button>
          );
        })}
      </div>

      <div className="mt-5 rounded-2xl bg-brand-bg p-4">
        <p className="text-xs text-brand-deep/60">
          Linked to: <span className="font-semibold text-brand-deep">{linked?.title}</span>
        </p>

        {existing ? (
          <div className="mt-3 rounded-xl bg-white p-3.5">
            <p className="text-xs font-semibold text-brand-purple">Client answered</p>
            <p className="mt-1 text-sm text-brand-deep/85">&ldquo;{existing.answer}&rdquo;</p>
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
              <button
                type="button"
                onClick={() => setDraft(question.sampleAnswer)}
                className="rounded-full border border-brand-deep/15 bg-white px-3.5 py-2 text-xs font-semibold text-brand-deep transition hover:border-brand-purple"
              >
                Insert sample answer
              </button>
              <button
                type="button"
                onClick={submit}
                disabled={!draft.trim()}
                className="rounded-full bg-brand-purple px-4 py-2 text-xs font-semibold text-white transition hover:bg-brand-deep disabled:opacity-40"
              >
                Submit response
              </button>
            </div>
          </>
        )}
      </div>
    </section>
  );
}
