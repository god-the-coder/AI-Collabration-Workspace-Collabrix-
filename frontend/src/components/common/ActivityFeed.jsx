import React from 'react';
import { timeAgo } from '../../utils/formatDate';

/* ======================================================================
   components/common/ActivityFeed.jsx
   Shared activity list — renders EventLog rows from the audit API.
   Used by Project Overview, Workspace Overview and Profile pages.
====================================================================== */

const EVENT_CONFIG = {
  WORKSPACE_CREATED: { iconBg: 'bg-indigo-50 dark:bg-indigo-500/10', iconCl: 'text-indigo-500 dark:text-indigo-400', icon: <FolderIcon /> },
  WORKSPACE_UPDATED: { iconBg: 'bg-violet-50 dark:bg-violet-500/10', iconCl: 'text-violet-500 dark:text-violet-400', icon: <FileIcon /> },
  WORKSPACE_MEMBER_ADDED: { iconBg: 'bg-blue-50 dark:bg-blue-500/10', iconCl: 'text-blue-500 dark:text-blue-400', icon: <UserIcon /> },
  WORKSPACE_MEMBER_REMOVED: { iconBg: 'bg-rose-50 dark:bg-rose-500/10', iconCl: 'text-rose-500 dark:text-rose-400', icon: <UserIcon /> },
  OWNERSHIP_TRANSFERRED: { iconBg: 'bg-amber-50 dark:bg-amber-500/10', iconCl: 'text-amber-500 dark:text-amber-400', icon: <UserIcon /> },

  PROJECT_CREATED: { iconBg: 'bg-indigo-50 dark:bg-indigo-500/10', iconCl: 'text-indigo-500 dark:text-indigo-400', icon: <FolderIcon /> },
  PROJECT_UPDATED: { iconBg: 'bg-violet-50 dark:bg-violet-500/10', iconCl: 'text-violet-500 dark:text-violet-400', icon: <FileIcon /> },
  PROJECT_ARCHIVED: { iconBg: 'bg-zinc-100 dark:bg-white/[0.06]', iconCl: 'text-zinc-500 dark:text-zinc-400', icon: <FolderIcon /> },

  TASK_CREATED: { iconBg: 'bg-indigo-50 dark:bg-indigo-500/10', iconCl: 'text-indigo-500 dark:text-indigo-400', icon: <FileIcon /> },
  TASK_ASSIGNED: { iconBg: 'bg-blue-50 dark:bg-blue-500/10', iconCl: 'text-blue-500 dark:text-blue-400', icon: <UserIcon /> },
  TASK_COMPLETED: { iconBg: 'bg-emerald-50 dark:bg-emerald-500/10', iconCl: 'text-emerald-500 dark:text-emerald-400', icon: <CheckIcon /> },
  TASK_STATUS_CHANGED: { iconBg: 'bg-violet-50 dark:bg-violet-500/10', iconCl: 'text-violet-500 dark:text-violet-400', icon: <FileIcon /> },
  TASK_DELETED: { iconBg: 'bg-rose-50 dark:bg-rose-500/10', iconCl: 'text-rose-500 dark:text-rose-400', icon: <FileIcon /> },

  COMMENT_ADDED: { iconBg: 'bg-blue-50 dark:bg-blue-500/10', iconCl: 'text-blue-500 dark:text-blue-400', icon: <MessageIcon /> },
  FILE_UPLOADED: { iconBg: 'bg-violet-50 dark:bg-violet-500/10', iconCl: 'text-violet-500 dark:text-violet-400', icon: <FileIcon /> },

  INVITATION_SENT: { iconBg: 'bg-blue-50 dark:bg-blue-500/10', iconCl: 'text-blue-500 dark:text-blue-400', icon: <UserIcon /> },
  INVITATION_ACCEPTED: { iconBg: 'bg-emerald-50 dark:bg-emerald-500/10', iconCl: 'text-emerald-500 dark:text-emerald-400', icon: <CheckIcon /> },
};

const DEFAULT_CONFIG = { iconBg: 'bg-zinc-100 dark:bg-white/[0.06]', iconCl: 'text-zinc-500 dark:text-zinc-400', icon: <FileIcon /> };

export default function ActivityFeed({ events, isLoading, error, emptyText = 'No recent activity yet.' }) {
  if (isLoading) {
    return (
      <div className="rounded-2xl border border-zinc-200/70 bg-white/70 px-4 py-6 text-center text-[13px] text-zinc-400 dark:border-white/[0.06] dark:bg-white/[0.025] dark:text-zinc-500">
        Loading activity...
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-2xl border border-zinc-200/70 bg-white/70 px-4 py-6 text-center text-[13px] text-red-500 dark:border-white/[0.06] dark:bg-white/[0.025]">
        {error}
      </div>
    );
  }

  if (!events || events.length === 0) {
    return (
      <div className="rounded-2xl border border-zinc-200/70 bg-white/70 px-4 py-6 text-center text-[13px] text-zinc-400 dark:border-white/[0.06] dark:bg-white/[0.025] dark:text-zinc-500">
        {emptyText}
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
      {events.map((item, idx) => {
        const cfg = EVENT_CONFIG[item.event_type] || DEFAULT_CONFIG;
        return (
          <div
            key={item.id}
            className={`flex items-center gap-3 px-4 py-3.5 transition-colors hover:bg-zinc-50/80 dark:hover:bg-white/[0.02] ${
              idx < events.length - 1 ? 'border-b border-zinc-100 dark:border-white/[0.04]' : ''
            }`}
          >
            <div className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${cfg.iconBg} ${cfg.iconCl}`}>
              {cfg.icon}
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] text-zinc-700 dark:text-zinc-300">
                {item.description || item.title}
              </p>
            </div>
            <span className="shrink-0 text-[11.5px] text-zinc-400 dark:text-zinc-500">
              {timeAgo(item.created_at)}
            </span>
          </div>
        );
      })}
    </div>
  );
}

// ─── ICONS ─────────────────────────────────────────────────────────────────

function CheckIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
      <polyline points="22 4 12 14.01 9 11.01" />
    </svg>
  );
}

function FolderIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2v11Z" />
    </svg>
  );
}

function FileIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="16" y1="13" x2="8" y2="13" />
      <line x1="16" y1="17" x2="8" y2="17" />
    </svg>
  );
}

function MessageIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v10Z" />
    </svg>
  );
}

function UserIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
      <circle cx="12" cy="7" r="4" />
    </svg>
  );
}
