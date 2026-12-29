import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import useAuthStore from "../../store/authStore";
import { globalProjects } from "../../api/project.api";
import { getGlobalTasks } from "../../api/task.api";
import { myActivityWS } from "../../api/activity.api";
import { getNotifications } from "../../api/notification.api";
import { Skeleton } from "../../components/ui/Skeleton";

function formatRelativeTime(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec < 60) return "Just now";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin} min ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDays = Math.floor(diffHr / 24);
  if (diffDays === 1) return "Yesterday";
  if (diffDays < 7) return `${diffDays}d ago`;
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

function getGreeting() {
  const hour = new Date().getHours();
  if (hour < 12) return "Good morning";
  if (hour < 17) return "Good afternoon";
  return "Good evening";
}

export default function Dashboard() {
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);

  const [isLoading, setIsLoading] = useState(true);
  const [projects, setProjects] = useState([]);
  const [projectSummary, setProjectSummary] = useState(null);
  const [focusTasks, setFocusTasks] = useState([]);
  const [taskOverview, setTaskOverview] = useState(null);
  const [recentActivity, setRecentActivity] = useState([]);
  const [notifications, setNotifications] = useState([]);

  useEffect(() => {
    let cancelled = false;

    async function loadDashboard() {
      const [projRes, taskRes, actRes, notiRes] = await Promise.allSettled([
        globalProjects(),
        getGlobalTasks(),
        myActivityWS(1),
        getNotifications(),
      ]);

      if (cancelled) return;

      if (projRes.status === "fulfilled") {
        const data = projRes.value?.data;
        setProjects(Array.isArray(data?.projects) ? data.projects : []);
        setProjectSummary(data?.summary || null);
      }

      if (taskRes.status === "fulfilled") {
        const data = taskRes.value?.data;
        setTaskOverview(data?.overview || null);
        const overdue = (data?.overdue?.tasks || []).map((t) => ({ ...t, _bucket: "overdue" }));
        const dueToday = (data?.due_today?.tasks || []).map((t) => ({ ...t, _bucket: "due" }));
        const upcoming = (data?.upcoming?.tasks || []).map((t) => ({ ...t, _bucket: "upcoming" }));
        setFocusTasks([...overdue, ...dueToday, ...upcoming].slice(0, 5));
      }

      if (actRes.status === "fulfilled") {
        const data = actRes.value?.data;
        const items = Array.isArray(data?.results)
          ? data.results
          : Array.isArray(data)
            ? data
            : [];
        setRecentActivity(items.slice(0, 5));
      }

      if (notiRes.status === "fulfilled") {
        const data = notiRes.value?.data;
        const items = Array.isArray(data?.results)
          ? data.results
          : Array.isArray(data)
            ? data
            : [];
        setNotifications(items.slice(0, 5));
      }

      setIsLoading(false);
    }

    loadDashboard();
    return () => {
      cancelled = true;
    };
  }, []);

  const displayName =
    [user?.first_name, user?.last_name].filter(Boolean).join(" ") ||
    user?.username ||
    "there";

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <div className="mx-auto max-w-[1200px] px-6 py-6 lg:px-8">
      <WelcomeBanner
        displayName={displayName}
        isLoading={isLoading}
        activeProjects={projectSummary?.active_projects ?? projects.length}
        dueTasksCount={(taskOverview?.due_today ?? 0) + (taskOverview?.overdue ?? 0)}
        completedThisWeek={taskOverview?.completed_this_week ?? 0}
        unreadNotifications={unreadCount}
        onGoTasks={() => navigate("/tasks")}
        onGoProjects={() => navigate("/projects")}
      />

      <div className="mt-6 grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <ProjectsSection
            projects={projects.slice(0, 4)}
            isLoading={isLoading}
            onViewAll={() => navigate("/projects")}
            onOpenProject={(id) => navigate(`/projects/${id}`)}
          />
        </div>

        <div className="lg:col-span-2">
          <FocusSection
            tasks={focusTasks}
            isLoading={isLoading}
            onViewAll={() => navigate("/tasks")}
          />
        </div>
      </div>

      <div className="mt-6 grid gap-6 pb-8 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <RecentWorkSection
            events={recentActivity}
            isLoading={isLoading}
            onViewAll={() => navigate("/profile")}
          />
        </div>

        <div className="lg:col-span-2">
          <UpdatesSection
            notifications={notifications}
            isLoading={isLoading}
            onViewAll={() => navigate("/notifications")}
          />
        </div>
      </div>
    </div>
  );
}

