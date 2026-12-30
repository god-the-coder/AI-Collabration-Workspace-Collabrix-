import { useEffect, useState } from 'react';
import {
  FolderOpen,
  CheckSquare,
  AlertCircle,
  Clock,
  Sparkles,
} from 'lucide-react';
import { NavLink, useParams } from 'react-router-dom';
import { getWorkspaceIntelligenceSummary } from '../../api/aiAssistant.api';
import { overviewWS, workspaceActivityWS } from '../../api/workspace.api';
import ActivityFeed from '../../components/common/ActivityFeed';
import { Skeleton, SkeletonText } from '../../components/ui/Skeleton';
import { extractApiError } from '../../utils/apiError';


// import React, { useEffect, useState } from "react";
// import { NavLink, useParams } from "react-router-dom";
// import { overviewWS } from "../../api/workspace.api";


const getMediaUrl = (url) => {
  if (!url) return null;

  const apiUrl = import.meta.env.VITE_API_URL;

  const baseUrl = apiUrl.replace(/\/api\/?$/, "");

  return `${baseUrl}${url}`;
};



const MEMBER_COLORS = [
  'bg-indigo-500', 'bg-violet-500', 'bg-emerald-500', 'bg-amber-500',
  'bg-rose-500', 'bg-cyan-500', 'bg-orange-500',
];

// const ACTIVE_PROJECTS = [
//   {
//     id: 1,
//     name: 'API Gateway Migration',
//     progress: 68,
//     status: 'In Progress',
//     dueDate: '2024-07-20',
//     members: 5,
//     lastActivity: '30 minutes ago',
//     avatars: ['SC', 'MJ', 'AR', 'TP'],
//   },
//   {
//     id: 2,
//     name: 'Dashboard Redesign',
//     progress: 45,
//     status: 'In Progress',
//     dueDate: '2024-08-10',
//     members: 4,
//     lastActivity: '1 hour ago',
//     avatars: ['ER', 'CJ', 'NP'],
//   },
//   {
//     id: 3,
//     name: 'Authentication Service',
//     progress: 82,
//     status: 'In Progress',
//     dueDate: '2024-06-30',
//     members: 3,
//     lastActivity: '45 minutes ago',
//     avatars: ['JT', 'PP'],
//   },
//   {
//     id: 4,
//     name: 'Mobile Application',
//     progress: 35,
//     status: 'Planning',
//     dueDate: '2024-09-15',
//     members: 6,
//     lastActivity: '2 hours ago',
//     avatars: ['SK', 'MC', 'RK', 'AS'],
//   },
// ];

// ─── MAIN COMPONENT ────────────────────────────────────────────────────────

export default function WorkspaceOverview() {
  const [summary, setSummary] = useState([]);
  const [projects, setProjects] = useState([]);

  const [activityEvents, setActivityEvents] = useState([]);
  const [isActivityLoading, setIsActivityLoading] = useState(true);
  const [activityError, setActivityError] = useState(null);

  const { workspaceId } = useParams();

  useEffect(() => {
    const fetchOverview = async () => {
      try {
        const resp = await overviewWS(workspaceId);
        console.log(resp.data);
        setSummary(resp.data.summary);
        setProjects(resp.data.active_projects);
      }
      catch (error) {
        console.log(error);
      }
    }

    fetchOverview();
  }, [workspaceId]);

  useEffect(() => {
    if (!workspaceId) return;

    let cancelled = false;

    const fetchActivity = async () => {
      try {
        setIsActivityLoading(true);
        setActivityError(null);

        const resp = await workspaceActivityWS(workspaceId);
        if (!cancelled) setActivityEvents(resp.data?.results ?? []);
      } catch (error) {
        if (!cancelled) {
          setActivityError(extractApiError(error, 'Failed to load recent activity.'));
        }
      } finally {
        if (!cancelled) setIsActivityLoading(false);
      }
    };

    fetchActivity();

    return () => {
      cancelled = true;
    };
  }, [workspaceId]);


  return (
    <div className="flex flex-col gap-8">
      <WorkspacePulse summary={summary} />
      <ActiveProjects projects={projects} />
      <RecentActivitySection
        events={activityEvents}
        isLoading={isActivityLoading}
        error={activityError}
      />
      <AISummary workspaceId={workspaceId} />
    </div>
  );
}

