import { useEffect, useMemo, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import ConfirmDialog from '../../components/ui/ConfirmDialog';
import { getSharedRealtimeClient } from '../../api/chatSocket';
import { searchConversationMessages } from '../../api/communication.api';
import { membersWS } from '../../api/workspace.api';
import useAuthStore from '../../store/authStore';
import useChatStore from '../../store/chatStore';
import { extractApiError } from '../../utils/apiError';
import { getMediaUrl } from '../../utils/media';
import { Skeleton } from '../../components/ui/Skeleton';

/* ======================================================================
   Chats.jsx
   Shared chat screen reused across:
     - Global route:    /chats
     - Workspace route: /workspaces/:workspaceId/chat
     - Project route:   /projects/:projectId/chats

   Wired to REST via useChatStore and backend/api/v1/communications/.
   WebSockets and Phase 7 chat enhancements are integrated here.
====================================================================== */

const EDIT_WINDOW_MS = 15 * 60 * 1000;
const MAX_ATTACHMENTS = 5;
const MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024;
const REACTION_OPTIONS = ['👍', '❤️', '😂', '👀', '🔥', '🎉', '🚀', '✅'];

function formatFileSize(bytes = 0) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

const TYPE_CONFIG = {
  GENERAL: {
    label: 'Workspace',
    bg: 'bg-indigo-50 dark:bg-indigo-500/10',
    text: 'text-indigo-700 dark:text-indigo-400',
    icon: <BuildingIcon />,
  },
  PROJECT: {
    label: 'Project',
    bg: 'bg-violet-50 dark:bg-violet-500/10',
    text: 'text-violet-700 dark:text-violet-400',
    icon: <FolderIcon />,
  },
  DIRECT: {
    label: 'Direct',
    bg: 'bg-sky-50 dark:bg-sky-500/10',
    text: 'text-sky-700 dark:text-sky-400',
    icon: <DirectIcon />,
  },
};

const FILTERS = [
  { key: 'ALL', label: 'All' },
  { key: 'GENERAL', label: 'Workspace' },
  { key: 'PROJECT', label: 'Project' },
  { key: 'DIRECT', label: 'Direct' },
];

const AVATAR_COLORS = [
  'bg-indigo-500',
  'bg-violet-500',
  'bg-emerald-500',
  'bg-amber-500',
  'bg-sky-500',
  'bg-rose-500',
  'bg-teal-500',
  'bg-fuchsia-500',
];

function getAvatarColor(seed = '') {
  let hash = 0;
  for (let i = 0; i < seed.length; i += 1) {
    hash = (hash * 31 + seed.charCodeAt(i)) >>> 0;
  }
  return AVATAR_COLORS[hash % AVATAR_COLORS.length];
}

function formatMessageTime(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
}

function formatSidebarTime(iso) {
  if (!iso) return '';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';

  const diffMs = Date.now() - date.getTime();
  const diffMin = Math.floor(diffMs / 60000);
  if (diffMin < 1) return 'Now';
  if (diffMin < 60) return `${diffMin}m`;

  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h`;

  const diffDays = Math.floor(diffHr / 24);
  if (diffDays === 1) return 'Yesterday';
  if (diffDays < 7) return `${diffDays}d`;

  return date.toLocaleDateString([], { month: 'short', day: 'numeric' });
}

function isWithinEditWindow(iso) {
  if (!iso) return false;
  const created = new Date(iso).getTime();
  if (Number.isNaN(created)) return false;
  return Date.now() - created <= EDIT_WINDOW_MS;
}

function getConversationTitle(conversation) {
  if (!conversation) return 'Conversation';
  if (conversation.conversation_type === 'PROJECT') {
    return conversation.project?.name || conversation.name || 'Project Chat';
  }
  if (conversation.conversation_type === 'DIRECT') {
    return conversation.direct_user?.username || conversation.name || 'Direct message';
  }
  return conversation.workspace?.name || conversation.name || 'Workspace Chat';
}

function getMessagePreview(message) {
  if (!message) return 'No messages yet';
  const senderName = message.sender?.username || 'Someone';
  let body = message.content;
  if (message.is_deleted) {
    body = 'This message was deleted.';
  } else if (!body && message.attachments?.length > 0) {
    body =
      message.attachments.length === 1
        ? `Sent ${message.attachments[0].original_name}`
        : `Sent ${message.attachments.length} files`;
  }
  return (
    <>
      <span className="font-medium text-zinc-600 dark:text-zinc-300">{senderName}: </span>
      <span className={message.is_deleted ? 'italic' : undefined}>{body}</span>
    </>
  );
}

function renderMessageContent(content, mentions, currentUserId) {
  if (!content || !Array.isArray(mentions) || mentions.length === 0) {
    return content;
  }

  const mentionByName = new Map(
    mentions.map((item) => [item.username.toLowerCase(), item]),
  );
  const parts = content.split(/(@[A-Za-z0-9_.-]+)/g);

  return parts.map((part, idx) => {
    if (!part.startsWith('@')) return part;
    const mention = mentionByName.get(part.slice(1).toLowerCase());
    if (!mention) return part;

    const isSelf = Boolean(currentUserId && String(mention.id) === String(currentUserId));
    return (
      <span
        key={`${part}-${idx}`}
        className={`rounded px-1 py-px font-medium ${
          isSelf
            ? 'bg-indigo-100 text-indigo-800 dark:bg-indigo-500/25 dark:text-indigo-200'
            : 'bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300'
        }`}
      >
        {part}
      </span>
    );
  });
}

// ─── MAIN COMPONENT ────────────────────────────────────────────────────────

export default function Chats({ workspaceId: propWorkspaceId, projectId: propProjectId } = {}) {
  const params = useParams();
  const scopeWorkspaceId = propWorkspaceId ?? params.workspaceId ?? null;
  const scopeProjectId = propProjectId ?? params.projectId ?? null;
  const scopeKey = `${scopeWorkspaceId || 'all'}:${scopeProjectId || 'all'}`;

  return (
    <ChatsContent
      key={scopeKey}
      scopeWorkspaceId={scopeWorkspaceId}
      scopeProjectId={scopeProjectId}
    />
  );
}

function ChatsContent({ scopeWorkspaceId, scopeProjectId }) {
  const isProjectScope = Boolean(scopeProjectId);
  const isWorkspaceScope = !isProjectScope && Boolean(scopeWorkspaceId);

  const currentUser = useAuthStore((state) => state.user);
  const {
    conversations,
    selectedConversationId,
    messagesByConversation,
    nextCursorByConversation,
    isLoadingConversations,
    isLoadingMessages,
    isLoadingOlderByConversation,
    isSending,
    socketStatus,
    typingByConversation,
    onlineUserIds,
    error,
    clearError,
    setSocketStatus,
    fetchConversations,
    createDirectConversation,
    selectConversation,
    fetchMessages,
    loadOlderMessages,
    sendMessage,
    updateMessage,
    deleteMessage,
    toggleReaction,
    togglePin,
    markRead,
    handleRealtimeEvent,
    refetchActiveState,
  } = useChatStore();

  const [activeFilter, setActiveFilter] = useState('ALL');
  const [sidebarQuery, setSidebarQuery] = useState('');
  const [editingMessageId, setEditingMessageId] = useState(null);
  const [editDraft, setEditDraft] = useState('');
  const [isSavingEdit, setIsSavingEdit] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [localError, setLocalError] = useState(null);
  const [isDirectDialogOpen, setIsDirectDialogOpen] = useState(false);
  const [isCreatingDirect, setIsCreatingDirect] = useState(false);
  const [directDialogError, setDirectDialogError] = useState(null);
  const socketClientRef = useRef(null);

  // Conversations visible within the current route scope.
  const scopedConversations = useMemo(() => {
    if (isProjectScope) {
      return conversations.filter((conv) => conv.project?.id === scopeProjectId);
    }
    if (isWorkspaceScope) {
      return conversations.filter((conv) => conv.workspace?.id === scopeWorkspaceId);
    }
    return conversations;
  }, [conversations, isProjectScope, isWorkspaceScope, scopeProjectId, scopeWorkspaceId]);

  const availableWorkspaces = useMemo(() => {
    const workspaceById = new Map();
    conversations.forEach((conversation) => {
      const workspace = conversation.workspace;
      if (workspace?.id) workspaceById.set(workspace.id, workspace);
    });
    return [...workspaceById.values()].sort((a, b) =>
      a.name.localeCompare(b.name),
    );
  }, [conversations]);

  // Filtered list shown in the sidebar.
  const filteredConversations = useMemo(() => {
    const byType =
      isProjectScope || activeFilter === 'ALL'
        ? scopedConversations
        : scopedConversations.filter((conv) => conv.conversation_type === activeFilter);
    const trimmed = sidebarQuery.trim().toLowerCase();
    if (!trimmed) return byType;
    return byType.filter((conv) => {
      const title = getConversationTitle(conv).toLowerCase();
      const wsName = (conv.workspace?.name || '').toLowerCase();
      const latest = (conv.latest_message?.content || '').toLowerCase();
      return title.includes(trimmed) || wsName.includes(trimmed) || latest.includes(trimmed);
    });
  }, [scopedConversations, isProjectScope, activeFilter, sidebarQuery]);

  const activeConversation = useMemo(
    () => scopedConversations.find((conv) => conv.id === selectedConversationId) || null,
    [scopedConversations, selectedConversationId],
  );

  // Load conversation list on mount.
  useEffect(() => {
    fetchConversations().catch(() => {});
  }, [fetchConversations]);

  // Subscribe to shared user-scoped WebSocket for real-time chat + reconnect fallback.
  useEffect(() => {
    if (!currentUser?.id) return undefined;

    const client = getSharedRealtimeClient();
    const release = client.acquire();
    socketClientRef.current = client;

    const unsubscribe = client.subscribe({
      onStatusChange: (status) => setSocketStatus(status),
      onEvent: (event) => {
        if (event?.type === 'error') {
          setLocalError(extractApiError(event, 'Real-time action failed.'));
          return;
        }
        const { shouldMarkRead } = handleRealtimeEvent(event, currentUser.id);
        if (shouldMarkRead && event.conversation_id) {
          markRead(event.conversation_id).catch(() => {});
        }
      },
      onReconnect: () => {
        refetchActiveState().catch(() => {});
      },
    });

    return () => {
      unsubscribe();
      release();
      socketClientRef.current = null;
      setSocketStatus('idle');
    };
  }, [currentUser?.id, handleRealtimeEvent, markRead, refetchActiveState, setSocketStatus]);

  // Auto-select appropriate conversation for scoped routes, or clear invalid selection.
  useEffect(() => {
    if (isLoadingConversations) return;

    const currentIsInScope = scopedConversations.some(
      (conv) => conv.id === selectedConversationId,
    );

    if (isProjectScope) {
      const target = scopedConversations[0];
      if (target && target.id !== selectedConversationId) {
        selectConversation(target.id);
      } else if (!target && selectedConversationId !== null) {
        selectConversation(null);
      }
      return;
    }

    if (isWorkspaceScope && !currentIsInScope) {
      const general = scopedConversations.find(
        (conv) => conv.conversation_type === 'GENERAL',
      );
      const fallback = general || scopedConversations[0] || null;
      selectConversation(fallback ? fallback.id : null);
      return;
    }

    if (!isWorkspaceScope && !isProjectScope && selectedConversationId && !currentIsInScope) {
      selectConversation(null);
    }
  }, [
    isLoadingConversations,
    isProjectScope,
    isWorkspaceScope,
    scopedConversations,
    selectedConversationId,
    selectConversation,
  ]);

  // Fetch messages and mark read whenever the active conversation changes.
  useEffect(() => {
    if (!activeConversation) return;

    fetchMessages(activeConversation.id).catch(() => {});

    if (activeConversation.unread_count > 0) {
      markRead(activeConversation.id).catch(() => {});
    }
  }, [activeConversation?.id, fetchMessages, markRead]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleSelectConversation = (conversationId) => {
    if (conversationId === selectedConversationId) return;
    setEditingMessageId(null);
    setEditDraft('');
    setLocalError(null);
    clearError();
    selectConversation(conversationId);
  };

  const handleCreateDirectMessage = async (workspaceId, recipientId) => {
    setIsCreatingDirect(true);
    setDirectDialogError(null);
    try {
      const conversation = await createDirectConversation(workspaceId, recipientId);
      setActiveFilter('DIRECT');
      setSidebarQuery('');
      setIsDirectDialogOpen(false);
      selectConversation(conversation.id);
    } catch (error) {
      setDirectDialogError(extractApiError(error));
    } finally {
      setIsCreatingDirect(false);
    }
  };

  const handleSend = async (content, files = []) => {
    if (!activeConversation) return false;
    setLocalError(null);
    clearError();
    try {
      await sendMessage(activeConversation.id, content, files);
      return true;
    } catch (err) {
      setLocalError(extractApiError(err, 'Failed to send message.'));
      return false;
    }
  };

  const handleStartEdit = (message) => {
    setLocalError(null);
    clearError();
    setEditingMessageId(message.id);
    setEditDraft(message.content || '');
  };

  const handleCancelEdit = () => {
    setEditingMessageId(null);
    setEditDraft('');
  };

  const handleSaveEdit = async (messageId) => {
    if (!activeConversation) return;
    const trimmed = editDraft.trim();
    if (!trimmed) return;

    setIsSavingEdit(true);
    setLocalError(null);
    clearError();
    try {
      await updateMessage(activeConversation.id, messageId, trimmed);
      setEditingMessageId(null);
      setEditDraft('');
    } catch (err) {
      setLocalError(extractApiError(err, 'Failed to update message.'));
    } finally {
      setIsSavingEdit(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!activeConversation || !deleteTarget) return;
    setIsDeleting(true);
    setLocalError(null);
    clearError();
    try {
      await deleteMessage(activeConversation.id, deleteTarget.id);
      if (editingMessageId === deleteTarget.id) {
        setEditingMessageId(null);
        setEditDraft('');
      }
      setDeleteTarget(null);
    } catch (err) {
      setLocalError(extractApiError(err, 'Failed to delete message.'));
      setDeleteTarget(null);
    } finally {
      setIsDeleting(false);
    }
  };

  const handleToggleReaction = async (messageId, reaction) => {
    if (!activeConversation) return;
    setLocalError(null);
    clearError();
    try {
      await toggleReaction(activeConversation.id, messageId, reaction);
    } catch (err) {
      setLocalError(extractApiError(err, 'Failed to update reaction.'));
    }
  };

  const handleTogglePin = async (messageId) => {
    if (!activeConversation) return;
    setLocalError(null);
    clearError();
    try {
      await togglePin(activeConversation.id, messageId);
    } catch (err) {
      setLocalError(extractApiError(err, 'Failed to update pin status.'));
    }
  };

  const handleLoadOlder = async () => {
    if (!activeConversation) return;
    setLocalError(null);
    try {
      await loadOlderMessages(activeConversation.id);
    } catch (err) {
      setLocalError(extractApiError(err, 'Failed to load older messages.'));
    }
  };

  const bannerError =
    localError || (error ? extractApiError(error, 'Something went wrong.') : null);

  const dismissError = () => {
    setLocalError(null);
    clearError();
  };

  const activeMessages = activeConversation
    ? messagesByConversation[activeConversation.id] || []
    : [];
  const hasOlderMessages = Boolean(
    activeConversation && nextCursorByConversation[activeConversation.id],
  );
  const isLoadingOlder = Boolean(
    activeConversation && isLoadingOlderByConversation[activeConversation.id],
  );

  const sidebarClasses = `w-full shrink-0 flex-col border-r border-zinc-200/70 dark:border-white/[0.06] md:flex md:w-80 ${
    activeConversation ? 'hidden md:flex' : 'flex'
  }`;
  const chatClasses = `flex-1 min-w-0 flex-col ${
    isProjectScope || activeConversation ? 'flex' : 'hidden md:flex'
  }`;

  const sidebarSubtitle = isWorkspaceScope
    ? 'Conversations in this workspace.'
    : 'Collaborate across all workspaces and projects.';

  return (
    <div
      className="flex overflow-hidden bg-[#F5F5F4] dark:bg-[#0B0C10]"
      style={{ height: isProjectScope || isWorkspaceScope ? 'calc(100vh - 8rem)' : 'calc(100vh - 3.5rem)' }}
    >
      {!isProjectScope && (
        <div className={sidebarClasses}>
          <ConversationSidebar
            subtitle={sidebarSubtitle}
            conversations={filteredConversations}
            activeId={activeConversation?.id}
            activeFilter={activeFilter}
            onFilterChange={setActiveFilter}
            searchQuery={sidebarQuery}
            onSearchChange={setSidebarQuery}
            onSelect={handleSelectConversation}
            onNewDirectMessage={() => {
              setDirectDialogError(null);
              setIsDirectDialogOpen(true);
            }}
            isLoading={isLoadingConversations}
            showWorkspaceContext={!isWorkspaceScope}
          />
        </div>
      )}

      <div className={chatClasses}>
        {bannerError && (
          <ErrorBanner message={bannerError} onDismiss={dismissError} />
        )}

        {activeConversation ? (
          <ChatWindow
            conversation={activeConversation}
            messages={activeMessages}
            currentUserId={currentUser?.id}
            isLoading={isLoadingMessages}
            isLoadingOlder={isLoadingOlder}
            hasOlderMessages={hasOlderMessages}
            isSending={isSending}
            socketStatus={socketStatus}
            typingUsers={typingByConversation[activeConversation.id] || []}
            onlineUserIds={onlineUserIds}
            onTypingChange={(isTyping) => {
              socketClientRef.current?.send({
                type: isTyping ? 'typing.start' : 'typing.stop',
                conversation_id: activeConversation.id,
              });
            }}
            showBackButton={!isProjectScope}
            onBack={() => {
              setEditingMessageId(null);
              setEditDraft('');
              setLocalError(null);
              selectConversation(null);
            }}
            onLoadOlder={handleLoadOlder}
            onSend={handleSend}
            onValidationError={setLocalError}
            editingMessageId={editingMessageId}
            editDraft={editDraft}
            isSavingEdit={isSavingEdit}
            onEditDraftChange={setEditDraft}
            onStartEdit={handleStartEdit}
            onCancelEdit={handleCancelEdit}
            onSaveEdit={handleSaveEdit}
            onRequestDelete={(message) => setDeleteTarget(message)}
            onToggleReaction={handleToggleReaction}
            onTogglePin={handleTogglePin}
          />
        ) : isLoadingConversations ? (
          <LoadingState label="Loading conversations..." />
        ) : (
          <NoConversationSelected
            isScopedEmpty={scopedConversations.length === 0}
          />
        )}
      </div>

      {isDirectDialogOpen && (
        <NewDirectMessageDialog
          workspaces={availableWorkspaces}
          defaultWorkspaceId={isWorkspaceScope ? scopeWorkspaceId : null}
          currentUserId={currentUser?.id}
          isSubmitting={isCreatingDirect}
          error={directDialogError}
          onSubmit={handleCreateDirectMessage}
          onClose={() => {
            if (!isCreatingDirect) setIsDirectDialogOpen(false);
          }}
        />
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete message?"
        message="This message will be replaced with a deletion placeholder for everyone in the conversation."
        confirmLabel="Delete"
        variant="danger"
        isLoading={isDeleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => {
          if (!isDeleting) setDeleteTarget(null);
        }}
      />
    </div>
  );
}

// ─── LEFT PANEL: CONVERSATION SIDEBAR ───────────────────────────────────────

function ConversationSidebar({
  subtitle,
  conversations,
  activeId,
  activeFilter,
  onFilterChange,
  searchQuery,
  onSearchChange,
  onSelect,
  onNewDirectMessage,
  isLoading,
  showWorkspaceContext,
}) {
  return (
    <div className="flex h-full flex-col bg-white/50 backdrop-blur-sm dark:bg-[#111218]/50">
      {/* Header */}
      <div className="shrink-0 border-b border-zinc-200/70 px-4 py-4 dark:border-white/[0.06]">
        <div className="flex items-center justify-between gap-2">
          <h1 className="text-[17px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-50">
            Chats
          </h1>
          <button
            type="button"
            onClick={onNewDirectMessage}
            aria-label="Start direct message"
            title="Start direct message"
            className="flex h-8 items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-2.5 text-[11px] font-medium text-zinc-600 transition-colors hover:bg-zinc-50 dark:border-white/[0.08] dark:bg-white/[0.04] dark:text-zinc-300 dark:hover:bg-white/[0.08]"
          >
            <PlusIcon />
            New message
          </button>
        </div>
        <p className="mt-0.5 text-[12px] text-zinc-500 dark:text-zinc-400">
          {subtitle}
        </p>

        {/* Search */}
        <div className="relative mt-3">
          <div className="pointer-events-none absolute inset-y-0 left-0 flex items-center pl-3">
            <SearchIcon />
          </div>
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search conversations..."
            aria-label="Search conversations"
            className="h-9 w-full rounded-xl border border-zinc-200 bg-zinc-100/60 pl-9 pr-3 text-[13px] text-zinc-900 placeholder:text-zinc-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-white/[0.07] dark:bg-white/[0.04] dark:text-zinc-100 dark:placeholder:text-zinc-500"
          />
        </div>

        {/* Filter chips */}
        <div className="mt-3 flex items-center gap-1.5">
          {FILTERS.map((filter) => {
            const isSelected = activeFilter === filter.key;
            return (
              <button
                key={filter.key}
                type="button"
                onClick={() => onFilterChange(filter.key)}
                className={`rounded-full px-3 py-1 text-[12px] font-medium transition-colors ${
                  isSelected
                    ? 'bg-indigo-50 text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-400'
                    : 'text-zinc-500 hover:bg-zinc-100/80 hover:text-zinc-700 dark:text-zinc-400 dark:hover:bg-white/[0.05] dark:hover:text-zinc-200'
                }`}
              >
                {filter.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Conversation list */}
      <div className="flex-1 overflow-y-auto p-2 [-ms-overflow-style:none] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        {isLoading && conversations.length === 0 ? (
          <div className="space-y-2 p-1">
            {[0, 1, 2, 3].map((i) => (
              <div
                key={i}
                className="flex items-start gap-2.5 rounded-xl px-2.5 py-2.5"
              >
                <div className="h-9 w-9 shrink-0 animate-pulse rounded-xl bg-zinc-200/70 dark:bg-white/[0.06]" />
                <div className="flex-1 space-y-2 pt-0.5">
                  <div className="h-3.5 w-2/3 animate-pulse rounded bg-zinc-200/70 dark:bg-white/[0.06]" />
                  <div className="h-3 w-full animate-pulse rounded bg-zinc-200/60 dark:bg-white/[0.04]" />
                </div>
              </div>
            ))}
          </div>
        ) : conversations.length === 0 ? (
          <div className="px-4 py-10 text-center">
            <p className="text-[13px] font-medium text-zinc-600 dark:text-zinc-300">
              No conversations found
            </p>
            <p className="mt-1 text-[12px] text-zinc-400 dark:text-zinc-500">
              Try a different filter or join a workspace/project.
            </p>
          </div>
        ) : (
          conversations.map((conv) => (
            <ConversationListItem
              key={conv.id}
              conversation={conv}
              isActive={conv.id === activeId}
              onClick={() => onSelect(conv.id)}
              showWorkspaceContext={showWorkspaceContext}
            />
          ))
        )}
      </div>
    </div>
  );
}

function NewDirectMessageDialog({
  workspaces,
  defaultWorkspaceId,
  currentUserId,
  isSubmitting,
  error,
  onSubmit,
  onClose,
}) {
  const [selectedWorkspaceId, setSelectedWorkspaceId] = useState(
    defaultWorkspaceId || workspaces[0]?.id || '',
  );
  const [members, setMembers] = useState([]);
  const [memberQuery, setMemberQuery] = useState('');
  const [isLoadingMembers, setIsLoadingMembers] = useState(
    Boolean(defaultWorkspaceId || workspaces[0]?.id),
  );
  const [membersError, setMembersError] = useState(null);

  useEffect(() => {
    if (!selectedWorkspaceId) return undefined;

    let active = true;
    membersWS(selectedWorkspaceId)
      .then((response) => {
        if (active) setMembers(response.data?.members || []);
      })
      .catch((requestError) => {
        if (active) setMembersError(extractApiError(requestError));
      })
      .finally(() => {
        if (active) setIsLoadingMembers(false);
      });

    return () => {
      active = false;
    };
  }, [selectedWorkspaceId]);

  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key === 'Escape' && !isSubmitting) onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isSubmitting, onClose]);

  const filteredMembers = members.filter((member) => {
    if (String(member.user_id) === String(currentUserId)) return false;
    return member.username.toLowerCase().includes(memberQuery.trim().toLowerCase());
  });
  const noWorkspaces = !defaultWorkspaceId && workspaces.length === 0;
  const showWorkspaceSelect = !defaultWorkspaceId && workspaces.length > 1;
  const fixedWorkspaceName = defaultWorkspaceId
    ? workspaces.find((workspace) => workspace.id === defaultWorkspaceId)?.name
    : workspaces.length === 1
      ? workspaces[0].name
      : null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !isSubmitting) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="direct-message-title"
        className="w-full max-w-md rounded-2xl border border-zinc-200 bg-white p-5 shadow-2xl dark:border-white/[0.08] dark:bg-[#171820]"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="direct-message-title"
              className="text-[16px] font-semibold text-zinc-900 dark:text-zinc-100"
            >
              New direct message
            </h2>
            <p className="mt-1 text-[12px] text-zinc-500 dark:text-zinc-400">
              Choose a workspace member to start a private conversation.
            </p>
          </div>
          <button
            type="button"
            aria-label="Close"
            disabled={isSubmitting}
            onClick={onClose}
            className="rounded-lg px-2 py-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 disabled:opacity-50 dark:hover:bg-white/[0.06] dark:hover:text-zinc-200"
          >
            ×
          </button>
        </div>

        {showWorkspaceSelect && (
          <label className="mt-4 block">
            <span className="mb-1.5 block text-[11px] font-medium text-zinc-500 dark:text-zinc-400">
              Workspace
            </span>
            <select
              value={selectedWorkspaceId}
              onChange={(event) => {
                setSelectedWorkspaceId(event.target.value);
                setMembers([]);
                setMembersError(null);
                setIsLoadingMembers(true);
              }}
              className="h-10 w-full rounded-xl border border-zinc-200 bg-white px-3 text-[13px] text-zinc-800 outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-white/[0.08] dark:bg-white/[0.04] dark:text-zinc-100"
            >
              {workspaces.map((workspace) => (
                <option key={workspace.id} value={workspace.id}>
                  {workspace.name}
                </option>
              ))}
            </select>
          </label>
        )}
        {fixedWorkspaceName && !showWorkspaceSelect && (
          <p className="mt-4 text-[11px] font-medium text-zinc-500 dark:text-zinc-400">
            Workspace: {fixedWorkspaceName}
          </p>
        )}

        {!noWorkspaces && (
          <div className="mt-4">
            <input
              type="search"
              value={memberQuery}
              onChange={(event) => setMemberQuery(event.target.value)}
              placeholder="Find a workspace member..."
              aria-label="Find a workspace member"
              className="h-10 w-full rounded-xl border border-zinc-200 bg-zinc-50 px-3 text-[13px] text-zinc-900 placeholder:text-zinc-400 outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-white/[0.08] dark:bg-white/[0.04] dark:text-zinc-100 dark:placeholder:text-zinc-500"
            />
            <div className="mt-2 max-h-64 overflow-y-auto">
              {isLoadingMembers ? (
                <p className="px-3 py-6 text-center text-[12px] text-zinc-500">
                  Loading workspace members...
                </p>
              ) : membersError ? (
                <p role="alert" className="px-3 py-6 text-center text-[12px] text-red-600 dark:text-red-400">
                  {membersError}
                </p>
              ) : filteredMembers.length === 0 ? (
                <p className="px-3 py-6 text-center text-[12px] text-zinc-500">
                  No other workspace members found.
                </p>
              ) : (
                filteredMembers.map((member) => (
                  <button
                    key={member.user_id}
                    type="button"
                    disabled={isSubmitting}
                    onClick={() => onSubmit(selectedWorkspaceId, member.user_id)}
                    className="flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-left transition-colors hover:bg-zinc-100 disabled:opacity-50 dark:hover:bg-white/[0.06]"
                  >
                    {member.avatar ? (
                      <img
                        src={getMediaUrl(member.avatar)}
                        alt=""
                        className="h-9 w-9 rounded-full object-cover"
                      />
                    ) : (
                      <span className={`flex h-9 w-9 items-center justify-center rounded-full text-[11px] font-semibold text-white ${getAvatarColor(member.username)}`}>
                        {member.initials || member.username.slice(0, 2).toUpperCase()}
                      </span>
                    )}
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-[13px] font-medium text-zinc-800 dark:text-zinc-100">
                        {member.username}
                      </span>
                      <span className="block text-[11px] text-zinc-500 dark:text-zinc-400">
                        {member.role}
                      </span>
                    </span>
                    <DirectIcon />
                  </button>
                ))
              )}
            </div>
          </div>
        )}

        {noWorkspaces && (
          <p className="mt-5 rounded-xl bg-zinc-50 px-4 py-6 text-center text-[12px] text-zinc-500 dark:bg-white/[0.04] dark:text-zinc-400">
            Join a workspace before starting a direct message.
          </p>
        )}

        {error && (
          <p role="alert" className="mt-3 text-[12px] text-red-600 dark:text-red-400">
            {error}
          </p>
        )}
      </div>
    </div>
  );
}

function ConversationListItem({
  conversation,
  isActive,
  onClick,
  showWorkspaceContext,
}) {
  const type = TYPE_CONFIG[conversation.conversation_type] || TYPE_CONFIG.GENERAL;
  const title = getConversationTitle(conversation);
  const timestamp = formatSidebarTime(
    conversation.latest_message?.created_at || conversation.updated_at || conversation.created_at,
  );
  const showParentWorkspace =
    showWorkspaceContext &&
    ['PROJECT', 'DIRECT'].includes(conversation.conversation_type) &&
    conversation.workspace?.name;

  return (
    <button
      type="button"
      onClick={onClick}
      className={`mb-0.5 flex w-full cursor-pointer items-start gap-2.5 rounded-xl px-2.5 py-2.5 text-left transition-colors ${
        isActive
          ? 'bg-indigo-50 dark:bg-indigo-500/[0.08]'
          : 'hover:bg-zinc-100/80 dark:hover:bg-white/[0.04]'
      }`}
    >
      <span
        className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${type.bg} ${type.text}`}
      >
        {type.icon}
      </span>

      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-2">
          <span
            className={`truncate text-[13px] font-medium ${
              isActive
                ? 'text-indigo-700 dark:text-indigo-300'
                : 'text-zinc-800 dark:text-zinc-200'
            }`}
          >
            {title}
          </span>
          {timestamp && (
            <span className="shrink-0 text-[11px] text-zinc-400 dark:text-zinc-500">
              {timestamp}
            </span>
          )}
        </div>

        <div className="mt-0.5 flex items-center gap-1.5">
          <span
            className={`inline-block shrink-0 rounded-full px-1.5 py-px text-[10px] font-medium ${type.bg} ${type.text}`}
          >
            {type.label}
          </span>
          {showParentWorkspace && (
            <span className="truncate text-[10.5px] text-zinc-400 dark:text-zinc-500">
              {conversation.workspace.name}
            </span>
          )}
        </div>

        <div className="mt-1 flex items-center justify-between gap-2">
          <p className="truncate text-[12px] text-zinc-500 dark:text-zinc-400">
            {getMessagePreview(conversation.latest_message)}
          </p>
          {conversation.unread_count > 0 && (
            <span className="flex h-4.5 min-w-[18px] shrink-0 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white">
              {conversation.unread_count > 99 ? '99+' : conversation.unread_count}
            </span>
          )}
        </div>
      </div>
    </button>
  );
}

