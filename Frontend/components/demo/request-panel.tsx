"use client";

import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { Eye, History, Loader2, Sparkles, Upload } from "lucide-react";
import type { DemoRequirement, DemoState } from "./use-demo-state";

const MARK_CLASS: Record<DemoRequirement["status"], string> = {
  confirmed: "bg-status-confirmed/20 text-brand-deep ring-status-confirmed/60",
  unclear: "bg-status-unclear/25 text-brand-deep ring-status-unclear/70",
  missing: "bg-status-missing/15 text-brand-deep ring-status-missing/60",
};

/** Renders the original client request, highlighting the selected requirement's source phrase. */
export function RequestPanel({ demo }: { demo: DemoState }) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [editingInput, setEditingInput] = useState(false);
  const [showHistory, setShowHistory] = useState(false);

  useEffect(() => {
    setEditingInput(false);
    setShowHistory(false);
  }, [demo.activeProjectId, demo.isAuthenticated]);

  const selected = demo.selected;
  const sourceText = demo.requestText;
  const phrase = selected?.highlight ?? null;
  const index = phrase && sourceText ? sourceText.indexOf(phrase) : -1;

  const onFileSelected = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    const extracted = await demo.uploadDocument(file);
    if (extracted) {
      setEditingInput(true);
    }
  };

  return (
    <section
      aria-labelledby="request-heading"
      className="rounded-3xl border border-white/25 bg-white/90 p-6 text-brand-deep shadow-[0_24px_50px_-28px_rgba(22,11,44,0.55)] backdrop-blur-md md:p-7"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 id="request-heading" className="font-heading text-lg font-semibold">
          Original client request
        </h3>
        {demo.isAuthenticated ? (
          <span className="rounded-full bg-brand-bg px-3 py-1 text-[11px] font-medium text-brand-deep/65">
            {demo.activeProject ? demo.activeProject.project_name : "No project selected"}
          </span>
        ) : (
          <span className="rounded-full bg-brand-bg px-3 py-1 text-[11px] font-medium text-brand-deep/60">
            Email · 2 min ago
          </span>
        )}
      </div>

      {sourceText ? (
        <p className="mt-5 whitespace-pre-line text-[15px] leading-8 text-brand-deep/85" aria-live="polite">
          {index >= 0 && phrase ? (
            <>
              {sourceText.slice(0, index)}
              <mark
                className={`rounded px-1 ring-2 transition-colors duration-300 ${MARK_CLASS[selected!.status]}`}
              >
                {phrase}
              </mark>
              {sourceText.slice(index + phrase.length)}
            </>
          ) : (
            sourceText
          )}
        </p>
      ) : (
        <p className="mt-5 text-sm text-brand-deep/60">
          Paste a client conversation or upload a `.txt`, `.md`, `.pdf`, or `.docx` file to begin AI analysis.
        </p>
      )}

      {selected && (
        <p className="mt-5 rounded-xl bg-brand-bg p-3 text-xs leading-relaxed text-brand-deep/70">
          {phrase ? (
            <>
              Highlighted: <span className="font-semibold text-brand-deep">{selected.title}</span>
            </>
          ) : (
            <>
              No direct phrase for <span className="font-semibold text-brand-deep">{selected.title}</span>. This gap comes
              from what the request leaves out.
            </>
          )}
        </p>
      )}

      {demo.isAuthenticated && demo.activeProject && (
        <div className="mt-5 space-y-3 border-t border-brand-deep/10 pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => setEditingInput((v) => !v)}
                className="text-xs font-semibold text-brand-purple underline-offset-4 hover:underline"
              >
                {editingInput ? "Hide request editor" : "Edit conversation / upload document"}
              </button>
              {demo.analysisHistory.length > 0 && (
                <button
                  type="button"
                  onClick={() => setShowHistory((v) => !v)}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-brand-deep/70 hover:text-brand-purple"
                >
                  <History className="h-3.5 w-3.5" aria-hidden="true" />
                  Runs ({demo.analysisHistory.length})
                </button>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={demo.analysisMode}
                onChange={(e) => demo.setAnalysisMode(e.target.value as "safe_merge" | "preview")}
                aria-label="Analysis mode"
                className="rounded-full border border-brand-deep/15 bg-white px-3 py-1.5 text-xs font-medium text-brand-deep"
              >
                <option value="safe_merge">Safe merge</option>
                <option value="preview">Preview only</option>
              </select>
              <input
                ref={fileInputRef}
                type="file"
                accept=".txt,.md,.csv,.json,.pdf,.docx"
                onChange={onFileSelected}
                className="hidden"
              />
              <button
                type="button"
                disabled={demo.isSaving || demo.isAnalyzing}
                onClick={() => fileInputRef.current?.click()}
                className="inline-flex items-center gap-1.5 rounded-full border border-brand-deep/15 bg-white px-3 py-1.5 text-xs font-semibold text-brand-deep transition hover:border-brand-purple disabled:opacity-50"
              >
                <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                Upload file
              </button>
              <button
                type="button"
                disabled={demo.isAnalyzing || demo.isSaving || demo.requestText.trim().length < 10}
                onClick={() => void demo.runAnalysis(demo.requestText)}
                className="inline-flex items-center gap-1.5 rounded-full bg-brand-purple px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-brand-deep disabled:opacity-45"
              >
                {demo.isAnalyzing ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> Analysing…
                  </>
                ) : demo.analysisMode === "preview" ? (
                  <>
                    <Eye className="h-3.5 w-3.5" aria-hidden="true" /> Preview analysis
                  </>
                ) : (
                  <>
                    <Sparkles className="h-3.5 w-3.5" aria-hidden="true" /> Analyse with AI
                  </>
                )}
              </button>
            </div>
          </div>

          {demo.qualityMetrics && (
            <div className="flex flex-wrap items-center gap-2 rounded-xl bg-brand-bg/70 px-3 py-2 text-[11px]">
              <span className="font-semibold text-brand-purple">Quality scores:</span>
              <span>
                Clarity {Math.round((demo.qualityMetrics.clarity_score ?? 0) * 100)}%
              </span>
              <span>·</span>
              <span>
                Completeness {Math.round((demo.qualityMetrics.completeness_score ?? 0) * 100)}%
              </span>
              <span>·</span>
              <span>
                Testability {Math.round((demo.qualityMetrics.testability_score ?? 0) * 100)}%
              </span>
            </div>
          )}

          {demo.previewResult && (
            <div className="space-y-2 rounded-xl border border-brand-purple/25 bg-brand-violet/10 p-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-brand-purple">
                  Analysis preview ({demo.previewResult.requirements.length} requirements detected, saved items untouched)
                </span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={demo.isAnalyzing}
                    onClick={() => void demo.runAnalysis(demo.requestText, "safe_merge")}
                    className="rounded-full bg-brand-purple px-3 py-1 text-[11px] font-semibold text-white"
                  >
                    Apply safe merge
                  </button>
                  <button
                    type="button"
                    onClick={demo.clearPreviewResult}
                    className="rounded-full border border-brand-deep/15 bg-white px-2.5 py-1 text-[11px] font-semibold"
                  >
                    Dismiss
                  </button>
                </div>
              </div>
              <p className="text-brand-deep/75">{demo.previewResult.project_summary}</p>
            </div>
          )}

          {showHistory && demo.analysisHistory.length > 0 && (
            <div className="max-h-36 space-y-1.5 overflow-y-auto rounded-xl bg-brand-bg p-3 text-xs">
              {demo.analysisHistory.map((run) => (
                <div key={run.id} className="flex items-center justify-between rounded-lg bg-white px-2.5 py-1.5">
                  <span>
                    <span className="font-semibold text-brand-purple">v{run.version_number ?? run.id}</span> ·{" "}
                    {run.provider} ({run.mode ?? "safe_merge"})
                  </span>
                  <span className="text-[11px] text-brand-deep/55">
                    {new Date(run.created_at).toLocaleDateString()}
                  </span>
                </div>
              ))}
            </div>
          )}

          {editingInput && (
            <div className="mt-3">
              <label htmlFor="project-conversation-input" className="sr-only">
                Client conversation or requirement notes
              </label>
              <textarea
                id="project-conversation-input"
                rows={4}
                value={demo.requestText}
                onChange={(e) => demo.setRequestText(e.target.value)}
                placeholder="Paste client emails, meeting notes, or review extracted document text before clicking Analyse with AI..."
                className="w-full resize-y rounded-xl border border-brand-deep/15 bg-brand-bg/50 p-3 text-sm text-brand-deep outline-none transition focus:border-brand-purple focus:ring-4 focus:ring-brand-violet/25"
              />
            </div>
          )}
        </div>
      )}
    </section>
  );
}
