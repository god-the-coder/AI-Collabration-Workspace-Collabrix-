import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getWorkspaceIntelligenceSummary } from "../../../api/aiAssistant.api";
import { Skeleton, SkeletonText } from "../../../components/ui/Skeleton";
import { extractApiError } from "../../../utils/apiError";

/* ======================================================================
   components/AIProjectSummary.jsx
   Live project intelligence insights powered by POST /api/v1/ai/intelligence/summary/.
====================================================================== */

export default function AIProjectSummary({ workspaceId, projectId }) {
  const [summary, setSummary] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [refreshTick, setRefreshTick] = useState(0);

  useEffect(() => {
    if (!workspaceId || !projectId) {
      return undefined;
    }

    let active = true;

    async function loadSummary() {
      try {
        const res = await getWorkspaceIntelligenceSummary({
          workspaceId,
          projectId,
          includeAiNarrative: true,
        });
        if (active) {
          setSummary(res.data);
          setError("");
        }
      } catch (err) {
        if (active) {
          setError(extractApiError(err, "Unable to generate project insights."));
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    }

    loadSummary();
    return () => {
      active = false;
    };
  }, [workspaceId, projectId, refreshTick]);

  const handleRefresh = () => {
    setIsLoading(true);
    setError("");
    setRefreshTick((n) => n + 1);
  };

  const insights = summary?.derived_insights;
  const facts = summary?.facts;

  return (
    <section>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">
          AI Project Summary
        </h2>
        <button
          type="button"
          onClick={handleRefresh}
          disabled={isLoading || !workspaceId || !projectId}
          className="text-[12px] font-medium text-indigo-600 transition-colors hover:text-indigo-700 disabled:opacity-50 dark:text-indigo-400 dark:hover:text-indigo-300"
        >
          {isLoading ? "Refreshing…" : "Refresh"}
        </button>
      </div>

      <div className="relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 p-5 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025] sm:p-6">
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />

        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-500 text-white">
            <SparkleIcon />
          </div>
          <div>
            <p className="text-[13.5px] font-semibold text-zinc-900 dark:text-zinc-100">
              Project Insights
            </p>
            <p className="text-[11.5px] text-zinc-400 dark:text-zinc-500">
              Grounded in verified project tasks, risks, and activity
            </p>
          </div>
        </div>

        <div className="mt-4">
          {isLoading ? (
            <div className="space-y-3">
              <Skeleton className="h-3.5 w-3/4" />
              <SkeletonText lines={3} />
            </div>
          ) : error ? (
            <p className="text-[13px] text-red-500 dark:text-red-400">{error}</p>
          ) : (
            <div className="space-y-3">
              {insights?.ai_summary && (
                <p className="text-[13px] leading-relaxed text-zinc-700 dark:text-zinc-300">
                  {insights.ai_summary}
                </p>
              )}

              {facts && (
                <div className="flex flex-wrap gap-2 text-[11.5px]">
                  <span className="rounded-lg bg-zinc-100 px-2.5 py-1 font-medium text-zinc-700 dark:bg-white/[0.06] dark:text-zinc-300">
                    {facts.tasks_count ?? 0} tasks
                  </span>
                  <span className="rounded-lg bg-amber-50 px-2.5 py-1 font-medium text-amber-700 dark:bg-amber-500/10 dark:text-amber-400">
                    {facts.overdue_tasks?.length ?? 0} overdue
                  </span>
                  <span className="rounded-lg bg-indigo-50 px-2.5 py-1 font-medium text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-400">
                    {facts.unassigned_open_tasks_count ?? 0} unassigned
                  </span>
                </div>
              )}

              {(insights?.risks?.length > 0 || insights?.recommendations?.length > 0) && (
                <div className="space-y-2 pt-1">
                  {insights.risks?.map((risk, idx) => (
                    <div key={`risk-${idx}`} className="flex items-start gap-2.5">
                      <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" />
                      <p className="text-[12.5px] leading-relaxed text-zinc-600 dark:text-zinc-400">
                        {risk}
                      </p>
                    </div>
                  ))}
                  {insights.recommendations?.map((rec, idx) => (
                    <div key={`rec-${idx}`} className="flex items-start gap-2.5">
                      <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-400 dark:bg-indigo-500" />
                      <p className="text-[12.5px] leading-relaxed text-zinc-600 dark:text-zinc-400">
                        {rec}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="mt-4 border-t border-zinc-100 pt-3.5 dark:border-white/[0.05]">
          <Link
            to="/ai-assistant"
            className="text-[12.5px] font-medium text-indigo-600 transition-colors hover:text-indigo-700 dark:text-indigo-400 dark:hover:text-indigo-300"
          >
            Open AI Assistant &rarr;
          </Link>
        </div>
      </div>
    </section>
  );
}

function SparkleIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z" />
    </svg>
  );
}