// ─── RIGHT PANEL: CHAT WINDOW ────────────────────────────────────────────────

function ChatWindow({
  conversation,
  messages,
  currentUserId,
  isLoading,
  isLoadingOlder,
  hasOlderMessages,
  isSending,
  socketStatus,
  typingUsers = [],
  onlineUserIds = {},
  onTypingChange,
  showBackButton,
  onBack,
  onLoadOlder,
  onSend,
  onValidationError,
  editingMessageId,
  editDraft,
  isSavingEdit,
  onEditDraftChange,
  onStartEdit,
  onCancelEdit,
  onSaveEdit,
  onRequestDelete,
  onToggleReaction,
  onTogglePin,
}) {
  const type = TYPE_CONFIG[conversation.conversation_type] || TYPE_CONFIG.GENERAL;
  const scrollContainerRef = useRef(null);
  const bottomAnchorRef = useRef(null);
  const lastConversationRef = useRef(null);
  const lastMessageIdRef = useRef(null);
  const [showAllPins, setShowAllPins] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState(null);
  const [isSearching, setIsSearching] = useState(false);

  const handleToggleSearch = () => {
    setSearchOpen((open) => {
      if (open) {
        setSearchQuery('');
        setSearchResults(null);
      }
      return !open;
    });
  };

  const handleMessageSearch = async (e) => {
    e.preventDefault();
    const trimmed = searchQuery.trim();
    if (!trimmed) {
      setSearchResults(null);
      return;
    }
    setIsSearching(true);
    try {
      const response = await searchConversationMessages(conversation.id, trimmed);
      setSearchResults(Array.isArray(response.data) ? response.data : []);
    } catch (err) {
      onValidationError?.(extractApiError(err, 'Failed to search messages.'));
    } finally {
      setIsSearching(false);
    }
  };

  const pinnedMessages = useMemo(
    () =>
      messages
        .filter((msg) => msg.is_pinned && !msg.is_deleted)
        .sort(
          (a, b) =>
            new Date(b.pinned_at || b.created_at).getTime() -
            new Date(a.pinned_at || a.created_at).getTime(),
        ),
    [messages],
  );

  useEffect(() => {
    if (isLoading) return;

    const latestId = messages.length > 0 ? messages[messages.length - 1].id : null;
    const switchedConversation = lastConversationRef.current !== conversation.id;
    const appendedNewMessage =
      !switchedConversation && latestId && latestId !== lastMessageIdRef.current;

    if (switchedConversation || appendedNewMessage) {
      bottomAnchorRef.current?.scrollIntoView({
        behavior: switchedConversation ? 'auto' : 'smooth',
      });
    }

    lastConversationRef.current = conversation.id;
    lastMessageIdRef.current = latestId;
  }, [conversation.id, isLoading, messages]);

  return (
    <div className="flex h-full flex-col">
      <ChatHeader
        conversation={conversation}
        type={type}
        socketStatus={socketStatus}
        showBackButton={showBackButton}
        onBack={onBack}
        searchOpen={searchOpen}
        onToggleSearch={handleToggleSearch}
      />

      {searchOpen && (
        <div className="shrink-0 border-b border-zinc-200/70 bg-white/90 px-4 py-2.5 dark:border-white/[0.06] dark:bg-[#111218]/90 sm:px-6">
          <form onSubmit={handleMessageSearch} className="flex items-center gap-2">
            <input
              type="text"
              autoFocus
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search messages in this conversation..."
              aria-label="Search messages in this conversation"
              className="h-8 flex-1 rounded-lg border border-zinc-200 bg-zinc-100/60 px-3 text-[12.5px] text-zinc-900 placeholder:text-zinc-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-white/[0.08] dark:bg-white/[0.05] dark:text-zinc-100 dark:placeholder:text-zinc-500"
            />
            <button
              type="submit"
              disabled={isSearching || !searchQuery.trim()}
              className="rounded-lg bg-indigo-600 px-3 py-1.5 text-[12px] font-medium text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isSearching ? 'Searching…' : 'Search'}
            </button>
          </form>
          {searchResults !== null && (
            <div className="mt-2 max-h-48 space-y-1.5 overflow-y-auto border-t border-zinc-200/60 pt-2 dark:border-white/[0.06]">
              {searchResults.length === 0 ? (
                <p className="text-[12px] text-zinc-400 dark:text-zinc-500">
                  No matching messages found.
                </p>
              ) : (
                searchResults.map((msg) => (
                  <div
                    key={msg.id}
                    className="rounded-lg bg-zinc-50 px-2.5 py-1.5 text-[12px] dark:bg-white/[0.04]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-zinc-700 dark:text-zinc-200">
                        {msg.sender?.username}
                      </span>
                      <span className="text-[10.5px] text-zinc-400">
                        {formatMessageTime(msg.created_at)}
                      </span>
                    </div>
                    <p className="mt-0.5 truncate text-zinc-600 dark:text-zinc-300">
                      {msg.content}
                    </p>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      )}

      {pinnedMessages.length > 0 && (
        <PinnedBanner
          pinnedMessages={pinnedMessages}
          expanded={showAllPins}
          onToggleExpanded={() => setShowAllPins((v) => !v)}
          canModerate={Boolean(conversation.can_moderate)}
          onUnpin={onTogglePin}
        />
      )}

      <div
        ref={scrollContainerRef}
        className="flex-1 overflow-y-auto px-4 py-4 sm:px-6 [-ms-overflow-style:none] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
      >
        {isLoading && messages.length === 0 ? (
          <LoadingState label="Loading messages..." />
        ) : messages.length === 0 ? (
          <EmptyMessagesState />
        ) : (
          <div className="mx-auto flex max-w-[760px] flex-col gap-4">
            {hasOlderMessages && (
              <div className="flex justify-center pb-1">
                <button
                  type="button"
                  onClick={onLoadOlder}
                  disabled={isLoadingOlder}
                  className="rounded-full border border-zinc-200/80 bg-white/80 px-3.5 py-1.5 text-[12px] font-medium text-zinc-600 transition-colors hover:bg-zinc-100 hover:text-zinc-900 disabled:cursor-not-allowed disabled:opacity-50 dark:border-white/[0.08] dark:bg-white/[0.04] dark:text-zinc-300 dark:hover:bg-white/[0.08]"
                >
                  {isLoadingOlder ? 'Loading older messages…' : 'Load older messages'}
                </button>
              </div>
            )}

            {messages.map((msg) => (
              <MessageBubble
                key={msg.id}
                message={msg}
                currentUserId={currentUserId}
                isOnline={Boolean(msg.sender?.id && onlineUserIds[String(msg.sender.id)])}
                canModerate={Boolean(conversation.can_moderate)}
                isOwner={Boolean(currentUserId && msg.sender?.id === currentUserId)}
                isEditing={editingMessageId === msg.id}
                editDraft={editingMessageId === msg.id ? editDraft : ''}
                isSavingEdit={isSavingEdit}
                onEditDraftChange={onEditDraftChange}
                onStartEdit={() => onStartEdit(msg)}
                onCancelEdit={onCancelEdit}
                onSaveEdit={() => onSaveEdit(msg.id)}
                onRequestDelete={() => onRequestDelete(msg)}
                onToggleReaction={(reaction) => onToggleReaction(msg.id, reaction)}
                onTogglePin={() => onTogglePin(msg.id)}
              />
            ))}
            <div ref={bottomAnchorRef} />
          </div>
        )}
      </div>

      {typingUsers.length > 0 && (
        <div className="shrink-0 bg-white/60 px-4 py-1 text-[11.5px] italic text-zinc-500 dark:bg-[#111218]/60 dark:text-zinc-400 sm:px-6">
          <div className="mx-auto max-w-[760px]">
            {typingUsers.map((u) => u.username).join(', ')}{' '}
            {typingUsers.length === 1 ? 'is' : 'are'} typing…
          </div>
        </div>
      )}

      <Composer
        key={conversation.id}
        isSending={isSending}
        onSend={onSend}
        onValidationError={onValidationError}
        onTypingChange={onTypingChange}
      />
    </div>
  );
}

function ChatHeader({
  conversation,
  type,
  socketStatus,
  showBackButton,
  onBack,
  searchOpen,
  onToggleSearch,
}) {
  const title = getConversationTitle(conversation);
  const subtitle =
    conversation.conversation_type === 'PROJECT' && conversation.workspace?.name
      ? conversation.workspace.name
      : conversation.conversation_type === 'DIRECT'
        ? conversation.workspace?.name || 'Direct message'
        : 'General workspace conversation';

  return (
    <div className="flex shrink-0 items-center justify-between gap-3 border-b border-zinc-200/70 bg-white/80 px-4 py-3 backdrop-blur-xl dark:border-white/[0.06] dark:bg-[#111218]/80 sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        {showBackButton && (
          <button
            type="button"
            onClick={onBack}
            aria-label="Back to conversations"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-zinc-500 transition-colors hover:bg-zinc-100 hover:text-zinc-700 dark:text-zinc-400 dark:hover:bg-white/[0.06] dark:hover:text-zinc-200 md:hidden"
          >
            <BackIcon />
          </button>
        )}

        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <h2 className="truncate text-[14.5px] font-semibold text-zinc-900 dark:text-zinc-100">
              {title}
            </h2>
            <span
              className={`shrink-0 rounded-full px-2 py-0.5 text-[10.5px] font-medium ${type.bg} ${type.text}`}
            >
              {type.label}
            </span>
          </div>
          <p className="truncate text-[11.5px] text-zinc-400 dark:text-zinc-500">
            {subtitle}
          </p>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-2">
        {(socketStatus === 'reconnecting' || socketStatus === 'disconnected') && (
          <span className="flex shrink-0 items-center gap-1.5 rounded-full bg-amber-50 px-2.5 py-1 text-[11px] font-medium text-amber-700 dark:bg-amber-500/10 dark:text-amber-300">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-amber-500" />
            {socketStatus === 'reconnecting' ? 'Reconnecting…' : 'Offline'}
          </span>
        )}
        <button
          type="button"
          onClick={onToggleSearch}
          aria-label="Search in conversation"
          title="Search messages"
          className={`flex h-8 w-8 items-center justify-center rounded-lg transition-colors ${
            searchOpen
              ? 'bg-indigo-50 text-indigo-600 dark:bg-indigo-500/15 dark:text-indigo-300'
              : 'text-zinc-500 hover:bg-zinc-100 hover:text-zinc-700 dark:text-zinc-400 dark:hover:bg-white/[0.06] dark:hover:text-zinc-200'
          }`}
        >
          <SearchIcon />
        </button>
      </div>
    </div>
  );
}

function PinnedBanner({
  pinnedMessages,
  expanded,
  onToggleExpanded,
  canModerate,
  onUnpin,
}) {
  const latest = pinnedMessages[0];
  return (
    <div className="shrink-0 border-b border-zinc-100 bg-zinc-50/80 px-4 py-2 dark:border-white/[0.05] dark:bg-white/[0.02] sm:px-6">
      <div className="flex items-center justify-between gap-3">
        <p className="truncate text-[12.5px] text-zinc-600 dark:text-zinc-400">
          <span className="mr-1.5">📌</span>
          <span className="font-medium text-zinc-700 dark:text-zinc-300">
            {latest.sender?.username}:{' '}
          </span>
          {latest.content}
        </p>
        <div className="flex shrink-0 items-center gap-3">
          {pinnedMessages.length > 1 && (
            <button
              type="button"
              onClick={onToggleExpanded}
              className="text-[12px] font-medium text-indigo-600 hover:text-indigo-700 dark:text-indigo-400 dark:hover:text-indigo-300"
            >
              {expanded ? 'Hide' : `View all (${pinnedMessages.length})`}
            </button>
          )}
          {canModerate && !expanded && (
            <button
              type="button"
              onClick={() => onUnpin(latest.id)}
              className="text-[11.5px] text-zinc-400 hover:text-zinc-700 dark:text-zinc-500 dark:hover:text-zinc-300"
            >
              Unpin
            </button>
          )}
        </div>
      </div>
      {expanded && (
        <div className="mt-2 space-y-1.5 border-t border-zinc-200/60 pt-2 dark:border-white/[0.05]">
          {pinnedMessages.map((msg) => (
            <div key={msg.id} className="flex items-center justify-between gap-2 text-[12px]">
              <p className="truncate text-zinc-600 dark:text-zinc-400">
                <span className="font-medium text-zinc-700 dark:text-zinc-300">
                  {msg.sender?.username}:{' '}
                </span>
                {msg.content}
              </p>
              {canModerate && (
                <button
                  type="button"
                  onClick={() => onUnpin(msg.id)}
                  className="shrink-0 text-[11px] text-zinc-400 hover:text-zinc-700 dark:text-zinc-500 dark:hover:text-zinc-300"
                >
                  Unpin
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ─── MESSAGE BUBBLE ─────────────────────────────────────────────────────────

function MessageBubble({
  message,
  currentUserId,
  isOnline = false,
  canModerate,
  isOwner,
  isEditing,
  editDraft,
  isSavingEdit,
  onEditDraftChange,
  onStartEdit,
  onCancelEdit,
  onSaveEdit,
  onRequestDelete,
  onToggleReaction,
  onTogglePin,
}) {
  const [pickerOpen, setPickerOpen] = useState(false);
  const senderName = message.sender?.username || 'Unknown user';
  const initials = message.sender?.initials || senderName.slice(0, 2).toUpperCase();
  const avatarUrl = getMediaUrl(message.sender?.avatar);
  const avatarColor = getAvatarColor(message.sender?.id || senderName);
  const time = formatMessageTime(message.created_at);
  const canEdit = isOwner && !message.is_deleted && isWithinEditWindow(message.created_at);
  const canDelete = isOwner && !message.is_deleted;
  const reactions = Array.isArray(message.reactions) ? message.reactions : [];
  const senderNameClass = isOwner
    ? 'text-[13px] font-semibold text-emerald-600 dark:text-emerald-400'
    : 'text-[13px] font-semibold text-zinc-800 dark:text-zinc-200';

  const avatar = (
    <div className="relative h-8 w-8 shrink-0">
      {avatarUrl ? (
        <img
          src={avatarUrl}
          alt={senderName}
          className="h-8 w-8 rounded-full object-cover"
        />
      ) : (
        <div
          className={`flex h-8 w-8 items-center justify-center rounded-full text-[10px] font-bold text-white ${avatarColor}`}
        >
          {initials}
        </div>
      )}
      {isOnline && (
        <span
          title="Online"
          className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full border-2 border-white bg-emerald-500 dark:border-[#0B0C10]"
        />
      )}
    </div>
  );

  if (message.is_deleted) {
    return (
      <div className="flex items-start gap-3">
        {avatar}
        <div className="min-w-0">
          <div className="flex items-baseline gap-2">
            <span className={senderNameClass}>
              {senderName}
            </span>
            <span className="text-[11px] text-zinc-400 dark:text-zinc-500">
              {time}
            </span>
          </div>
          <p className="mt-0.5 text-[13px] italic text-zinc-400 dark:text-zinc-500">
            This message was deleted.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="group flex items-start gap-3">
      {avatar}

      <div className="min-w-0 flex-1">
        <div className="flex items-baseline gap-2">
          <span className={senderNameClass}>
            {senderName}
          </span>
          <span className="text-[11px] text-zinc-400 dark:text-zinc-500">
            {time}
          </span>
          {message.is_edited && (
            <span className="text-[11px] text-zinc-400 dark:text-zinc-500">
              (edited)
            </span>
          )}
          {message.is_pinned && (
            <span className="text-[10.5px] font-medium text-indigo-600 dark:text-indigo-400">
              • Pinned
            </span>
          )}

          {!isEditing && (
            <div
              className={`ml-auto flex items-center gap-0.5 transition-opacity ${
                pickerOpen
                  ? 'opacity-100'
                  : 'opacity-0 group-hover:opacity-100 focus-within:opacity-100'
              }`}
            >
              <div className="relative">
                <MessageActionButton
                  label="Add reaction"
                  onClick={() => setPickerOpen((open) => !open)}
                >
                  <SmileIcon />
                </MessageActionButton>
                {pickerOpen && (
                  <div className="absolute right-0 top-7 z-20 flex items-center gap-1 rounded-xl border border-zinc-200/80 bg-white/95 p-1.5 shadow-lg backdrop-blur-md dark:border-white/[0.08] dark:bg-[#181920]/95">
                    {REACTION_OPTIONS.map((emoji) => (
                      <button
                        key={emoji}
                        type="button"
                        onClick={() => {
                          setPickerOpen(false);
                          onToggleReaction(emoji);
                        }}
                        className="flex h-7 w-7 items-center justify-center rounded-lg text-[14px] transition-transform hover:scale-110 hover:bg-zinc-100 dark:hover:bg-white/[0.08]"
                      >
                        {emoji}
                      </button>
                    ))}
                  </div>
                )}
              </div>
              {canModerate && (
                <MessageActionButton
                  label={message.is_pinned ? 'Unpin message' : 'Pin message'}
                  onClick={onTogglePin}
                >
                  <PinIcon />
                </MessageActionButton>
              )}
              {canEdit && (
                <MessageActionButton label="Edit message" onClick={onStartEdit}>
                  <EditIcon />
                </MessageActionButton>
              )}
              {canDelete && (
                <MessageActionButton label="Delete message" onClick={onRequestDelete}>
                  <TrashIcon />
                </MessageActionButton>
              )}
            </div>
          )}
        </div>

        {isEditing ? (
          <div className="mt-1.5 space-y-2">
            <input
              type="text"
              autoFocus
              value={editDraft}
              onChange={(e) => onEditDraftChange(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  onSaveEdit();
                } else if (e.key === 'Escape') {
                  onCancelEdit();
                }
              }}
              maxLength={4000}
              disabled={isSavingEdit}
              className="h-9 w-full rounded-xl border border-indigo-400/60 bg-white px-3 text-[13.5px] text-zinc-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 disabled:opacity-60 dark:border-indigo-400/40 dark:bg-white/[0.06] dark:text-zinc-100"
            />
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={onSaveEdit}
                disabled={isSavingEdit || !editDraft.trim()}
                className="rounded-lg bg-indigo-600 px-3 py-1 text-[12px] font-medium text-white transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isSavingEdit ? 'Saving…' : 'Save'}
              </button>
              <button
                type="button"
                onClick={onCancelEdit}
                disabled={isSavingEdit}
                className="rounded-lg px-3 py-1 text-[12px] font-medium text-zinc-500 transition-colors hover:bg-zinc-100 hover:text-zinc-700 dark:text-zinc-400 dark:hover:bg-white/[0.06] dark:hover:text-zinc-200"
              >
                Cancel
              </button>
            </div>
          </div>
        ) : (
          <>
            {message.content && (
              <p className="mt-0.5 whitespace-pre-wrap break-words text-[13.5px] leading-relaxed text-zinc-700 dark:text-zinc-300">
                {renderMessageContent(message.content, message.mentions, currentUserId)}
              </p>
            )}
            {Array.isArray(message.attachments) && message.attachments.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-2">
                {message.attachments.map((att) => {
                  const fileUrl = getMediaUrl(att.url);
                  if (att.file_type === 'IMAGE' && fileUrl) {
                    return (
                      <a
                        key={att.id}
                        href={fileUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="group/img overflow-hidden rounded-xl border border-zinc-200/70 bg-zinc-100 dark:border-white/[0.08] dark:bg-white/[0.04]"
                      >
                        <img
                          src={fileUrl}
                          alt={att.original_name}
                          className="max-h-56 max-w-xs object-cover transition-transform group-hover/img:scale-[1.02]"
                        />
                      </a>
                    );
                  }
                  return (
                    <a
                      key={att.id}
                      href={fileUrl || '#'}
                      target="_blank"
                      rel="noreferrer"
                      className="flex max-w-xs items-center gap-2.5 rounded-xl border border-zinc-200/80 bg-white/80 px-3 py-2 text-left transition-colors hover:bg-zinc-50 dark:border-white/[0.08] dark:bg-white/[0.04] dark:hover:bg-white/[0.08]"
                    >
                      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600 dark:bg-indigo-500/15 dark:text-indigo-300">
                        <FileIcon />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-[12.5px] font-medium text-zinc-800 dark:text-zinc-200">
                          {att.original_name}
                        </span>
                        <span className="block text-[11px] text-zinc-400 dark:text-zinc-500">
                          {formatFileSize(att.file_size)}
                        </span>
                      </span>
                    </a>
                  );
                })}
              </div>
            )}
            {reactions.length > 0 && (
              <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                {reactions.map((item) => {
                  const hasReacted = Boolean(
                    currentUserId && item.user_ids?.includes(String(currentUserId)),
                  );
                  return (
                    <button
                      key={item.emoji}
                      type="button"
                      onClick={() => onToggleReaction(item.emoji)}
                      className={`flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11.5px] transition-colors ${
                        hasReacted
                          ? 'border-indigo-300 bg-indigo-50 text-indigo-700 dark:border-indigo-500/40 dark:bg-indigo-500/15 dark:text-indigo-300'
                          : 'border-zinc-200/70 bg-zinc-50/80 text-zinc-600 hover:bg-zinc-100 dark:border-white/[0.06] dark:bg-white/[0.03] dark:text-zinc-400 dark:hover:bg-white/[0.08]'
                      }`}
                    >
                      <span>{item.emoji}</span>
                      <span className="font-medium">{item.count}</span>
                    </button>
                  );
                })}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

function MessageActionButton({ label, onClick, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      title={label}
      className="flex h-6 w-6 items-center justify-center rounded-md text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-600 dark:text-zinc-500 dark:hover:bg-white/[0.08] dark:hover:text-zinc-300"
    >
      {children}
    </button>
  );
}

// ─── COMPOSER ───────────────────────────────────────────────────────────────

function Composer({ isSending, onSend, onValidationError, onTypingChange }) {
  const [draft, setDraft] = useState('');
  const [files, setFiles] = useState([]);
  const fileInputRef = useRef(null);
  const typingTimerRef = useRef(null);
  const isTypingRef = useRef(false);

  const stopTyping = () => {
    if (typingTimerRef.current) {
      clearTimeout(typingTimerRef.current);
      typingTimerRef.current = null;
    }
    if (isTypingRef.current) {
      isTypingRef.current = false;
      onTypingChange?.(false);
    }
  };

  const handleDraftChange = (e) => {
    const value = e.target.value;
    setDraft(value);

    if (!value.trim()) {
      stopTyping();
      return;
    }

    if (!isTypingRef.current) {
      isTypingRef.current = true;
      onTypingChange?.(true);
    }
    if (typingTimerRef.current) clearTimeout(typingTimerRef.current);
    typingTimerRef.current = setTimeout(() => {
      stopTyping();
    }, 2500);
  };

  useEffect(() => () => stopTyping(), []); // eslint-disable-line react-hooks/exhaustive-deps

  const handleFileChange = (e) => {
    const picked = Array.from(e.target.files || []);
    e.target.value = '';
    if (picked.length === 0) return;

    const oversized = picked.find((file) => file.size > MAX_ATTACHMENT_BYTES);
    if (oversized) {
      onValidationError?.(`"${oversized.name}" exceeds the 10 MB limit.`);
      return;
    }

    const merged = [...files, ...picked];
    if (merged.length > MAX_ATTACHMENTS) {
      onValidationError?.(`You can attach at most ${MAX_ATTACHMENTS} files per message.`);
      setFiles(merged.slice(0, MAX_ATTACHMENTS));
      return;
    }

    onValidationError?.(null);
    setFiles(merged);
  };

  const removeFile = (index) => {
    setFiles((prev) => prev.filter((_, i) => i !== index));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const trimmed = draft.trim();
    if ((!trimmed && files.length === 0) || isSending) return;

    stopTyping();
    const ok = await onSend(trimmed, files);
    if (ok) {
      setDraft('');
      setFiles([]);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="shrink-0 border-t border-zinc-200/70 bg-white/80 px-4 py-3 backdrop-blur-xl dark:border-white/[0.06] dark:bg-[#111218]/80 sm:px-6"
    >
      {files.length > 0 && (
        <div className="mx-auto mb-2 flex max-w-[760px] flex-wrap gap-1.5">
          {files.map((file, idx) => (
            <span
              key={`${file.name}-${idx}`}
              className="flex max-w-[220px] items-center gap-1.5 rounded-lg border border-zinc-200/80 bg-zinc-50 px-2.5 py-1 text-[11.5px] text-zinc-700 dark:border-white/[0.08] dark:bg-white/[0.05] dark:text-zinc-200"
            >
              <span className="truncate">{file.name}</span>
              <span className="shrink-0 text-[10.5px] text-zinc-400">
                ({formatFileSize(file.size)})
              </span>
              <button
                type="button"
                onClick={() => removeFile(idx)}
                aria-label={`Remove ${file.name}`}
                className="ml-0.5 text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200"
              >
                ×
              </button>
            </span>
          ))}
        </div>
      )}

      <div className="mx-auto flex max-w-[760px] items-center gap-2">
        <input
          ref={fileInputRef}
          type="file"
          multiple
          onChange={handleFileChange}
          className="hidden"
          aria-label="Attach files"
        />
        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          disabled={isSending || files.length >= MAX_ATTACHMENTS}
          aria-label="Attach file"
          title="Attach file (max 5 files, 10 MB each)"
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-700 disabled:cursor-not-allowed disabled:opacity-40 dark:text-zinc-500 dark:hover:bg-white/[0.06] dark:hover:text-zinc-200"
        >
          <PaperclipIcon />
        </button>

        <input
          type="text"
          value={draft}
          onChange={handleDraftChange}
          placeholder="Type a message..."
          aria-label="Type a message"
          maxLength={4000}
          disabled={isSending}
          className="h-10 flex-1 rounded-xl border border-zinc-200 bg-zinc-100/60 px-3.5 text-[13.5px] text-zinc-900 placeholder:text-zinc-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 disabled:opacity-60 dark:border-white/[0.07] dark:bg-white/[0.04] dark:text-zinc-100 dark:placeholder:text-zinc-500 dark:focus:ring-indigo-400/30"
        />

        <button
          type="submit"
          aria-label="Send message"
          disabled={isSending || (!draft.trim() && files.length === 0)}
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-violet-600 text-white shadow-[0_2px_8px_-2px_rgba(79,70,229,0.4)] transition-all hover:-translate-y-px hover:shadow-[0_4px_14px_-2px_rgba(79,70,229,0.5)] disabled:translate-y-0 disabled:cursor-not-allowed disabled:opacity-50 dark:from-indigo-500 dark:to-violet-500"
        >
          {isSending ? (
            <svg className="h-3.5 w-3.5 animate-spin" viewBox="0 0 24 24" fill="none">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" />
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z" />
            </svg>
          ) : (
            <SendIcon />
          )}
        </button>
      </div>
    </form>
  );
}

// ─── FEEDBACK / EMPTY STATES ────────────────────────────────────────────────

function ErrorBanner({ message, onDismiss }) {
  return (
    <div className="flex shrink-0 items-center justify-between gap-3 border-b border-red-200/70 bg-red-50/90 px-4 py-2 text-[12.5px] text-red-700 dark:border-red-500/20 dark:bg-red-500/10 dark:text-red-300 sm:px-6">
      <span className="truncate">{message}</span>
      <button
        type="button"
        onClick={onDismiss}
        className="shrink-0 text-[12px] font-medium underline-offset-2 hover:underline"
      >
        Dismiss
      </button>
    </div>
  );
}

function LoadingState() {
  return (
    <div className="flex h-full flex-col gap-3 p-4">
      {[1, 2, 3, 4, 5].map((idx) => (
        <div key={idx} className="flex items-start gap-3">
          <Skeleton className="h-8 w-8 shrink-0 rounded-full" />
          <div className="min-w-0 flex-1 space-y-1.5">
            <Skeleton className="h-3.5 w-28" />
            <Skeleton className="h-3 w-4/5" />
          </div>
        </div>
      ))}
    </div>
  );
}

function EmptyMessagesState() {
  return (
    <div className="flex h-full flex-col items-center justify-center px-6 text-center">
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-2xl bg-zinc-100 text-zinc-400 dark:bg-white/[0.05] dark:text-zinc-500">
        <ChatBubbleIcon />
      </div>
      <p className="text-[13.5px] font-semibold text-zinc-700 dark:text-zinc-300">
        No messages yet
      </p>
      <p className="mt-0.5 text-[12.5px] text-zinc-400 dark:text-zinc-500">
        Start the discussion with your teammates.
      </p>
    </div>
  );
}

function NoConversationSelected({ isScopedEmpty }) {
  return (
    <div className="flex h-full flex-col items-center justify-center px-6 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-zinc-100 text-zinc-400 dark:bg-white/[0.05] dark:text-zinc-500">
        <ChatBubbleIcon size={26} />
      </div>
      <p className="text-[15px] font-semibold text-zinc-800 dark:text-zinc-200">
        {isScopedEmpty ? 'No conversation available' : 'Select a conversation'}
      </p>
      <p className="mt-1 max-w-xs text-[13px] text-zinc-400 dark:text-zinc-500">
        {isScopedEmpty
          ? 'Join a workspace or project, or start a direct message with a teammate.'
          : 'Choose a workspace, project, or direct conversation to begin chatting.'}
      </p>
    </div>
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

function PlusIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <line x1="12" y1="5" x2="12" y2="19" />
      <line x1="5" y1="12" x2="19" y2="12" />
    </svg>
  );
}

function DirectIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="8" r="3.5" />
      <path d="M5 21a7 7 0 0 1 14 0" />
    </svg>
  );
}

function BuildingIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="4" y="2" width="16" height="20" rx="1" />
      <line x1="9" y1="6" x2="9" y2="6.01" />
      <line x1="15" y1="6" x2="15" y2="6.01" />
      <line x1="9" y1="10" x2="9" y2="10.01" />
      <line x1="15" y1="10" x2="15" y2="10.01" />
      <line x1="9" y1="14" x2="9" y2="14.01" />
      <line x1="15" y1="14" x2="15" y2="14.01" />
      <line x1="9" y1="18" x2="15" y2="18" />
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

function BackIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="15 18 9 12 15 6" />
    </svg>
  );
}

function EditIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
      <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5Z" />
    </svg>
  );
}

function TrashIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="3 6 5 6 21 6" />
      <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
    </svg>
  );
}

function SendIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="22" y1="2" x2="11" y2="13" />
      <polygon points="22 2 15 22 11 13 2 9 22 2" />
    </svg>
  );
}

function PinIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <line x1="12" y1="17" x2="12" y2="22" />
      <path d="M5 17h14v-1.5c0-1-.7-1.5-1.5-2L16 12V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v7l-1.5 1.5c-.8.5-1.5 1-1.5 2V17Z" />
    </svg>
  );
}

function SmileIcon() {
  return (
    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <path d="M8 14s1.5 2 4 2 4-2 4-2" />
      <line x1="9" y1="9" x2="9.01" y2="9" />
      <line x1="15" y1="9" x2="15.01" y2="9" />
    </svg>
  );
}

function PaperclipIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="m21.44 11.05-9.19 9.19a6 6 0 0 1-8.49-8.49l8.57-8.57A4 4 0 1 1 18 8.84l-8.59 8.57a2 2 0 0 1-2.83-2.83l8.49-8.48" />
    </svg>
  );
}

function FileIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
      <polyline points="14 2 14 8 20 8" />
    </svg>
  );
}

function ChatBubbleIcon({ size = 18 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v10Z" />
    </svg>
  );
}