// ─── WORKSPACE PULSE ─────────────────────────────────────────────────────────

function WorkspacePulse({ summary }) {

  const PULSE_STATS = [
    {
      id: 'ps1',
      label: 'Active Projects',
      value: summary.active_projects,
      icon: FolderOpen,
      iconBg: 'bg-indigo-50 dark:bg-indigo-500/10',
      iconCl: 'text-indigo-500 dark:text-indigo-400',
    },
    {
      id: 'ps2',
      label: 'Tasks Due Today',
      value: summary.tasks_due_today,
      icon: CheckSquare,
      iconBg: 'bg-amber-50 dark:bg-amber-500/10',
      iconCl: 'text-amber-500 dark:text-amber-400',
    },
    {
      id: 'ps3',
      label: 'Pending Reviews',
      value: summary.pending_reviews,
      icon: AlertCircle,
      iconBg: 'bg-violet-50 dark:bg-violet-500/10',
      iconCl: 'text-violet-500 dark:text-violet-400',
    },
    {
      id: 'ps4',
      label: 'Overdue Tasks',
      value: summary.over_due_tasks,
      icon: Clock,
      iconBg: 'bg-red-50 dark:bg-red-500/10',
      iconCl: 'text-red-500 dark:text-red-400',
    },
  ];


  return (
    <section>
      <h2 className="mb-4 text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">
        Workspace Pulse
      </h2>
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {PULSE_STATS.map((stat) => (
          <div
            key={stat.id}
            className="relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 px-5 py-4 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]"
          >
            <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />
            <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${stat.iconBg} ${stat.iconCl}`}>
              <stat.icon size={18} />
            </div>
            <p className="mt-3 text-[12px] font-medium text-zinc-500 dark:text-zinc-400">
              {stat.label}
            </p>
            <p className="mt-0.5 text-[24px] font-bold leading-none tracking-tight text-zinc-900 dark:text-zinc-50">
              {stat.value}
            </p>
          </div>
        ))}
      </div>
    </section>
  );
}

// ─── ACTIVE PROJECTS ─────────────────────────────────────────────────────────

function ActiveProjects({ projects }) {
  const topFour = projects?.slice(0, 4);

  return (
    <section>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">
          Active Projects
        </h2>
        <a
          href="#"
          className="text-[13px] font-medium text-indigo-600 transition-colors hover:text-indigo-700 dark:text-indigo-400 dark:hover:text-indigo-300"
        >
          View All &rarr;
        </a>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        {topFour?.map((project) => (
          <NavLink to={`/projects/${project?.id}`}>
            <ProjectCard key={project?.id} project={project} />
          </NavLink>
        ))}
      </div>
    </section>
  );
}

function ProjectCard({ project }) {
  const isInProgress = project?.status === 'In Progress';
  const statusCls = isInProgress
    ? 'bg-indigo-50 text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-400'
    : 'bg-zinc-100 text-zinc-600 dark:bg-white/[0.06] dark:text-zinc-400';

  return (
    <div className="group relative cursor-pointer overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 p-5 backdrop-blur-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-zinc-300/80 hover:shadow-[0_8px_30px_-12px_rgba(24,24,27,0.1)] dark:border-white/[0.06] dark:bg-white/[0.025] dark:hover:border-white/[0.1] dark:hover:shadow-[0_16px_40px_-16px_rgba(0,0,0,0.35)]">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />

      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-[14px] font-semibold text-zinc-900 dark:text-zinc-100">
            {project?.name}
          </h3>
          <p className="mt-0.5 text-[12px] text-zinc-400 dark:text-zinc-500">
            Updated {project?.lastActivity}
          </p>
        </div>
        <span className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${statusCls}`}>
          {project?.status}
        </span>
      </div>

      {/* Progress */}
      <div className="mt-4">
        <div className="flex items-center justify-between text-[11px]">
          <span className="font-medium text-zinc-500 dark:text-zinc-400">Progress</span>
          <span className="font-semibold text-zinc-700 dark:text-zinc-300">{project?.progress}%</span>
        </div>
        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-white/[0.06]">
          <div
            className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-violet-500 transition-all duration-500"
            style={{ width: `${project?.progress}%` }}
          />
        </div>
      </div>

      {/* Footer */}
      <div className="flex -space-x-1.5">
        {project?.members?.slice(0, 3).map((member, i) => (
          <div
            key={`${member.username}-${i}`}
            className={`flex h-6 w-6 items-center justify-center overflow-hidden rounded-full border-2 border-white text-[8px] font-bold text-white dark:border-[#0B0C10] ${MEMBER_COLORS[i % MEMBER_COLORS.length]
              }`}
          >
            {member.avatar ? (
              <img
                src={getMediaUrl(member.avatar)}
                alt={member.username}
                className="h-full w-full object-cover"
              />
            ) : (
              member.initials
            )}
          </div>
        ))}

        {project?.members_count > 3 && (
          <div className="flex h-6 w-6 items-center justify-center rounded-full border-2 border-white bg-zinc-200 text-[8px] font-bold text-zinc-600 dark:border-[#0B0C10] dark:bg-white/[0.1] dark:text-zinc-300">
            +{project.members_count - 3}
          </div>
        )}
      </div>
    </div>
  );
}

// ─── RECENT ACTIVITY ─────────────────────────────────────────────────────────

function RecentActivitySection({ events, isLoading, error }) {
  return (
    <section>
      <h2 className="mb-4 text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">
        Recent Activity
      </h2>

      <ActivityFeed
        events={events}
        isLoading={isLoading}
        error={error}
        emptyText="No recent activity in this workspace yet."
      />
    </section>
  );
}

// ─── AI WORKSPACE SUMMARY ────────────────────────────────────────────────────

function AISummary({ workspaceId }) {
  const [summaryData, setSummaryData] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [refreshTick, setRefreshTick] = useState(0);

  useEffect(() => {
    if (!workspaceId) return undefined;
    let active = true;

    async function loadSummary() {
      try {
        const res = await getWorkspaceIntelligenceSummary({
          workspaceId,
          includeAiNarrative: true,
        });
        if (active) {
          setSummaryData(res.data);
          setError('');
        }
      } catch (err) {
        if (active) {
          setError(extractApiError(err, 'Unable to generate workspace insights.'));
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
  }, [workspaceId, refreshTick]);

  const handleRefresh = () => {
    setIsLoading(true);
    setError('');
    setRefreshTick((n) => n + 1);
  };

  const insights = summaryData?.derived_insights;
  const facts = summaryData?.facts;

  return (
    <section>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">
          AI Workspace Summary
        </h2>
        <button
          type="button"
          onClick={handleRefresh}
          disabled={isLoading || !workspaceId}
          className="text-[12px] font-medium text-indigo-600 transition-colors hover:text-indigo-700 disabled:opacity-50 dark:text-indigo-400 dark:hover:text-indigo-300"
        >
          {isLoading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      <div className="relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 p-5 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025] sm:p-6">
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />

        {/* Header */}
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-500 text-white">
            <Sparkles size={14} />
          </div>
          <div>
            <p className="text-[13.5px] font-semibold text-zinc-900 dark:text-zinc-100">
              Workspace Insights
            </p>
            <p className="text-[11.5px] text-zinc-400 dark:text-zinc-500">
              Generated from current workspace activity
            </p>
          </div>
        </div>

        {/* Insights */}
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

        {/* Footer link */}
        <div className="mt-4 border-t border-zinc-100 pt-3.5 dark:border-white/[0.05]">
          <NavLink
            to="/ai-assistant"
            state={{ workspaceId }}
            className="text-[12.5px] font-medium text-indigo-600 transition-colors hover:text-indigo-700 dark:text-indigo-400 dark:hover:text-indigo-300"
          >
            Open AI Assistant &rarr;
          </NavLink>
        </div>
      </div>
    </section>
  );
}
