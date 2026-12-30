


import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { Link } from "react-router-dom";
import useAuthStore from "../../store/authStore";
import { getMediaUrl } from "../../utils/media";
import {
  useNotificationMutations,
  useNotificationsQuery,
} from "../../hooks/queries/useNotificationsQuery";
import { acceptInvitationFromNotificationWS } from "../../api/workspace.api";

const GlobalSearchModal = lazy(() => import("./GlobalSearchModal"));

function getUserInitials(user) {
  const username = (user?.username || "").trim();
  if (username) {
    const parts = username.split(/[\s_.-]+/).filter(Boolean);
    if (parts.length >= 2) {
      return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
    }
    return username.slice(0, 2).toUpperCase();
  }
  const first = user?.first_name?.[0] || "";
  const last = user?.last_name?.[0] || "";
  return `${first}${last}`.toUpperCase() || "U";
}

const NOTIF_TYPE_CONFIG = {
  mention: {
    dot: "bg-blue-500",
    icon: (
      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="12" cy="12" r="4" />
        <path d="M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-3.92 7.94" />
      </svg>
    ),
  },
  approval: {
    dot: "bg-violet-500",
    icon: (
      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
        <polyline points="22 4 12 14.01 9 11.01" />
      </svg>
    ),
  },
  assigned: {
    dot: "bg-indigo-500",
    icon: (
      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
        <circle cx="8.5" cy="7" r="4" />
        <line x1="20" y1="8" x2="20" y2="14" />
        <line x1="23" y1="11" x2="17" y2="11" />
      </svg>
    ),
  },
  blocker: {
    dot: "bg-red-500",
    icon: (
      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z" />
        <line x1="12" y1="9" x2="12" y2="13" />
        <line x1="12" y1="17" x2="12.01" y2="17" />
      </svg>
    ),
  },
  ai: {
    dot: "bg-emerald-500",
    icon: (
      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z" />
      </svg>
    ),
  },
};

/* =====================================================================
   NAVBAR  — default export
   Props:
     user  { name, initials, email, role }
====================================================================== */