/* =====================================================================
   WELCOME BANNER
====================================================================== */

function WelcomeBanner({
  displayName,
  isLoading,
  activeProjects,
  dueTasksCount,
  completedThisWeek,
  unreadNotifications,
  onGoTasks,
  onGoProjects,
}) {
  return (
    <div className="relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 px-6 py-6 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025] sm:px-8 sm:py-7">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.06] to-transparent dark:via-white/[0.1]" />
      <div className="pointer-events-none absolute right-0 top-0 h-full w-1/2 bg-gradient-to-l from-indigo-100/20 via-transparent to-transparent dark:from-indigo-500/[0.03]" />

      <div className="relative flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-50 sm:text-[24px]">
            {getGreeting()}, {displayName}{" "}
            <span className="inline-block" role="img" aria-label="wave">👋</span>
          </h1>
          <p className="mt-1.5 max-w-lg text-[14px] leading-relaxed text-zinc-500 dark:text-zinc-400">
            Your workspace is ready. Track projects, stay on top of priorities, and collaborate effortlessly.
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-2.5">
          <button
            type="button"
            onClick={onGoProjects}
            className="rounded-xl border border-zinc-200/80 bg-white/80 px-4 py-2.5 text-[13px] font-medium text-zinc-700 transition-colors hover:bg-zinc-50 dark:border-white/[0.08] dark:bg-white/[0.04] dark:text-zinc-200 dark:hover:bg-white/[0.08]"
          >
            Projects
          </button>
          <button
            type="button"
            onClick={onGoTasks}
            className="group/btn relative shrink-0 overflow-hidden rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-5 py-2.5 text-[13.5px] font-semibold text-white shadow-[0_2px_12px_-3px_rgba(79,70,229,0.35)] transition-all duration-200 hover:-translate-y-px hover:shadow-[0_6px_20px_-4px_rgba(79,70,229,0.45)] active:translate-y-0 active:scale-[0.985] dark:from-indigo-500 dark:to-violet-500"
          >
            <span className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/12 to-transparent transition-transform duration-700 group-hover/btn:translate-x-full" />
            <span className="relative">My Tasks</span>
          </button>
        </div>
      </div>

      {/* Quick live stats */}
      <div className="relative mt-5 grid grid-cols-2 gap-3 border-t border-zinc-200/60 pt-4 dark:border-white/[0.06] sm:grid-cols-4">
        {[
          { label: "Active Projects", value: activeProjects },
          { label: "Due / Overdue", value: dueTasksCount },
          { label: "Completed This Week", value: completedThisWeek },
          { label: "Unread Alerts", value: unreadNotifications },
        ].map((stat) => (
          <div key={stat.label} className="rounded-xl bg-zinc-50/70 px-3.5 py-2.5 dark:bg-white/[0.03]">
            <p className="text-[11px] font-medium text-zinc-500 dark:text-zinc-400">
              {stat.label}
            </p>
            {isLoading ? (
              <Skeleton className="mt-1.5 h-6 w-10" />
            ) : (
              <p className="mt-1 text-[20px] font-bold leading-none text-zinc-900 dark:text-zinc-100">
                {stat.value}
              </p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

/* =====================================================================
   PROJECTS SECTION
====================================================================== */

function ProjectsSection({ projects, isLoading, onViewAll, onOpenProject }) {
  return (
    <section>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">Projects</h2>
        <button
          type="button"
          onClick={onViewAll}
          className="text-[13px] font-medium text-indigo-600 transition-colors hover:text-indigo-700 dark:text-indigo-400 dark:hover:text-indigo-300"
        >
          View All →
        </button>
      </div>

      {isLoading ? (
        <div className="grid gap-3 sm:grid-cols-2">
          {[1, 2, 3, 4].map((idx) => (
            <div
              key={idx}
              className="rounded-2xl border border-zinc-200/70 bg-white/70 p-5 dark:border-white/[0.06] dark:bg-white/[0.025]"
            >
              <Skeleton className="h-4 w-3/4" />
              <Skeleton className="mt-2 h-3 w-1/2" />
              <Skeleton className="mt-5 h-1.5 w-full rounded-full" />
              <div className="mt-4 flex items-center justify-between">
                <div className="flex -space-x-1.5">
                  <Skeleton className="h-6 w-6 rounded-full" />
                  <Skeleton className="h-6 w-6 rounded-full" />
                </div>
                <Skeleton className="h-3 w-20" />
              </div>
            </div>
          ))}
        </div>
      ) : projects.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-zinc-200/80 bg-white/50 px-6 py-10 text-center dark:border-white/[0.08] dark:bg-white/[0.02]">
          <p className="text-[13.5px] font-medium text-zinc-700 dark:text-zinc-300">No projects yet</p>
          <p className="mt-1 text-[12.5px] text-zinc-400 dark:text-zinc-500">
            Create or join a project to track progress here.
          </p>
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {projects.map((project) => (
            <ProjectCard
              key={project.id}
              project={project}
              onClick={() => onOpenProject(project.id)}
            />
          ))}
        </div>
      )}
    </section>
  );
}

function ProjectCard({ project, onClick }) {
  const statusMap = {
    ACTIVE: { label: "Active", dot: "bg-emerald-500", text: "text-emerald-700 dark:text-emerald-400" },
    AT_RISK: { label: "At Risk", dot: "bg-amber-500", text: "text-amber-700 dark:text-amber-400" },
    PLANNING: { label: "Planning", dot: "bg-indigo-500", text: "text-indigo-700 dark:text-indigo-400" },
    ON_HOLD: { label: "On Hold", dot: "bg-zinc-400", text: "text-zinc-600 dark:text-zinc-400" },
    COMPLETED: { label: "Completed", dot: "bg-indigo-500", text: "text-indigo-700 dark:text-indigo-400" },
    CANCELLED: { label: "Cancelled", dot: "bg-red-500", text: "text-red-700 dark:text-red-400" },
  };
  const status = statusMap[project.status] || statusMap.ACTIVE;
  const progress = project.progress ?? 0;
  const members = Array.isArray(project.members) ? project.members : [];
  const workspaceName = project.workspace?.name || project.workspace_name || "Workspace";

  return (
    <div
      onClick={onClick}
      className="group relative cursor-pointer overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 p-5 backdrop-blur-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-zinc-300/80 hover:shadow-[0_8px_30px_-12px_rgba(24,24,27,0.1)] dark:border-white/[0.06] dark:bg-white/[0.025] dark:hover:border-white/[0.1] dark:hover:shadow-[0_16px_40px_-16px_rgba(0,0,0,0.35)]"
    >
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />

      <div className="flex items-start justify-between">
        <div className="min-w-0 flex-1">
          <h3 className="truncate text-[14px] font-semibold text-zinc-900 dark:text-zinc-100">
            {project.name}
          </h3>
          <p className="mt-0.5 truncate text-[12px] text-zinc-400 dark:text-zinc-500">
            {workspaceName}
          </p>
        </div>
      </div>

      <div className="mt-4">
        <div className="flex items-center justify-between text-[11px]">
          <span className="font-medium text-zinc-500 dark:text-zinc-400">Progress</span>
          <span className="font-semibold text-zinc-700 dark:text-zinc-300">{progress}%</span>
        </div>
        <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-white/[0.06]">
          <div
            className="h-full rounded-full bg-gradient-to-r from-indigo-500 to-violet-500 transition-all duration-500"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>

      <div className="mt-4 flex items-center justify-between">
        <div className="flex -space-x-1.5">
          {members.slice(0, 4).map((m, i) => (
            <div
              key={m.id || i}
              className="flex h-6 w-6 items-center justify-center rounded-full border-2 border-white bg-indigo-500 text-[8px] font-bold text-white dark:border-[#0B0C10]"
            >
              {m.initials || (m.username ? m.username.slice(0, 2).toUpperCase() : "U")}
            </div>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <span className={`flex items-center gap-1 text-[11px] font-medium ${status.text}`}>
            <span className={`h-1.5 w-1.5 rounded-full ${status.dot}`} />
            {status.label}
          </span>
          {project.updated_at && (
            <>
              <span className="text-[11px] text-zinc-300 dark:text-zinc-600">·</span>
              <span className="text-[11px] text-zinc-400 dark:text-zinc-500">
                {formatRelativeTime(project.updated_at)}
              </span>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

/* =====================================================================
   MY FOCUS SECTION
====================================================================== */

function FocusSection({ tasks, isLoading, onViewAll }) {
  const priorityDot = {
    CRITICAL: "bg-red-500",
    HIGH: "bg-amber-500",
    MEDIUM: "bg-indigo-500",
    LOW: "bg-zinc-400",
  };

  return (
    <section>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">My Focus</h2>
        <button
          type="button"
          onClick={onViewAll}
          className="flex h-5 min-w-[20px] items-center justify-center rounded-full bg-indigo-50 px-2 text-[11px] font-bold text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-400"
        >
          {isLoading ? "…" : tasks.length}
        </button>
      </div>

      <div className="relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />
        {isLoading ? (
          <div className="divide-y divide-zinc-100 dark:divide-white/[0.04]">
            {[1, 2, 3, 4].map((idx) => (
              <div key={idx} className="flex items-start gap-3 px-4 py-3.5">
                <Skeleton className="mt-0.5 h-7 w-7 shrink-0 rounded-lg" />
                <div className="min-w-0 flex-1 space-y-2">
                  <Skeleton className="h-3.5 w-3/4" />
                  <Skeleton className="h-3 w-1/2" />
                </div>
              </div>
            ))}
          </div>
        ) : tasks.length === 0 ? (
          <div className="px-4 py-10 text-center">
            <p className="text-[13px] font-medium text-zinc-600 dark:text-zinc-300">All caught up</p>
            <p className="mt-1 text-[12px] text-zinc-400 dark:text-zinc-500">
              No urgent tasks assigned right now.
            </p>
          </div>
        ) : (
          tasks.map((task, idx) => {
            const isOverdue = task._bucket === "overdue";
            const accent = isOverdue
              ? "bg-red-50 text-red-600 dark:bg-red-500/10 dark:text-red-400"
              : "bg-amber-50 text-amber-600 dark:bg-amber-500/10 dark:text-amber-400";
            return (
              <div
                key={task.id}
                onClick={onViewAll}
                className={`group flex cursor-pointer items-start gap-3 px-4 py-3.5 transition-colors hover:bg-zinc-50/80 dark:hover:bg-white/[0.02] ${
                  idx < tasks.length - 1 ? "border-b border-zinc-100 dark:border-white/[0.04]" : ""
                }`}
              >
                <div className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${accent}`}>
                  {isOverdue ? <AlertIcon /> : <ClockIcon />}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[13px] font-medium leading-snug text-zinc-800 dark:text-zinc-200">
                    {task.title}
                  </p>
                  <div className="mt-1 flex items-center gap-2">
                    <span className="truncate text-[11.5px] text-zinc-400 dark:text-zinc-500">
                      {task.project?.name || task.workspace?.name || "Task"}
                    </span>
                    {task.due_date && (
                      <>
                        <span className="text-[11px] text-zinc-300 dark:text-zinc-600">·</span>
                        <span className="shrink-0 text-[11.5px] text-zinc-400 dark:text-zinc-500">
                          {task.due_date}
                        </span>
                      </>
                    )}
                  </div>
                </div>
                <span
                  className={`mt-2 h-2 w-2 shrink-0 rounded-full ${priorityDot[task.priority] || priorityDot.MEDIUM}`}
                  title={task.priority}
                />
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}

/* =====================================================================
   RECENT WORK SECTION
====================================================================== */

function RecentWorkSection({ events, isLoading, onViewAll }) {
  return (
    <section>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">Recent Activity</h2>
        <button
          type="button"
          onClick={onViewAll}
          className="text-[13px] font-medium text-indigo-600 transition-colors hover:text-indigo-700 dark:text-indigo-400 dark:hover:text-indigo-300"
        >
          View All →
        </button>
      </div>

      <div className="overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
        {isLoading ? (
          <div className="divide-y divide-zinc-100 dark:divide-white/[0.04]">
            {[1, 2, 3, 4].map((idx) => (
              <div key={idx} className="flex items-center gap-3 px-4 py-3.5">
                <Skeleton className="h-8 w-8 shrink-0 rounded-lg" />
                <div className="min-w-0 flex-1 space-y-2">
                  <Skeleton className="h-3.5 w-2/3" />
                  <Skeleton className="h-3 w-1/3" />
                </div>
                <Skeleton className="h-3 w-14 shrink-0" />
              </div>
            ))}
          </div>
        ) : events.length === 0 ? (
          <div className="px-4 py-10 text-center">
            <p className="text-[13px] font-medium text-zinc-600 dark:text-zinc-300">No recent activity</p>
            <p className="mt-1 text-[12px] text-zinc-400 dark:text-zinc-500">
              Your workspace activity will show up here.
            </p>
          </div>
        ) : (
          events.map((item, idx) => (
            <div
              key={item.id || idx}
              className={`group flex items-center gap-3 px-4 py-3.5 transition-colors hover:bg-zinc-50/80 dark:hover:bg-white/[0.02] ${
                idx < events.length - 1 ? "border-b border-zinc-100 dark:border-white/[0.04]" : ""
              }`}
            >
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-400">
                <FolderIcon />
              </div>
              <div className="min-w-0 flex-1">
                <p className="truncate text-[13.5px] font-medium text-zinc-800 dark:text-zinc-200">
                  {item.description || item.title || "Activity recorded"}
                </p>
                <p className="mt-0.5 text-[11.5px] text-zinc-400 dark:text-zinc-500">
                  {item.workspace_name || item.event_type || "Workspace"}
                </p>
              </div>
              <span className="shrink-0 text-[11.5px] text-zinc-400 dark:text-zinc-500">
                {formatRelativeTime(item.created_at)}
              </span>
            </div>
          ))
        )}
      </div>
    </section>
  );
}

/* =====================================================================
   IMPORTANT UPDATES SECTION
====================================================================== */

function UpdatesSection({ notifications, isLoading, onViewAll }) {
  return (
    <section>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">Important Updates</h2>
        <button
          type="button"
          onClick={onViewAll}
          className="text-[13px] font-medium text-indigo-600 transition-colors hover:text-indigo-700 dark:text-indigo-400 dark:hover:text-indigo-300"
        >
          View All →
        </button>
      </div>

      <div className="overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
        {isLoading ? (
          <div className="space-y-4 px-4 py-4">
            {[1, 2, 3, 4].map((idx) => (
              <div key={idx} className="flex items-start gap-3">
                <Skeleton className="h-6 w-6 shrink-0 rounded-full" />
                <div className="min-w-0 flex-1 space-y-1.5">
                  <Skeleton className="h-3.5 w-4/5" />
                  <Skeleton className="h-3 w-1/3" />
                </div>
              </div>
            ))}
          </div>
        ) : notifications.length === 0 ? (
          <div className="px-4 py-10 text-center">
            <p className="text-[13px] font-medium text-zinc-600 dark:text-zinc-300">No notifications</p>
            <p className="mt-1 text-[12px] text-zinc-400 dark:text-zinc-500">
              You&apos;re up to date with everything.
            </p>
          </div>
        ) : (
          <div className="relative px-4 py-2">
            <div className="absolute bottom-0 left-[29px] top-0 w-px bg-zinc-100 dark:bg-white/[0.05]" />
            {notifications.map((item) => (
              <div key={item.id} className="relative flex items-start gap-3 py-3">
                <div
                  className={`relative z-10 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-white ${
                    item.is_read ? "bg-zinc-400 dark:bg-zinc-600" : "bg-indigo-500"
                  }`}
                >
                  <span className="scale-[0.6]"><SparkleIcon /></span>
                </div>
                <div className="min-w-0 flex-1 pt-0.5">
                  <p className="text-[13px] leading-snug text-zinc-700 dark:text-zinc-300">
                    {item.title || item.message}
                  </p>
                  <p className="mt-0.5 text-[11.5px] text-zinc-400 dark:text-zinc-500">
                    {formatRelativeTime(item.created_at)}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

/* =====================================================================
   ICONS
====================================================================== */

function ClockIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <polyline points="12 6 12 12 16 14" />
    </svg>
  );
}

function AlertIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
      <line x1="12" y1="9" x2="12" y2="13" />
      <line x1="12" y1="17" x2="12.01" y2="17" />
    </svg>
  );
}

function FolderIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2v11Z" />
    </svg>
  );
}

function SparkleIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z" />
    </svg>
  );
}
