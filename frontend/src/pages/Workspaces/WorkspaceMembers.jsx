import React, { useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import { membersWS, removeMemberWS, changeMemberRoleWS } from '../../api/workspace.api';
import InviteWorkspaceMemberModal from './InviteWorkspaceMemberModal';
import ConfirmDialog from '../../components/ui/ConfirmDialog';
import Avatar from '../../components/common/Avatar';



const ROLE_CONFIG = {
  OWNER:  { label: 'Owner',  bg: 'bg-indigo-50 dark:bg-indigo-500/10', text: 'text-indigo-700 dark:text-indigo-400' },
  ADMIN:  { label: 'Admin',  bg: 'bg-violet-50 dark:bg-violet-500/10', text: 'text-violet-700 dark:text-violet-400' },
  MEMBER: { label: 'Member', bg: 'bg-zinc-100  dark:bg-white/[0.06]',  text: 'text-zinc-600  dark:text-zinc-400'  },
  GUEST:  { label: 'Guest',  bg: 'bg-cyan-50   dark:bg-cyan-500/10',   text: 'text-cyan-700   dark:text-cyan-400'   },
};
// Backend status is always "OFFLINE" currently; uppercase from serializer
const STATUS_CONFIG = {
  ONLINE:  { label: 'Online',  dot: 'bg-emerald-500' },
  AWAY:    { label: 'Away',    dot: 'bg-amber-500'   },
  OFFLINE: { label: 'Offline', dot: 'bg-zinc-400 dark:bg-zinc-600' },
};
const FILTERS = ['All', 'Owners', 'Admins', 'Members', 'Guests', 'Pending'];
// Maps filter pill label → backend role value for filtering
const FILTER_ROLE_MAP = {
  Owners:  'OWNER',
  Admins:  'ADMIN',
  Members: 'MEMBER',
  Guests:  'GUEST',
};
// Normalize role to uppercase for consistent lookups
const normalizeRole = (role) => (role ? role.toUpperCase() : 'MEMBER');
// Construct media URL from a relative backend path (e.g. /uploads/avatar.jpg)
// VITE_API_URL is http://localhost:8000/api — strip /api suffix for media
const getMediaUrl = (url) => {
  if (!url) return null;
  const apiUrl = import.meta.env.VITE_API_URL;
  const baseUrl = apiUrl.replace(/\/api\/?$/, '');
  return `${baseUrl}${url}`;
};
// Format an ISO date string to a human-readable short date
const formatDate = (isoString) => {
  if (!isoString) return '—';
  try {
    return new Date(isoString).toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    });
  } catch {
    return '—';
  }
};
// Consistent avatar background colors for initials fallback
const AVATAR_COLORS = [
  'bg-indigo-500', 'bg-violet-500', 'bg-emerald-500', 'bg-amber-500',
  'bg-rose-500', 'bg-cyan-500', 'bg-orange-500',
];
const getAvatarColor = (id) => {
  // Derive a stable color from the member id string
  let hash = 0;
  for (let i = 0; i < (id || '').length; i++) {
    hash = id.charCodeAt(i) + ((hash << 5) - hash);
  }
  return AVATAR_COLORS[Math.abs(hash) % AVATAR_COLORS.length];
};
// ─── MAIN COMPONENT ────────────────────────────────────────────────────────
export default function WorkspaceMembers() {
  const { workspaceId } = useParams();
  const [isInviteOpen, setIsInviteOpen] = useState(false);
  const [summary, setSummary]               = useState(null);
  const [members, setMembers]               = useState([]);
  const [pendingInvites, setPendingInvites] = useState([]);
  const [isLoading, setIsLoading]           = useState(true);
  const [error, setError]                   = useState(null);
  const [search, setSearch]                 = useState('');
  const [activeFilter, setActiveFilter]     = useState('All');
  const fetchMembers = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const response = await membersWS(workspaceId);
      setSummary(response.data.summary);
      setMembers(response.data.members || []);
      setPendingInvites(response.data.pending_invitations || []);
    } catch (err) {
      console.error('WorkspaceMembers fetch error:', err);
      setError(
        err.response?.data?.detail ||
        err.response?.data?.message ||
        'Failed to load members. Please try again.'
      );
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (workspaceId) {
      fetchMembers();
    }
  }, [workspaceId]);
  // ── Client-side filtering ──────────────────────────────────────────────
  const filteredMembers = members.filter((member) => {
    const q = search.trim().toLowerCase();
    // Role filter
    if (activeFilter === 'Pending') {
      return false;
    }
    if (activeFilter !== 'All') {
      const expectedRole = FILTER_ROLE_MAP[activeFilter];
      if (normalizeRole(member.role) !== expectedRole) return false;
    }
    // Search filter
    if (q) {
      const nameMatch  = (member.username || '').toLowerCase().includes(q);
      const emailMatch = (member.email    || '').toLowerCase().includes(q);
      return nameMatch || emailMatch;
    }
    return true;
  });

  const filteredPendingInvites = pendingInvites.filter((inv) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    const nameMatch = (inv.username || '').toLowerCase().includes(q);
    const fullName = [inv.first_name, inv.last_name].filter(Boolean).join(' ').toLowerCase();
    const emailMatch = (inv.email || '').toLowerCase().includes(q);
    return nameMatch || fullName.includes(q) || emailMatch;
  });
  // ── Derived stats ─────────────────────────────────────────────────────
  const STATS = [
    {
      id: 'st1',
      label: 'Total Members',
      value: summary?.total_members ?? '—',
      iconBg: 'bg-indigo-50 dark:bg-indigo-500/10',
      iconCl: 'text-indigo-500 dark:text-indigo-400',
      icon: <UsersIcon />,
    },
    {
      id: 'st2',
      label: 'Online Members',
      value: summary?.online_members ?? '—',
      iconBg: 'bg-emerald-50 dark:bg-emerald-500/10',
      iconCl: 'text-emerald-500 dark:text-emerald-400',
      icon: <DotIcon />,
    },
    {
      id: 'st3',
      label: 'Admins',
      value: summary?.admins ?? '—',
      iconBg: 'bg-violet-50 dark:bg-violet-500/10',
      iconCl: 'text-violet-500 dark:text-violet-400',
      icon: <ShieldIcon />,
    },
    {
      id: 'st4',
      label: 'Pending Invites',
      value: summary?.pending_invites ?? '—',
      iconBg: 'bg-amber-50 dark:bg-amber-500/10',
      iconCl: 'text-amber-500 dark:text-amber-400',
      icon: <MailIcon />,
    },
  ];
  return (
    <div className="flex flex-col gap-8">
      <PageHeader onInviteClick={() => setIsInviteOpen(true)} />
      {/* Stats Cards — use real summary values */}
      <StatsCards stats={STATS} isLoading={isLoading} />
      <section>
        <Toolbar
          search={search}
          onSearchChange={setSearch}
          activeFilter={activeFilter}
          onFilterChange={setActiveFilter}
        />
        <div className="mt-4">
          {activeFilter === 'Pending' ? (
            <PendingInvitationsTable
              invites={filteredPendingInvites}
              isLoading={isLoading}
              error={error}
            />
          ) : (
            <MembersTable
              members={filteredMembers}
              isLoading={isLoading}
              error={error}
              workspaceId={workspaceId}
              onMemberChanged={fetchMembers}
            />
          )}
        </div>
      </section>
      <PendingInvitations pendingInvites={pendingInvites} isLoading={isLoading} />
      {isInviteOpen && (
        <InviteWorkspaceMemberModal
          workspaceId={workspaceId}
          onClose={() => setIsInviteOpen(false)}
          onInvited={fetchMembers}
        />
      )}
    </div>
  );
}
// ─── PAGE HEADER ────────────────────────────────────────────────────────────
function PageHeader({ onInviteClick }) {
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
      <div>
        <h1 className="text-[19px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-50">
          Members
        </h1>
        <p className="mt-1 text-[13.5px] text-zinc-500 dark:text-zinc-400">
          Manage workspace members and permissions.
        </p>
      </div>
      <button
        type="button"
        onClick={onInviteClick}
        className="group/btn relative shrink-0 overflow-hidden rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-2.5 text-[13px] font-semibold text-white shadow-[0_2px_12px_-3px_rgba(79,70,229,0.35)] transition-all duration-200 hover:-translate-y-px hover:shadow-[0_6px_20px_-4px_rgba(79,70,229,0.45)] active:translate-y-0 active:scale-[0.985] dark:from-indigo-500 dark:to-violet-500"
      >
        <span className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/12 to-transparent transition-transform duration-700 group-hover/btn:translate-x-full" />
        <span className="relative flex items-center gap-1.5">
          <UserPlusIcon />
          Invite Member
        </span>
      </button>
    </div>
  );
}
// ─── STATS CARDS ────────────────────────────────────────────────────────────
function StatsCards({ stats, isLoading }) {
  return (
    <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
      {stats.map((stat) => (
        <div
          key={stat.id}
          className="relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 px-5 py-4 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]"
        >
          <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />
          <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${stat.iconBg} ${stat.iconCl}`}>
            {stat.icon}
          </div>
          <p className="mt-3 text-[12px] font-medium text-zinc-500 dark:text-zinc-400">
            {stat.label}
          </p>
          <p className="mt-0.5 text-[24px] font-bold leading-none tracking-tight text-zinc-900 dark:text-zinc-50">
            {isLoading ? '—' : stat.value}
          </p>
        </div>
      ))}
    </div>
  );
}
// ─── TOOLBAR: search + filter pills ────────────────────────────────────────
function Toolbar({ search, onSearchChange, activeFilter, onFilterChange }) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      {/* Search */}
      <div className="relative sm:w-72">
        <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
          <SearchIcon />
        </div>
        <input
          type="text"
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search members..."
          className="h-9 w-full rounded-xl border border-zinc-200 bg-zinc-100/60 pl-9 pr-4 text-[13px] text-zinc-900 placeholder:text-zinc-400 focus:outline-none dark:border-white/[0.07] dark:bg-white/[0.04] dark:text-zinc-100 dark:placeholder:text-zinc-500"
        />
      </div>
      {/* Filter pills */}
      <div className="flex flex-wrap items-center gap-1.5">
        {FILTERS.map((filter) => {
          const isActive = filter === activeFilter;
          return (
            <button
              key={filter}
              type="button"
              onClick={() => onFilterChange(filter)}
              className={`rounded-full px-3 py-1.5 text-[12px] font-medium transition-colors ${
                isActive
                  ? 'bg-indigo-50 text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-400'
                  : 'text-zinc-500 hover:bg-zinc-100 hover:text-zinc-700 dark:text-zinc-400 dark:hover:bg-white/[0.05] dark:hover:text-zinc-200'
              }`}
            >
              {filter}
            </button>
          );
        })}
      </div>
    </div>
  );
}
// ─── MEMBERS TABLE ──────────────────────────────────────────────────────────
function MembersTable({ members, isLoading, error, workspaceId, onMemberChanged }) {
  // Loading skeleton rows
  if (isLoading) {
    return (
      <div className="overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[820px] border-collapse text-left">
            <thead>
              <tr className="border-b border-zinc-100 dark:border-white/[0.05]">
                <Th>Name</Th>
                <Th>Email</Th>
                <Th>Role</Th>
                <Th>Status</Th>
                <Th>Joined</Th>
                <Th>Last Active</Th>
                <Th className="text-right">Actions</Th>
              </tr>
            </thead>
            <tbody>
              {[1, 2, 3, 4].map((n) => (
                <tr key={n} className="border-b border-zinc-100 dark:border-white/[0.04]">
                  {[1, 2, 3, 4, 5, 6, 7].map((c) => (
                    <td key={c} className="px-4 py-3.5">
                      <div className="h-4 w-full max-w-[120px] animate-pulse rounded bg-zinc-100 dark:bg-white/[0.06]" />
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }
  // Error state
  if (error) {
    return (
      <div className="flex items-center justify-center rounded-2xl border border-red-200/70 bg-red-50/50 py-12 dark:border-red-500/10 dark:bg-red-500/5">
        <p className="text-[13px] text-red-600 dark:text-red-400">{error}</p>
      </div>
    );
  }
  // Empty state
  if (members.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-2 rounded-2xl border border-zinc-200/70 bg-white/70 py-14 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
        <UsersIcon />
        <p className="mt-1 text-[13px] font-medium text-zinc-500 dark:text-zinc-400">
          No members found.
        </p>
      </div>
    );
  }
  return (
    <div className="overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />
      <div className="overflow-x-auto">
        <table className="w-full min-w-[820px] border-collapse text-left">
          <thead>
            <tr className="border-b border-zinc-100 dark:border-white/[0.05]">
              <Th>Name</Th>
              <Th>Email</Th>
              <Th>Role</Th>
              <Th>Status</Th>
              <Th>Joined</Th>
              <Th>Last Active</Th>
              <Th className="text-right">Actions</Th>
            </tr>
          </thead>
          <tbody>
            {members.map((member, idx) => (
              <MemberRow
                key={member.id}
                member={member}
                isLast={idx === members.length - 1}
                workspaceId={workspaceId}
                onMemberChanged={onMemberChanged}
              />
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
function Th({ children, className = '' }) {
  return (
    <th className={`px-4 py-3 text-[11px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500 ${className}`}>
      {children}
    </th>
  );
}
function MemberRow({ member, isLast, workspaceId, onMemberChanged }) {
  // Backend role is uppercase (OWNER/ADMIN/MEMBER)
  const roleKey  = normalizeRole(member.role);
  const role     = ROLE_CONFIG[roleKey] || ROLE_CONFIG.MEMBER;
  // Backend status is uppercase (ONLINE/AWAY/OFFLINE)
  const statusKey = (member.status || 'OFFLINE').toUpperCase();
  const status    = STATUS_CONFIG[statusKey] || STATUS_CONFIG.OFFLINE;
  const avatarUrl  = getMediaUrl(member.avatar);
  return (
    <tr
      className={`group transition-colors hover:bg-zinc-50/80 dark:hover:bg-white/[0.02] ${
        isLast ? '' : 'border-b border-zinc-100 dark:border-white/[0.04]'
      }`}
    >
      {/* Name + avatar */}
      <td className="px-4 py-3.5">
        <div className="flex items-center gap-2.5">
          <Avatar
            src={avatarUrl}
            initials={member.initials || '??'}
            name={member.username}
            userId={member.user_id}
            size="sm"
            rounded="rounded-full"
          />
          <span className="whitespace-nowrap text-[13px] font-medium text-zinc-800 dark:text-zinc-200">
            {member.username || '—'}
            {member.is_current_user && (
              <span className="ml-1.5 rounded-full bg-indigo-50 px-1.5 py-0.5 text-[10px] font-medium text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-400">
                You
              </span>
            )}
          </span>
        </div>
      </td>
      {/* Email */}
      <td className="px-4 py-3.5">
        <span className="whitespace-nowrap text-[12.5px] text-zinc-500 dark:text-zinc-400">
          {member.email || '—'}
        </span>
      </td>
      {/* Role */}
      <td className="px-4 py-3.5">
        <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${role.bg} ${role.text}`}>
          {role.label}
        </span>
      </td>
      {/* Status */}
      <td className="px-4 py-3.5">
        <span className="flex items-center gap-1.5 whitespace-nowrap text-[12.5px] text-zinc-600 dark:text-zinc-400">
          <span className={`h-1.5 w-1.5 rounded-full ${status.dot}`} />
          {status.label}
        </span>
      </td>
      {/* Joined */}
      <td className="px-4 py-3.5">
        <span className="whitespace-nowrap text-[12.5px] text-zinc-500 dark:text-zinc-400">
          {formatDate(member.joined_at)}
        </span>
      </td>
      {/* Last active */}
      <td className="px-4 py-3.5">
        <span className="whitespace-nowrap text-[12.5px] text-zinc-500 dark:text-zinc-400">
          {formatDate(member.last_active_at)}
        </span>
      </td>
      {/* Actions */}
      <td className="px-4 py-3.5 text-right">
        <RowMenu
          member={member}
          workspaceId={workspaceId}
          onMemberChanged={onMemberChanged}
        />
      </td>
    </tr>
  );
}
// ─── ROW ACTIONS MENU (⋮) ───────────────────────────────────────────────────
function RowMenu({ member, workspaceId, onMemberChanged }) {
  const [isOpen, setIsOpen] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [actionError, setActionError] = useState('');
  const [showRemoveConfirm, setShowRemoveConfirm] = useState(false);
  const containerRef = useRef(null);
  useEffect(() => {
    function handlePointerDown(e) {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    }
    function handleKeyDown(e) {
      if (e.key === 'Escape') setIsOpen(false);
    }
    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, []);

  const roleKey = normalizeRole(member.role);
  const isOwner = roleKey === 'OWNER';
  const isSelf = !!member.is_current_user;
  const nextRole = roleKey === 'ADMIN' ? 'MEMBER' : 'ADMIN';

  const extractError = (err) => {
    const data = err.response?.data;
    const errors = data?.errors;
    if (typeof errors === 'string') return errors;
    if (Array.isArray(errors)) return errors[0];
    if (errors && typeof errors === 'object') {
      const first = Object.values(errors)[0];
      return Array.isArray(first) ? first[0] : first;
    }
    return data?.message || 'Something went wrong. Please try again.';
  };

  const handleChangeRole = async () => {
    setIsBusy(true);
    setActionError('');
    try {
      await changeMemberRoleWS(workspaceId, member.user_id, nextRole);
      setIsOpen(false);
      if (onMemberChanged) onMemberChanged();
    } catch (err) {
      setActionError(extractError(err));
    } finally {
      setIsBusy(false);
    }
  };

  const handleRemove = async () => {
    setIsBusy(true);
    setActionError('');
    try {
      await removeMemberWS(workspaceId, member.user_id);
      setShowRemoveConfirm(false);
      setIsOpen(false);
      if (onMemberChanged) onMemberChanged();
    } catch (err) {
      setShowRemoveConfirm(false);
      setActionError(extractError(err));
    } finally {
      setIsBusy(false);
    }
  };

  if (isOwner || isSelf) {
    return (
      <button
        type="button"
        disabled
        aria-label="No actions available"
        className="flex h-8 w-8 items-center justify-center rounded-lg text-zinc-300 dark:text-zinc-700"
      >
        <MoreVerticalIcon />
      </button>
    );
  }

  return (
    <>
      <div ref={containerRef} className="relative inline-block text-left">
      <button
        type="button"
        onClick={() => setIsOpen((p) => !p)}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        aria-label={`Actions for ${member.username}`}
        className={`flex h-8 w-8 items-center justify-center rounded-lg transition-colors ${
          isOpen
            ? 'bg-zinc-100 text-zinc-700 dark:bg-white/[0.08] dark:text-zinc-200'
            : 'text-zinc-400 hover:bg-zinc-100 hover:text-zinc-600 dark:text-zinc-500 dark:hover:bg-white/[0.05] dark:hover:text-zinc-300'
        }`}
      >
        <MoreVerticalIcon />
      </button>
      <div
        role="menu"
        aria-label={`Actions for ${member.username}`}
        className={`absolute right-0 top-[calc(100%+6px)] z-30 w-52 origin-top-right overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/95 shadow-[0_8px_30px_-8px_rgba(24,24,27,0.14)] backdrop-blur-xl transition-all duration-150 ease-out dark:border-white/[0.06] dark:bg-[#111218]/95 dark:shadow-[0_20px_50px_-12px_rgba(0,0,0,0.55)] ${
          isOpen
            ? 'pointer-events-auto translate-y-0 scale-100 opacity-100'
            : 'pointer-events-none -translate-y-1 scale-[0.98] opacity-0'
        }`}
      >
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.06] to-transparent dark:via-white/[0.1]" />
        {actionError && (
          <div className="px-4 py-2.5 text-[11.5px] text-red-600 dark:text-red-400">
            {actionError}
          </div>
        )}
        <div className="py-1.5">
          <button
            type="button"
            role="menuitem"
            disabled={isBusy}
            onClick={handleChangeRole}
            className="flex w-full items-center px-4 py-2.5 text-left text-[13px] font-medium text-zinc-700 transition-colors hover:bg-zinc-50/80 disabled:opacity-50 dark:text-zinc-300 dark:hover:bg-white/[0.04]"
          >
            {nextRole === 'ADMIN' ? 'Make Admin' : 'Make Member'}
          </button>
        </div>
        <div className="h-px bg-zinc-100 dark:bg-white/[0.05]" />
        <div className="py-1.5">
          <button
            type="button"
            role="menuitem"
            disabled={isBusy}
            onClick={() => { setIsOpen(false); setShowRemoveConfirm(true); }}
            className="flex w-full items-center px-4 py-2.5 text-left text-[13px] font-medium text-zinc-700 transition-colors hover:bg-red-50 hover:text-red-600 disabled:opacity-50 dark:text-zinc-300 dark:hover:bg-red-500/10 dark:hover:text-red-400"
          >
            Remove Member
          </button>
        </div>
      </div>
    </div>

    <ConfirmDialog
      open={showRemoveConfirm}
        title={`Remove ${member.username}?`}
        message="They will lose access to all projects and files in this workspace. You can invite them back later."
        confirmLabel="Remove"
        variant="danger"
        isLoading={isBusy}
        onConfirm={handleRemove}
        onCancel={() => setShowRemoveConfirm(false)}
      />
    </>
  );
}
// ─── PENDING INVITATIONS ────────────────────────────────────────────────────
function PendingInvitationsTable({ invites, isLoading, error }) {
  if (isLoading) {
    return (
      <div className="overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 p-4 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
        <div className="space-y-3">
          {[1, 2].map((n) => (
            <div key={n} className="h-10 w-full animate-pulse rounded-xl bg-zinc-100 dark:bg-white/[0.06]" />
          ))}
        </div>
      </div>
    );
  }
  if (error) {
    return (
      <div className="flex items-center justify-center rounded-2xl border border-red-200/70 bg-red-50/50 py-12 dark:border-red-500/10 dark:bg-red-500/5">
        <p className="text-[13px] text-red-600 dark:text-red-400">{error}</p>
      </div>
    );
  }
  if (!invites || invites.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center gap-2 rounded-2xl border border-zinc-200/70 bg-white/70 py-14 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
        <MailIcon />
        <p className="mt-1 text-[13px] font-medium text-zinc-500 dark:text-zinc-400">
          No pending invitations
        </p>
      </div>
    );
  }
  return (
    <div className="relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />
      <div className="divide-y divide-zinc-100 dark:divide-white/[0.04]">
        {invites.map((inv) => {
          const fullName = [inv.first_name, inv.last_name].filter(Boolean).join(' ').trim();
          const displayName = fullName || inv.username || inv.email;
          const roleKey = normalizeRole(inv.role);
          const role = ROLE_CONFIG[roleKey] || ROLE_CONFIG.MEMBER;
          return (
            <div
              key={inv.id}
              className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 transition-colors hover:bg-zinc-50/80 dark:hover:bg-white/[0.02]"
            >
              <div className="flex min-w-0 items-center gap-3">
                <Avatar
                  src={inv.avatar}
                  initials={inv.initials || '??'}
                  name={displayName}
                  userId={inv.user_id}
                  size="sm"
                  rounded="rounded-full"
                />
                <div className="min-w-0">
                  <p className="truncate text-[13px] font-medium text-zinc-800 dark:text-zinc-200">
                    {displayName}
                  </p>
                  <p className="truncate text-[12px] text-zinc-500 dark:text-zinc-400">
                    {inv.email}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2.5">
                <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-medium ${role.bg} ${role.text}`}>
                  {role.label}
                </span>
                <span className="inline-flex items-center rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-700 dark:bg-amber-500/10 dark:text-amber-400">
                  Pending
                </span>
                <span className="text-[12px] text-zinc-400 dark:text-zinc-500">
                  Sent {formatDate(inv.created_at)}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function PendingInvitations({ pendingInvites = [], isLoading }) {
  return (
    <section>
      <h2 className="mb-4 text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">
        Pending Invitations
      </h2>
      {pendingInvites.length === 0 && !isLoading ? (
        <div className="overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
          <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />
          <div className="flex flex-col items-center justify-center gap-2 py-10">
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-zinc-100 text-zinc-400 dark:bg-white/[0.06] dark:text-zinc-500">
              <MailIcon />
            </div>
            <p className="text-[13px] text-zinc-400 dark:text-zinc-500">
              No pending invitations.
            </p>
          </div>
        </div>
      ) : (
        <PendingInvitationsTable invites={pendingInvites} isLoading={isLoading} error={null} />
      )}
    </section>
  );
}
// ─── ICONS ─────────────────────────────────────────────────────────────────
function SearchIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-zinc-400 dark:text-zinc-500">
      <circle cx="11" cy="11" r="8" />
      <line x1="21" y1="21" x2="16.65" y2="16.65" />
    </svg>
  );
}
function UserPlusIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
      <circle cx="8.5" cy="7" r="4" />
      <line x1="20" y1="8" x2="20" y2="14" />
      <line x1="23" y1="11" x2="17" y2="11" />
    </svg>
  );
}
function UsersIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
      <circle cx="9" cy="7" r="4" />
      <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
      <path d="M16 3.13a4 4 0 0 1 0 7.75" />
    </svg>
  );
}
function DotIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" stroke="none">
      <circle cx="12" cy="12" r="6" />
    </svg>
  );
}
function ShieldIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" />
    </svg>
  );
}
function MailIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="2" y="4" width="20" height="16" rx="2" />
      <path d="m22 6-10 7L2 6" />
    </svg>
  );
}
function MoreVerticalIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="5" r="1.5" fill="currentColor" stroke="none" />
      <circle cx="12" cy="12" r="1.5" fill="currentColor" stroke="none" />
      <circle cx="12" cy="19" r="1.5" fill="currentColor" stroke="none" />
    </svg>
  );
}
function CloseIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="18" y1="6" x2="6" y2="18" />
      <line x1="6" y1="6" x2="18" y2="18" />
    </svg>
  );
}
function ChevronDownIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" className="text-zinc-400 dark:text-zinc-500">
      <polyline points="6 9 12 15 18 9" />
    </svg>
  );
}