export default function Navbar({ mobileMenuOpen = false, onToggleMobileMenu }) {
  const [searchOpen, setSearchOpen] = useState(false);
  const authUser = useAuthStore((state) => state.user);

  const profileUser = {
    name:
      [authUser?.first_name, authUser?.last_name].filter(Boolean).join(" ") ||
      authUser?.username ||
      "User",
    initials: getUserInitials(authUser),
    email: authUser?.email || "",
    role: authUser?.username ? `@${authUser.username}` : "Member",
    avatarUrl: getMediaUrl(authUser?.avatar),
  };

  useEffect(() => {
    const handleKeyDown = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  return (
    <>
    <nav
      aria-label="Top navigation"
      className="sticky top-0 z-50 flex h-14 shrink-0 items-center border-b border-zinc-200/70 bg-white/80 px-3 backdrop-blur-xl dark:border-white/[0.06] dark:bg-[#111218]/80 sm:px-4 lg:px-6"
    >
      {/* Left — Mobile Menu + Logo */}
      <div className="flex items-center gap-2">
        {onToggleMobileMenu && (
          <button
            type="button"
            onClick={onToggleMobileMenu}
            aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
            aria-expanded={mobileMenuOpen}
            className="flex h-9 w-9 items-center justify-center rounded-xl text-zinc-600 transition-colors hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-white/[0.06] md:hidden"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <line x1="3" y1="6" x2="21" y2="6" />
              <line x1="3" y1="12" x2="21" y2="12" />
              <line x1="3" y1="18" x2="21" y2="18" />
            </svg>
          </button>
        )}
        <CollabrixMark />
        <span className="text-[16px] font-semibold tracking-tight">Collabrix</span>
      </div>

      {/* Center — Search */}
      <div className="ml-8 hidden flex-1 justify-center md:flex">
        <button
          type="button"
          onClick={() => setSearchOpen(true)}
          aria-label="Open global search"
          className="relative flex h-9 w-full max-w-md items-center rounded-xl border border-zinc-200 bg-zinc-100/60 pl-9 pr-14 text-left text-[13px] text-zinc-400 transition-colors hover:border-zinc-300 hover:bg-zinc-100 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-white/[0.07] dark:bg-white/[0.04] dark:text-zinc-500 dark:hover:border-white/[0.14]"
        >
          <span className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
            <SearchIcon />
          </span>
          <span className="truncate">Search projects, tasks, workspaces, people...</span>
          <span className="pointer-events-none absolute inset-y-0 right-0 flex items-center pr-3">
            <kbd className="hidden rounded-md border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 text-[10px] font-medium text-zinc-400 dark:border-white/[0.08] dark:bg-white/[0.04] dark:text-zinc-500 sm:inline-block">
              ⌘K
            </kbd>
          </span>
        </button>
      </div>

      {/* Right — Actions */}
      <div className="ml-auto flex items-center gap-1">
        <button
          type="button"
          onClick={() => setSearchOpen(true)}
          aria-label="Open global search"
          className="flex h-8 w-8 items-center justify-center rounded-lg text-zinc-500 transition-colors hover:bg-zinc-100 hover:text-zinc-700 dark:text-zinc-400 dark:hover:bg-white/[0.06] dark:hover:text-zinc-200 md:hidden"
        >
          <SearchIcon />
        </button>

        <NavbarButton 
          aria-label="AI Assistant">
           <Link to={"/ai-assistant"}><SparkleIcon /></Link>
            
        </NavbarButton>

        <NotificationMenu />

        {/* <NavbarButton aria-label="Settings">
          <SettingsIcon />
        </NavbarButton> */}

        <ProfileMenu user={profileUser} />
      </div>
    </nav>
    <Suspense fallback={null}>
      <GlobalSearchModal
        isOpen={searchOpen}
        onClose={() => setSearchOpen(false)}
      />
    </Suspense>
    </>
  );
}

/* =====================================================================
   NAVBAR BUTTON  — generic icon button used in the navbar right cluster
====================================================================== */

function NavbarButton({ children, badge }) {
  return (
    <button
      type="button"
      className="relative flex h-8 w-8 items-center justify-center rounded-lg text-zinc-500 transition-colors hover:bg-zinc-100 hover:text-zinc-700 dark:text-zinc-400 dark:hover:bg-white/[0.06] dark:hover:text-zinc-200"
    >
      {children}
      {badge > 0 && (
        <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-500 px-1 text-[9px] font-bold text-white">
          {badge}
        </span>
      )}
    </button>
  );
}

/* =====================================================================
   PROFILE MENU
====================================================================== */

function ProfileMenu({ user }) {
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef(null);
  const navigate = useNavigate();
  const logout = useAuthStore((state) => state.logout);

  const handleLogout = async () => {
    setIsOpen(false);
    await logout();
    navigate("/login", { replace: true });
  };

  useEffect(() => {
    function handlePointerDown(e) {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    }
    function handleKeyDown(e) {
      if (e.key === "Escape") setIsOpen(false);
    }
    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  const menuItems = [
    { label: "View Profile",          icon: <UserIcon />, path:"/profile" },
    // { label: "Appearance",            icon: <PaletteIcon /> },
    // { label: "Notification Settings", icon: <BellIcon /> },
    // { label: "Security",              icon: <LockIcon /> },
    { label: "Settings",              icon: <SettingsIcon />, path:"/settings" },
  ];

  return (
    <div ref={containerRef} className="relative ml-2">
      {/* Trigger */}
      <button
        type="button"
        onClick={() => setIsOpen((p) => !p)}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        aria-label="Open profile menu"
        className="flex h-8 w-8 items-center justify-center overflow-hidden rounded-full bg-gradient-to-br from-indigo-500 to-violet-500 text-[12px] font-bold text-white transition-shadow focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/40 dark:focus-visible:ring-indigo-400/50"
      >
        {user.avatarUrl ? (
          <img
            src={user.avatarUrl}
            alt={user.name}
            className="h-full w-full object-cover"
          />
        ) : (
          user.initials
        )}
      </button>

      {/* Mobile scrim */}
      <div
        onClick={() => setIsOpen(false)}
        aria-hidden="true"
        className={`fixed inset-0 z-[55] bg-zinc-900/30 backdrop-blur-[2px] transition-opacity duration-150 sm:hidden ${
          isOpen ? "pointer-events-auto opacity-100" : "pointer-events-none opacity-0"
        }`}
      />

      {/* Panel — desktop dropdown / mobile bottom sheet */}
      <div
        role="menu"
        aria-label="Profile menu"
        className={`fixed inset-x-0 bottom-0 z-[60] w-full origin-bottom overflow-hidden rounded-t-2xl border-t border-zinc-200/70 bg-white/95 shadow-[0_-8px_30px_-8px_rgba(24,24,27,0.12)] backdrop-blur-xl transition-all duration-150 ease-out dark:border-white/[0.06] dark:bg-[#111218]/95 dark:shadow-[0_-20px_50px_-12px_rgba(0,0,0,0.55)] sm:absolute sm:inset-x-auto sm:bottom-auto sm:right-0 sm:top-[calc(100%+10px)] sm:w-72 sm:origin-top-right sm:rounded-2xl sm:border sm:shadow-[0_8px_30px_-8px_rgba(24,24,27,0.12)] dark:sm:shadow-[0_20px_50px_-12px_rgba(0,0,0,0.55)] ${
          isOpen
            ? "pointer-events-auto translate-y-0 scale-100 opacity-100"
            : "pointer-events-none translate-y-2 scale-[0.98] opacity-0 sm:translate-y-0"
        }`}
      >
        {/* Top hairline */}
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.06] to-transparent dark:via-white/[0.1]" />

        {/* User header */}
        <div className="flex items-center gap-3 px-4 py-4">
          <div className="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-full border-2 border-white bg-gradient-to-br from-indigo-500 to-violet-500 text-[15px] font-bold text-white dark:border-[#111218]">
            {user.avatarUrl ? (
              <img
                src={user.avatarUrl}
                alt={user.name}
                className="h-full w-full object-cover"
              />
            ) : (
              user.initials
            )}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-[14px] font-semibold text-zinc-900 dark:text-zinc-100">
              {user.name}
            </p>
            <p className="truncate text-[12px] text-zinc-500 dark:text-zinc-400">
              {user.role}
            </p>
            <p className="mt-0.5 truncate text-[11.5px] text-zinc-400 dark:text-zinc-500">
              {user.email}
            </p>
          </div>
        </div>

        <div className="h-px bg-zinc-100 dark:bg-white/[0.05]" />

        {/* Menu items */}
        <div className="py-1.5">
          {menuItems.map((item) => (
            <NavLink
              to={item.path}
              key={item.label}
              type="button"
              role="menuitem"
              className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-[13px] font-medium text-zinc-700 transition-colors hover:bg-zinc-50/80 dark:text-zinc-300 dark:hover:bg-white/[0.04]"
            >
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg text-zinc-500 dark:text-zinc-400">
                {item.icon}
              </span>
              {item.label}
            </NavLink>
          ))}
        </div>

        <div className="h-px bg-zinc-100 dark:bg-white/[0.05]" />

        {/* Logout — red accent on hover only */}
        <div className="py-1.5">
          <button
            type="button"
            role="menuitem"
            onClick={handleLogout}
            className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-[13px] font-medium text-zinc-700 transition-colors hover:bg-red-50 hover:text-red-600 dark:text-zinc-300 dark:hover:bg-red-500/10 dark:hover:text-red-400"
          >
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg">
              <LogOutIcon />
            </span>
            Logout
          </button>
        </div>
      </div>
    </div>
  );
}

/* =====================================================================
   NOTIFICATION MENU
====================================================================== */

function NotificationMenu() {
  const navigate = useNavigate();
  const [isOpen, setIsOpen] = useState(false);
  const [acceptingInvitationId, setAcceptingInvitationId] = useState(null);
  const [actionError, setActionError] = useState(null);
  const containerRef = useRef(null);

  const { data: items = [], isLoading } = useNotificationsQuery();
  const {
    markRead: markReadMutation,
    markAllRead: markAllReadMutation,
    clearAll: clearAllMutation,
    invalidate: invalidateNotifications,
  } = useNotificationMutations();

  const unreadCount = items.filter((n) => n.unread).length;

  useEffect(() => {
    function handlePointerDown(e) {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    }
    function handleKeyDown(e) {
      if (e.key === "Escape") setIsOpen(false);
    }
    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, []);

  async function markAllRead() {
    try {
      await markAllReadMutation.mutateAsync();
    } catch (err) {
      console.error("Failed to mark all notifications read", err);
    }
  }

  async function markOneRead(id) {
    const target = items.find((n) => n.id === id);
    if (!target || !target.unread) return;
    try {
      await markReadMutation.mutateAsync(id);
    } catch (err) {
      console.error("Failed to mark notification read", err);
    }
  }

  async function acceptInvitation(notif) {
    setAcceptingInvitationId(notif.id);
    setActionError(null);
    try {
      const response = await acceptInvitationFromNotificationWS(notif.id);
      await invalidateNotifications();
      setIsOpen(false);
      const workspaceId = response.data?.workspace?.id;
      navigate(workspaceId ? `/workspaces/${workspaceId}` : "/workspaces");
    } catch (err) {
      console.error("Failed to accept workspace invitation", err);
      setActionError(
        err.response?.data?.detail ||
        err.response?.data?.message ||
        "Failed to accept the workspace invitation."
      );
    } finally {
      setAcceptingInvitationId(null);
    }
  }

  async function clearAll() {
    try {
      await clearAllMutation.mutateAsync();
    } catch (err) {
      console.error("Failed to clear notifications", err);
    }
  }

  return (
    <div ref={containerRef} className="relative">
      {/* Trigger */}
      <button
        type="button"
        onClick={() => setIsOpen((p) => !p)}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        aria-label="Open notifications"
        className={`relative flex h-8 w-8 items-center justify-center rounded-lg transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/40 dark:focus-visible:ring-indigo-400/50 ${
          isOpen
            ? "bg-zinc-100 text-zinc-700 dark:bg-white/[0.08] dark:text-zinc-200"
            : "text-zinc-500 hover:bg-zinc-100 hover:text-zinc-700 dark:text-zinc-400 dark:hover:bg-white/[0.06] dark:hover:text-zinc-200"
        }`}
      >
        <BellIcon />
        {unreadCount > 0 && (
          <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-500 px-1 text-[9px] font-bold text-white">
            {unreadCount}
          </span>
        )}
      </button>

      {/* Mobile scrim */}
      <div
        onClick={() => setIsOpen(false)}
        aria-hidden="true"
        className={`fixed inset-0 z-[55] bg-zinc-900/30 backdrop-blur-[2px] transition-opacity duration-150 sm:hidden ${
          isOpen ? "pointer-events-auto opacity-100" : "pointer-events-none opacity-0"
        }`}
      />

      {/* Panel — desktop dropdown / mobile bottom sheet */}
      <div
        role="menu"
        aria-label="Notifications"
        className={`fixed inset-x-0 bottom-0 z-[60] w-full origin-bottom overflow-hidden rounded-t-2xl border-t border-zinc-200/70 bg-white/95 shadow-[0_-8px_30px_-8px_rgba(24,24,27,0.12)] backdrop-blur-xl transition-all duration-150 ease-out dark:border-white/[0.06] dark:bg-[#111218]/95 dark:shadow-[0_-20px_50px_-12px_rgba(0,0,0,0.55)] sm:absolute sm:inset-x-auto sm:bottom-auto sm:right-0 sm:top-[calc(100%+10px)] sm:w-[360px] sm:origin-top-right sm:rounded-2xl sm:border sm:shadow-[0_8px_30px_-8px_rgba(24,24,27,0.12)] dark:sm:shadow-[0_20px_50px_-12px_rgba(0,0,0,0.55)] ${
          isOpen
            ? "pointer-events-auto translate-y-0 scale-100 opacity-100"
            : "pointer-events-none translate-y-2 scale-[0.98] opacity-0 sm:translate-y-0"
        }`}
      >
        {/* Top hairline */}
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.06] to-transparent dark:via-white/[0.1]" />

        {/* Header */}
        <div className="flex items-center justify-between px-4 py-3.5">
          <div className="flex items-center gap-2">
            <span className="text-[14px] font-semibold text-zinc-900 dark:text-zinc-100">
              Notifications
            </span>
            {unreadCount > 0 && (
              <span className="flex h-5 min-w-[20px] items-center justify-center rounded-full bg-indigo-50 px-1.5 text-[11px] font-bold text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-400">
                {unreadCount}
              </span>
            )}
          </div>
          {unreadCount > 0 && (
            <button
              type="button"
              onClick={markAllRead}
              className="text-[12px] font-medium text-indigo-600 transition-colors hover:text-indigo-700 dark:text-indigo-400 dark:hover:text-indigo-300"
            >
              Mark all read
            </button>
          )}
        </div>

        <div className="h-px bg-zinc-100 dark:bg-white/[0.05]" />

        {/* Notification rows */}
        <div className="max-h-[420px] overflow-y-auto sm:max-h-[360px]">
          {actionError && (
            <p role="alert" className="px-4 py-2 text-[12px] text-red-600 dark:text-red-400">
              {actionError}
            </p>
          )}
          {isLoading ? (
            <div className="px-4 py-8 text-center text-[13px] text-zinc-400 dark:text-zinc-500">
              Loading notifications…
            </div>
          ) : items.length === 0 ? (
            <div className="px-4 py-8 text-center text-[13px] text-zinc-400 dark:text-zinc-500">
              You're all caught up.
            </div>
          ) : (
            items.map((notif, idx) => {
              const cfg = NOTIF_TYPE_CONFIG[notif.type] || NOTIF_TYPE_CONFIG.mention;
              return (
                <div
                  key={notif.id}
                  className={`${
                    idx < items.length - 1 ? "border-b border-zinc-100 dark:border-white/[0.04]" : ""
                  }`}
                >
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => markOneRead(notif.id)}
                    className="group flex w-full items-start gap-3 px-4 py-3.5 text-left transition-colors hover:bg-zinc-50/80 dark:hover:bg-white/[0.03]"
                  >
                  {/* Avatar + type badge */}
                  <div className="relative mt-0.5 shrink-0">
                    {notif.avatar ? (
                      notif.avatar.imageUrl ? (
                        <img
                          src={notif.avatar.imageUrl}
                          alt=""
                          className="h-8 w-8 rounded-full object-cover"
                        />
                      ) : (
                        <div className={`flex h-8 w-8 items-center justify-center rounded-full text-[10px] font-bold text-white ${notif.avatar.color}`}>
                          {notif.avatar.initials}
                        </div>
                      )
                    ) : (
                      <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-500 text-white">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z" />
                        </svg>
                      </div>
                    )}
                    <span className={`absolute -bottom-0.5 -right-0.5 flex h-4 w-4 items-center justify-center rounded-full text-white ${cfg.dot}`}>
                      {cfg.icon}
                    </span>
                  </div>

                  {/* Text */}
                  <div className="min-w-0 flex-1">
                    <p className={`text-[13px] leading-snug ${
                      notif.unread
                        ? "font-semibold text-zinc-900 dark:text-zinc-100"
                        : "font-medium text-zinc-600 dark:text-zinc-400"
                    }`}>
                      {notif.title}
                    </p>
                    <p className="mt-0.5 line-clamp-2 text-[11.5px] leading-relaxed text-zinc-500 dark:text-zinc-500">
                      {notif.body}
                    </p>
                    <p className="mt-1 text-[11px] text-zinc-400 dark:text-zinc-600">
                      {notif.time}
                    </p>
                  </div>

                  {/* Unread indicator */}
                  <div className="mt-2 shrink-0">
                    {notif.unread
                      ? <span className="block h-2 w-2 rounded-full bg-indigo-500" />
                      : <span className="block h-2 w-2" />
                    }
                  </div>
                  </button>
                  {notif.canAcceptWorkspaceInvitation && (
                    <button
                      type="button"
                      disabled={acceptingInvitationId === notif.id}
                      onClick={() => acceptInvitation(notif)}
                      className="ml-[3.25rem] mb-3 rounded-lg bg-indigo-600 px-3 py-1.5 text-[11px] font-semibold text-white transition-colors hover:bg-indigo-700 disabled:cursor-wait disabled:opacity-60"
                    >
                      {acceptingInvitationId === notif.id ? "Accepting..." : "Accept invitation"}
                    </button>
                  )}
                </div>
              );
            })
          )}
        </div>

        <div className="h-px bg-zinc-100 dark:bg-white/[0.05]" />

        {/* Footer */}
        <div className="flex items-center gap-2 px-4 py-3">
          <Link
            to="/notifications"
            onClick={() => setIsOpen(false)}
            className="flex-1 rounded-xl border border-zinc-200/70 py-2 text-center text-[12.5px] font-medium text-zinc-600 transition-colors hover:border-zinc-300 hover:bg-zinc-50 hover:text-zinc-800 dark:border-white/[0.06] dark:text-zinc-400 dark:hover:border-white/[0.1] dark:hover:bg-white/[0.03] dark:hover:text-zinc-200"
          >
            View all notifications
          </Link>
          {items.length > 0 && (
            <button
              type="button"
              onClick={clearAll}
              className="shrink-0 rounded-xl border border-zinc-200/70 px-3 py-2 text-[12.5px] font-medium text-zinc-500 transition-colors hover:border-red-300 hover:bg-red-50 hover:text-red-700 dark:border-white/[0.06] dark:text-zinc-400 dark:hover:border-red-500/30 dark:hover:bg-red-500/10 dark:hover:text-red-400"
            >
              Clear all
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

/* =====================================================================
   ICONS  — all icons used inside Navbar, ProfileMenu, NotificationMenu
====================================================================== */

function CollabrixMark() {
  return (
    <svg width="24" height="24" viewBox="0 0 26 26" fill="none">
      <circle cx="10" cy="13" r="7" className="fill-indigo-500/80 dark:fill-indigo-400/80" />
      <circle cx="17" cy="10" r="7" className="fill-violet-400/65 dark:fill-violet-300/65" />
    </svg>
  );
}

function SearchIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-zinc-400 dark:text-zinc-500">
      <circle cx="11" cy="11" r="8" />
      <line x1="21" y1="21" x2="16.65" y2="16.65" />
    </svg>
  );
}

function SparkleIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z" />
    </svg>
  );
}

function BellIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
      <path d="M13.73 21a2 2 0 0 1-3.46 0" />
    </svg>
  );
}

function SettingsIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z" />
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

function LogOutIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
      <polyline points="16 17 21 12 16 7" />
      <line x1="21" y1="12" x2="9" y2="12" />
    </svg>
  );
}
