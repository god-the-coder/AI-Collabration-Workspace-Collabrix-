
import { useEffect, useRef, useState } from 'react';
import toast from 'react-hot-toast';
import {
  getDetailedTask,
  updateTask,
  getTaskComments,
  createTaskComment,
  updateTaskComment,
  deleteTaskComment,
} from '../../api/task.api';
import useAuthStore from '../../store/authStore';
import { getMediaUrl } from '../../utils/media';
import { extractApiError } from '../../utils/apiError';
import { Skeleton } from '../../components/ui/Skeleton';
import { DraftRestoreBanner, SaveStatusBadge } from '../../components/ui/Input';
import { useUnsavedChangesWarning } from '../../hooks/useUnsavedChangesWarning';
import { useAutosaveDraft } from '../../hooks/useAutosaveDraft';
import {
  clearDraft,
  isDraftDifferent,
  isDraftStale,
  readDraft,
  writeDraft,
} from '../../lib/formUtils';

/* ======================================================================
   TaskDetailsDrawer.jsx

   A right-side slide-over drawer, NOT a page — the background page stays
   visible and partially dimmed behind it.

   The drawer receives taskId from the parent and fetches the complete
   task details from the backend.

   Supported tabs:
   - Overview
   - Comments
   - Files

   Comments and Files are still static because they are not included in
   the current detailed task API response.
====================================================================== */

const ACTIVE_TAB = 'overview'; // 'overview' | 'comments' | 'files'

// ─── DUMMY DATA FOR UNSUPPORTED APIs ────────────────────────────────────────

const COMMENTS = [
  {
    id: 'c1',
    author: 'Sarah Johnson',
    initials: 'SJ',
    color: 'bg-indigo-500',
    time: '3 hours ago',
    content: 'Looks good. Please update the middleware before merging.',
  },
  {
    id: 'c2',
    author: 'Marcus Lee',
    initials: 'ML',
    color: 'bg-amber-500',
    time: '2 hours ago',
    content: 'Refresh token support still needs testing.',
  },
  {
    id: 'c3',
    author: 'Arjun Sharma',
    initials: 'AR',
    color: 'bg-violet-500',
    time: '45 minutes ago',
    content:
      "On it — I'll add coverage for the rotation flow and push an update this afternoon.",
  },
];

const FILES = [
  {
    id: 'f1',
    name: 'API_Documentation.pdf',
    type: 'document',
    size: '2.8 MB',
    uploader: 'Sarah Johnson',
    date: '2 days ago',
  },
  {
    id: 'f2',
    name: 'Dashboard_UI.fig',
    type: 'other',
    size: '14.2 MB',
    uploader: 'Sarah Johnson',
    date: '3 days ago',
  },
  {
    id: 'f3',
    name: 'Architecture.png',
    type: 'image',
    size: '1.4 MB',
    uploader: 'Arjun Sharma',
    date: 'Yesterday',
  },
  {
    id: 'f4',
    name: 'Release_Notes.docx',
    type: 'document',
    size: '340 KB',
    uploader: 'Marcus Lee',
    date: 'Today',
  },
];

const FILE_TYPE_CONFIG = {
  document: {
    bg: 'bg-indigo-50 dark:bg-indigo-500/10',
    text: 'text-indigo-500 dark:text-indigo-400',
    icon: <FileTextIcon />,
  },
  image: {
    bg: 'bg-violet-50 dark:bg-violet-500/10',
    text: 'text-violet-500 dark:text-violet-400',
    icon: <ImageIcon />,
  },
  other: {
    bg: 'bg-zinc-100 dark:bg-white/[0.06]',
    text: 'text-zinc-500 dark:text-zinc-400',
    icon: <FileIcon />,
  },
};

const OVERFLOW_MENU_ITEMS = ['Duplicate Task', 'Copy Task Link'];

// ─── HELPERS ────────────────────────────────────────────────────────────────

const formatDate = (date) => {
  if (!date) return 'No date';

  const dateObj = new Date(`${date}T00:00:00`);

  if (Number.isNaN(dateObj.getTime())) {
    return 'No date';
  }

  return dateObj.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
};

const formatDateTime = (date) => {
  if (!date) return 'Not available';

  const dateObj = new Date(date);

  if (Number.isNaN(dateObj.getTime())) {
    return 'Not available';
  }

  return dateObj.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });
};

const getUserName = (user) => {
  if (!user) return 'Unassigned';

  const fullName = [user.first_name, user.last_name]
    .filter(Boolean)
    .join(' ')
    .trim();

  return fullName || user.username || 'Unknown User';
};

const getInitials = (user) => {
  return user?.initials || '??';
};

const getPriorityLabel = (priority) => {
  const priorityMap = {
    LOW: 'Low',
    MEDIUM: 'Medium',
    HIGH: 'High',
    CRITICAL: 'Critical',
  };

  return priorityMap[priority] || priority || 'Medium';
};

const getStatusLabel = (status) => {
  const statusMap = {
    TODO: 'To Do',
    IN_PROGRESS: 'In Progress',
    IN_REVIEW: 'In Review',
    COMPLETED: 'Completed',
    CANCELLED: 'Cancelled',
  };

  return statusMap[status] || status || 'To Do';
};

// ─── MAIN COMPONENT ────────────────────────────────────────────────────────

export default function TaskDetailsDrawer({ onClose, taskId, onTaskUpdated }) {
  const currentUser = useAuthStore((state) => state.user);
  const [task, setTask] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeTab, setActiveTab] = useState('overview');
  const [comments, setComments] = useState([]);
  const [commentsLoading, setCommentsLoading] = useState(false);
  const [isSubmittingComment, setIsSubmittingComment] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState(null);
  const [pendingDraft, setPendingDraft] = useState(null);
  const [editForm, setEditForm] = useState({
    title: '',
    description: '',
    priority: 'MEDIUM',
    status: 'TODO',
    due_date: '',
  });

  const taskDraftKey = taskId ? `collabrix:draft:task:${taskId}` : null;
  const isEditDirty =
    Boolean(task) &&
    (editForm.title !== (task.title || '') ||
      editForm.description !== (task.description || '') ||
      editForm.priority !== (task.priority || 'MEDIUM') ||
      editForm.status !== (task.status || 'TODO') ||
      editForm.due_date !== (task.due_date ? String(task.due_date).slice(0, 10) : ''));

  useUnsavedChangesWarning(isEditing && isEditDirty);

  const autosave = useAutosaveDraft({
    draftKey: taskDraftKey,
    values: editForm,
    isDirty: isEditing && isEditDirty && Boolean(editForm.title.trim()),
    enabled: isEditing && Boolean(task),
    serverUpdatedAt: task?.updated_at || null,
    debounceMs: 1500,
    onAutosave: async (vals) => {
      const response = await updateTask(task.id, {
        title: vals.title.trim(),
        description: vals.description,
        priority: vals.priority,
        status: vals.status,
        due_date: vals.due_date || null,
      });
      setTask(response.data);
      onTaskUpdated?.(response.data);
    },
  });

  useEffect(() => {
    if (!taskId) {
      setTask(null);
      setIsLoading(false);
      setError('Task ID is missing.');
      return;
    }

    const fetchTask = async () => {
      try {
        setIsLoading(true);
        setCommentsLoading(true);
        setError(null);
        setTask(null);
        setComments([]);

        const [taskRes, commentsRes] = await Promise.allSettled([
          getDetailedTask(taskId),
          getTaskComments(taskId),
        ]);

        if (taskRes.status === 'rejected') {
          throw taskRes.reason;
        }

        setTask(taskRes.value.data);
        setIsEditing(false);
        setSaveError(null);

        if (commentsRes.status === 'fulfilled') {
          setComments(Array.isArray(commentsRes.value.data) ? commentsRes.value.data : []);
        }
      } catch (err) {
        console.error('DETAILED TASK ERROR:', err);

        setError(
          err?.response?.data?.detail ||
          'Failed to load task details.'
        );
      } finally {
        setIsLoading(false);
        setCommentsLoading(false);
      }
    };

    fetchTask();
  }, [taskId]);

  useEffect(() => {
    if (!taskId) return undefined;

    const handleRealtime = async (e) => {
      const event = e?.detail;
      if (!event?.type || event?.data?.task_id !== String(taskId)) return;

      if (event.type.startsWith('comment.')) {
        try {
          const res = await getTaskComments(taskId);
          setComments(Array.isArray(res.data) ? res.data : []);
        } catch {
          // Ignore background refresh failures
        }
      } else if (event.type === 'task.updated' && !isEditing) {
        try {
          const res = await getDetailedTask(taskId);
          setTask(res.data);
        } catch {
          // Ignore background refresh failures
        }
      }
    };

    window.addEventListener('collabrix:realtime', handleRealtime);
    return () => window.removeEventListener('collabrix:realtime', handleRealtime);
  }, [taskId, isEditing]);

  // ─── LOADING ──────────────────────────────────────────────────────────────

  if (isLoading) {
    return (
      <div className="fixed inset-0 z-50">
        <div
          onClick={onClose}
          aria-hidden="true"
          className="absolute inset-0 bg-zinc-900/20 dark:bg-black/30"
        />

        <div
          role="dialog"
          aria-modal="true"
          className="absolute right-0 top-0 flex h-full w-full flex-col border-l border-zinc-200/70 bg-white p-6 shadow-[-20px_0_50px_-12px_rgba(0,0,0,0.15)] dark:border-white/[0.08] dark:bg-[#111218] dark:shadow-[-24px_0_60px_-12px_rgba(0,0,0,0.6)] sm:w-[80%] md:w-[620px]"
        >
          <Skeleton className="h-6 w-2/3" />
          <div className="mt-3 flex gap-2">
            <Skeleton className="h-5 w-24 rounded-full" />
            <Skeleton className="h-5 w-20 rounded-full" />
          </div>
          <div className="mt-8 space-y-4 border-y border-zinc-100 py-5 dark:border-white/[0.05]">
            {[1, 2, 3, 4].map((idx) => (
              <div key={idx} className="flex items-center gap-4">
                <Skeleton className="h-3.5 w-24" />
                <Skeleton className="h-3.5 w-40" />
              </div>
            ))}
          </div>
          <div className="mt-6 space-y-3">
            <Skeleton className="h-3 w-24" />
            <Skeleton className="h-3 w-full" />
            <Skeleton className="h-3 w-5/6" />
            <Skeleton className="h-3 w-2/3" />
          </div>
        </div>
      </div>
    );
  }

  // ─── ERROR ────────────────────────────────────────────────────────────────

  if (error) {
    return (
      <div className="fixed inset-0 z-50">
        <div
          onClick={onClose}
          aria-hidden="true"
          className="absolute inset-0 bg-zinc-900/20 dark:bg-black/30"
        />

        <div
          role="dialog"
          aria-modal="true"
          className="absolute right-0 top-0 flex h-full w-full flex-col items-center justify-center border-l border-zinc-200/70 bg-white px-6 shadow-[-20px_0_50px_-12px_rgba(0,0,0,0.15)] dark:border-white/[0.08] dark:bg-[#111218] dark:shadow-[-24px_0_60px_-12px_rgba(0,0,0,0.6)] sm:w-[80%] md:w-[620px]"
        >
          <p className="text-sm text-red-500 dark:text-red-400">
            {error}
          </p>

          <button
            type="button"
            onClick={onClose}
            className="mt-4 rounded-lg bg-zinc-100 px-4 py-2 text-sm font-medium text-zinc-700 hover:bg-zinc-200 dark:bg-white/[0.06] dark:text-zinc-300 dark:hover:bg-white/[0.1]"
          >
            Close
          </button>
        </div>
      </div>
    );
  }

  if (!task) {
    return null;
  }

  const handleStartEdit = () => {
    const baseForm = {
      title: task.title || '',
      description: task.description || '',
      priority: task.priority || 'MEDIUM',
      status: task.status || 'TODO',
      due_date: task.due_date ? String(task.due_date).slice(0, 10) : '',
    };
    setEditForm(baseForm);
    const savedDraft = readDraft(taskDraftKey);
    if (
      savedDraft &&
      isDraftDifferent(savedDraft.data, baseForm, [
        'title',
        'description',
        'priority',
        'status',
        'due_date',
      ])
    ) {
      setPendingDraft({
        data: savedDraft.data,
        isStale: isDraftStale(savedDraft, task.updated_at),
      });
    } else {
      setPendingDraft(null);
    }
    setSaveError(null);
    autosave.resetStatus();
    setIsEditing(true);
  };

  const handleCancelEdit = () => {
    setSaveError(null);
    setPendingDraft(null);
    autosave.discardDraft();
    setIsEditing(false);
  };

  const handleSaveEdit = async (e) => {
    e?.preventDefault();
    const trimmedTitle = editForm.title.trim();
    if (!trimmedTitle) {
      setSaveError('Task title cannot be empty.');
      return;
    }

    try {
      setIsSaving(true);
      setSaveError(null);
      const response = await updateTask(task.id, {
        title: trimmedTitle,
        description: editForm.description,
        priority: editForm.priority,
        status: editForm.status,
        due_date: editForm.due_date || null,
      });
      setTask(response.data);
      setPendingDraft(null);
      autosave.discardDraft();
      setIsEditing(false);
      toast.success('Task updated');
      onTaskUpdated?.(response.data);
    } catch (err) {
      const msg = extractApiError(err, 'Failed to update task.');
      setSaveError(msg);
      toast.error(msg);
    } finally {
      setIsSaving(false);
    }
  };

  const handleAddComment = async (content) => {
    const trimmed = content.trim();
    if (!trimmed || !task) return false;
    try {
      setIsSubmittingComment(true);
      const res = await createTaskComment(task.id, trimmed);
      setComments((prev) => [...prev, res.data]);
      return true;
    } catch (err) {
      toast.error(
        err?.response?.data?.content?.[0] ||
        err?.response?.data?.detail ||
        'Failed to post comment.'
      );
      return false;
    } finally {
      setIsSubmittingComment(false);
    }
  };

  const handleEditComment = async (commentId, content) => {
    const trimmed = content.trim();
    if (!trimmed) return false;
    try {
      const res = await updateTaskComment(commentId, trimmed);
      setComments((prev) =>
        prev.map((item) => (item.id === commentId ? res.data : item))
      );
      toast.success('Comment updated');
      return true;
    } catch (err) {
      toast.error(
        err?.response?.data?.content?.[0] ||
        err?.response?.data?.detail ||
        'Failed to update comment.'
      );
      return false;
    }
  };

  const handleDeleteComment = async (commentId) => {
    const previousComments = comments;
    setComments((prev) => prev.filter((item) => item.id !== commentId));
    try {
      await deleteTaskComment(commentId);
      toast.success('Comment deleted');
    } catch (err) {
      setComments(previousComments);
      toast.error(
        err?.response?.data?.detail || 'Failed to delete comment.'
      );
    }
  };

  return (
    <div className="fixed inset-0 z-50">
      <style>{`
        @keyframes tddOverlayFadeIn {
          from { opacity: 0; }
          to { opacity: 1; }
        }

        @keyframes tddDrawerSlideIn {
          from { transform: translateX(100%); }
          to { transform: translateX(0); }
        }
      `}</style>

      {/* Overlay */}
      <div
        onClick={onClose}
        aria-hidden="true"
        className="absolute inset-0 bg-zinc-900/20 animate-[tddOverlayFadeIn_200ms_ease-out] dark:bg-black/30"
      />

      {/* Drawer */}
      <div
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby="task-drawer-title"
        className="absolute right-0 top-0 flex h-full w-full flex-col border-l border-zinc-200/70 bg-white shadow-[-20px_0_50px_-12px_rgba(0,0,0,0.15)] animate-[tddDrawerSlideIn_280ms_cubic-bezier(0.32,0.72,0,1)] dark:border-white/[0.08] dark:bg-[#111218] dark:shadow-[-24px_0_60px_-12px_rgba(0,0,0,0.6)] sm:w-[80%] md:w-[620px]"
      >
        <DrawerHeader
          task={task}
          isEditing={isEditing}
          isSaving={isSaving}
          saveError={saveError}
          autosave={autosave}
          pendingDraft={pendingDraft}
          onRestoreDraft={() => {
            if (pendingDraft?.data) {
              setEditForm((prev) => ({ ...prev, ...pendingDraft.data }));
            }
            setPendingDraft(null);
          }}
          onDiscardDraft={() => {
            setPendingDraft(null);
            autosave.discardDraft();
          }}
          editForm={editForm}
          onEditFormChange={setEditForm}
          onStartEdit={handleStartEdit}
          onCancelEdit={handleCancelEdit}
          onSaveEdit={handleSaveEdit}
          onClose={onClose}
        />

        <div className="flex-1 overflow-y-auto">
          <QuickProperties
            task={task}
            isEditing={isEditing}
            editForm={editForm}
            onEditFormChange={setEditForm}
          />

          <DrawerTabs
            activeTab={activeTab}
            onSelectTab={setActiveTab}
            commentsCount={comments.length}
          />

          <div className="px-5 py-5 sm:px-6">
            {activeTab === 'overview' && (
              <OverviewTabContent
                task={task}
                isEditing={isEditing}
                editForm={editForm}
                onEditFormChange={setEditForm}
              />
            )}

            {activeTab === 'comments' && (
              <CommentsTabContent
                comments={comments}
                isLoading={commentsLoading}
                currentUserId={currentUser?.id}
                onEditComment={handleEditComment}
                onDeleteComment={handleDeleteComment}
              />
            )}

            {activeTab === 'files' && <FilesTabContent />}
          </div>
        </div>

        {activeTab === 'comments' && (
          <CommentComposer
            taskId={task.id}
            isSubmitting={isSubmittingComment}
            onSubmit={handleAddComment}
          />
        )}
      </div>
    </div>
  );
}

// ─── HEADER ─────────────────────────────────────────────────────────────────

function DrawerHeader({
  task,
  isEditing,
  isSaving,
  saveError,
  autosave,
  pendingDraft,
  onRestoreDraft,
  onDiscardDraft,
  editForm,
  onEditFormChange,
  onStartEdit,
  onCancelEdit,
  onSaveEdit,
  onClose,
}) {
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    if (!menuOpen) return undefined;

    const handlePointerDown = (event) => {
      if (menuRef.current && !menuRef.current.contains(event.target)) {
        setMenuOpen(false);
      }
    };

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setMenuOpen(false);
      }
    };

    document.addEventListener('mousedown', handlePointerDown);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handlePointerDown);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [menuOpen]);

  return (
    <div className="shrink-0 border-b border-zinc-200/70 bg-white/95 px-5 py-4 backdrop-blur-xl dark:border-white/[0.06] dark:bg-[#111218]/95 sm:px-6">
      <div className="flex items-start justify-between gap-3">
        {isEditing ? (
          <input
            type="text"
            value={editForm.title}
            onChange={(e) =>
              onEditFormChange((prev) => ({ ...prev, title: e.target.value }))
            }
            disabled={isSaving}
            placeholder="Task title"
            aria-label="Task title"
            className="w-full rounded-xl border border-zinc-200 bg-white px-3 py-1.5 text-[15px] font-semibold text-zinc-900 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 disabled:opacity-60 dark:border-white/[0.1] dark:bg-white/[0.04] dark:text-zinc-100"
          />
        ) : (
          <h1
            id="task-drawer-title"
            className="text-[17px] font-semibold leading-snug text-zinc-900 dark:text-zinc-100"
          >
            {task.title}
          </h1>
        )}

        <div className="flex shrink-0 items-center gap-1.5">
          {isEditing ? (
            <>
              <SaveStatusBadge
                status={autosave?.status}
                errorMessage={autosave?.errorMessage}
                onRetry={autosave?.retry}
              />
              <button
                type="button"
                onClick={onCancelEdit}
                disabled={isSaving}
                className="rounded-lg border border-zinc-200/80 px-2.5 py-1.5 text-[12px] font-medium text-zinc-600 transition-colors hover:bg-zinc-100 disabled:opacity-50 dark:border-white/[0.08] dark:text-zinc-300 dark:hover:bg-white/[0.06]"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={onSaveEdit}
                disabled={isSaving}
                className="rounded-lg bg-indigo-600 px-3 py-1.5 text-[12px] font-semibold text-white transition-colors hover:bg-indigo-700 disabled:opacity-50 dark:bg-indigo-500 dark:hover:bg-indigo-600"
              >
                {isSaving ? 'Saving...' : 'Save'}
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={onStartEdit}
              className="rounded-lg border border-zinc-200/80 px-2.5 py-1.5 text-[12px] font-medium text-zinc-700 transition-colors hover:bg-zinc-100 dark:border-white/[0.08] dark:text-zinc-300 dark:hover:bg-white/[0.06]"
            >
              Edit
            </button>
          )}

          <div ref={menuRef} className="relative">
            <button
              type="button"
              onClick={() => setMenuOpen((prev) => !prev)}
              aria-label="More actions"
              aria-expanded={menuOpen}
              className="flex h-8 w-8 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/40 dark:text-zinc-500 dark:hover:bg-white/[0.06] dark:hover:text-zinc-300"
            >
              <MoreHorizontalIcon />
            </button>

            {menuOpen && (
              <div className="absolute right-0 top-[calc(100%+6px)] z-30 w-48 overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/95 shadow-[0_8px_30px_-8px_rgba(24,24,27,0.14)] backdrop-blur-xl dark:border-white/[0.06] dark:bg-[#111218]/95 dark:shadow-[0_20px_50px_-12px_rgba(0,0,0,0.55)]">
                <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.06] to-transparent dark:via-white/[0.1]" />

                <div className="py-1.5">
                  {OVERFLOW_MENU_ITEMS.map((label) => (
                    <button
                      key={label}
                      type="button"
                      onClick={() => setMenuOpen(false)}
                      className="flex w-full items-center px-4 py-2.5 text-left text-[13px] font-medium text-zinc-700 transition-colors hover:bg-zinc-50/80 dark:text-zinc-300 dark:hover:bg-white/[0.04]"
                    >
                      {label}
                    </button>
                  ))}
                </div>

                <div className="h-px bg-zinc-100 dark:bg-white/[0.05]" />

                <div className="py-1.5">
                  <button
                    type="button"
                    onClick={() => setMenuOpen(false)}
                    className="flex w-full items-center px-4 py-2.5 text-left text-[13px] font-medium text-zinc-700 transition-colors hover:bg-red-50 hover:text-red-600 dark:text-zinc-300 dark:hover:bg-red-500/10 dark:hover:text-red-400"
                  >
                    Delete Task
                  </button>
                </div>
              </div>
            )}
          </div>

          <button
            onClick={onClose}
            type="button"
            aria-label="Close"
            className="flex h-8 w-8 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/40 dark:text-zinc-500 dark:hover:bg-white/[0.06] dark:hover:text-zinc-300 dark:focus-visible:ring-indigo-400/40"
          >
            <CloseIcon />
          </button>
        </div>
      </div>

      {isEditing ? (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <select
            value={editForm.priority}
            onChange={(e) =>
              onEditFormChange((prev) => ({ ...prev, priority: e.target.value }))
            }
            disabled={isSaving}
            aria-label="Task priority"
            className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1 text-[12px] font-medium text-zinc-700 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-white/[0.1] dark:bg-[#181a22] dark:text-zinc-200"
          >
            <option value="LOW">Low Priority</option>
            <option value="MEDIUM">Medium Priority</option>
            <option value="HIGH">High Priority</option>
            <option value="CRITICAL">Critical Priority</option>
          </select>

          <select
            value={editForm.status}
            onChange={(e) =>
              onEditFormChange((prev) => ({ ...prev, status: e.target.value }))
            }
            disabled={isSaving}
            aria-label="Task status"
            className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1 text-[12px] font-medium text-zinc-700 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-white/[0.1] dark:bg-[#181a22] dark:text-zinc-200"
          >
            <option value="TODO">To Do</option>
            <option value="IN_PROGRESS">In Progress</option>
            <option value="IN_REVIEW">In Review</option>
            <option value="COMPLETED">Completed</option>
            <option value="CANCELLED">Cancelled</option>
          </select>
        </div>
      ) : (
        <div className="mt-2.5 flex items-center gap-1.5">
          <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-700 dark:bg-amber-500/10 dark:text-amber-400">
            {getPriorityLabel(task.priority)} Priority
          </span>

          <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-400">
            {getStatusLabel(task.status)}
          </span>
        </div>
      )}

      {isEditing && pendingDraft && (
        <div className="mt-2.5">
          <DraftRestoreBanner
            isStale={pendingDraft.isStale}
            onRestore={onRestoreDraft}
            onDiscard={onDiscardDraft}
          />
        </div>
      )}

      {saveError && (
        <p className="mt-2 text-[12px] text-red-500 dark:text-red-400">
          {saveError}
        </p>
      )}
    </div>
  );
}

// ─── QUICK PROPERTIES ──────────────────────────────────────────────────────

function QuickProperties({ task, isEditing, editForm, onEditFormChange }) {
  return (
    <div className="border-b border-zinc-100 px-3 py-3 dark:border-white/[0.05] sm:px-4">
      <PropertyRow
        icon={<BuildingIcon />}
        label="Workspace"
      >
        <span className="text-[13px] text-zinc-700 dark:text-zinc-300">
          {task.workspace?.name || 'No Workspace'}
        </span>
      </PropertyRow>

      <PropertyRow
        icon={<FolderIcon />}
        label="Project"
      >
        <span className="text-[13px] text-zinc-700 dark:text-zinc-300">
          {task.project?.name || 'No Project'}
        </span>
      </PropertyRow>

      <PropertyRow
        icon={<UserIcon />}
        label="Assignee"
      >
        <span className="flex items-center gap-1.5">
          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-violet-500 text-[8px] font-bold text-white">
            {getInitials(task.assignee)}
          </span>

          <span className="text-[13px] text-zinc-700 dark:text-zinc-300">
            {getUserName(task.assignee)}
          </span>
        </span>
      </PropertyRow>

      <PropertyRow
        icon={<CalendarIcon />}
        label="Due Date"
      >
        {isEditing ? (
          <input
            type="date"
            value={editForm.due_date}
            onChange={(e) =>
              onEditFormChange((prev) => ({ ...prev, due_date: e.target.value }))
            }
            aria-label="Due date"
            className="rounded-lg border border-zinc-200 bg-white px-2.5 py-1 text-[12.5px] text-zinc-700 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-white/[0.1] dark:bg-white/[0.04] dark:text-zinc-200 dark:[color-scheme:dark]"
          />
        ) : (
          <span className="text-[13px] text-zinc-700 dark:text-zinc-300">
            {formatDate(task.due_date)}
          </span>
        )}
      </PropertyRow>

      <PropertyRow
        icon={<FlagIcon />}
        label="Milestone"
      >
        <span className="text-[13px] text-zinc-700 dark:text-zinc-300">
          {task.milestone?.name || 'No Milestone'}
        </span>
      </PropertyRow>

      <PropertyRow
        icon={<LinkIcon />}
        label="Parent Task"
      >
        <a
          href="#"
          className="text-[13px] font-medium text-zinc-600 transition-colors hover:text-indigo-600 dark:text-zinc-400 dark:hover:text-indigo-400"
        >
          {task.parent_task?.title || 'No Parent Task'}
        </a>
      </PropertyRow>

      <PropertyRow
        icon={<UserIcon />}
        label="Created By"
        isLast
      >
        <span className="flex items-center gap-1.5">
          <span className="flex h-5 w-5 items-center justify-center rounded-full bg-indigo-500 text-[8px] font-bold text-white">
            {getInitials(task.created_by)}
          </span>

          <span className="text-[13px] text-zinc-700 dark:text-zinc-300">
            {getUserName(task.created_by)}
          </span>
        </span>
      </PropertyRow>
    </div>
  );
}

function PropertyRow({ icon, label, children }) {
  return (
    <div className="flex cursor-pointer items-center gap-3 rounded-lg px-2 py-2 transition-colors hover:bg-zinc-50 dark:hover:bg-white/[0.03]">
      <span className="flex w-[110px] shrink-0 items-center gap-2 text-[12.5px] text-zinc-400 dark:text-zinc-500">
        <span className="text-zinc-400 dark:text-zinc-500">
          {icon}
        </span>

        {label}
      </span>

      <span className="min-w-0 flex-1">
        {children}
      </span>
    </div>
  );
}

// ─── TABS ───────────────────────────────────────────────────────────────────

function DrawerTabs({ activeTab, onSelectTab, commentsCount }) {
  const tabs = [
    { id: 'overview', label: 'Overview' },
    { id: 'comments', label: `Comments (${commentsCount})` },
    { id: 'files', label: 'Files' },
  ];

  return (
    <div className="border-b border-zinc-200/70 px-5 dark:border-white/[0.06] sm:px-6">
      <nav className="-mb-px flex gap-5">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => onSelectTab(tab.id)}
            className={`shrink-0 cursor-pointer whitespace-nowrap border-b-2 px-1 pb-3 pt-3 text-[13.5px] font-medium transition-colors ${
              activeTab === tab.id
                ? 'border-indigo-500 text-indigo-600 dark:border-indigo-400 dark:text-indigo-400'
                : 'border-transparent text-zinc-500 hover:text-zinc-700 dark:text-zinc-400 dark:hover:text-zinc-200'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </nav>
    </div>
  );
}

// ─── OVERVIEW TAB ───────────────────────────────────────────────────────────

function OverviewTabContent({ task, isEditing, editForm, onEditFormChange }) {
  const subtasks = task.subtasks || [];

  const completedSubtasks = subtasks.filter(
    (subtask) => subtask.is_completed
  ).length;

  const totalSubtasks = subtasks.length;

  return (
    <div className="space-y-6">
      {/* Description */}
      <div>
        <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
          Description
        </p>

        {isEditing ? (
          <textarea
            rows={4}
            value={editForm.description}
            onChange={(e) =>
              onEditFormChange((prev) => ({
                ...prev,
                description: e.target.value,
              }))
            }
            placeholder="Add a task description..."
            aria-label="Task description"
            className="w-full resize-none rounded-xl border border-zinc-200 bg-white p-3.5 text-[13.5px] leading-relaxed text-zinc-800 placeholder:text-zinc-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-white/[0.1] dark:bg-white/[0.04] dark:text-zinc-200"
          />
        ) : (
          <div className="rounded-xl bg-zinc-50/70 p-4 dark:bg-white/[0.02]">
            <p className="text-[13.5px] leading-relaxed text-zinc-700 dark:text-zinc-300">
              {task.description || 'No description provided.'}
            </p>
          </div>
        )}
      </div>

      {/* Subtasks */}
      <div>
        <div className="mb-2 flex items-center justify-between">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
            Subtasks
          </p>

          <span className="text-[11px] font-medium text-zinc-400 dark:text-zinc-500">
            {completedSubtasks}/{totalSubtasks}
          </span>
        </div>

        {subtasks.length === 0 ? (
          <div className="rounded-xl bg-zinc-50/70 p-4 text-[13px] text-zinc-400 dark:bg-white/[0.02] dark:text-zinc-500">
            No subtasks.
          </div>
        ) : (
          <div className="space-y-1.5">
            {subtasks.map((sub) => (
              <div
                key={sub.id}
                className="flex items-center gap-2.5 rounded-lg px-2 py-1.5 transition-colors hover:bg-zinc-50 dark:hover:bg-white/[0.03]"
              >
                {sub.is_completed ? (
                  <span className="flex h-4.5 w-4.5 shrink-0 items-center justify-center rounded-full bg-indigo-600 text-white">
                    <CheckIcon />
                  </span>
                ) : (
                  <span className="h-4.5 w-4.5 shrink-0 rounded-full border-2 border-zinc-300 dark:border-white/20" />
                )}

                <span
                  className={`text-[13px] ${
                    sub.is_completed
                      ? 'text-zinc-400 line-through dark:text-zinc-500'
                      : 'text-zinc-700 dark:text-zinc-300'
                  }`}
                >
                  {sub.title}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Metadata */}
      <div>
        <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
          Metadata
        </p>

        <div className="overflow-hidden rounded-xl border border-zinc-200/60 dark:border-white/[0.05]">
          <MetaRow
            label="Created"
            value={`${formatDateTime(
              task.metadata?.created_at
            )} by ${getUserName(task.created_by)}`}
          />

          <MetaRow
            label="Updated"
            value={formatDateTime(task.metadata?.updated_at)}
          />

          <MetaRow
            label="Completed"
            value={
              task.metadata?.completed_at
                ? formatDateTime(task.metadata.completed_at)
                : 'Not yet completed'
            }
            isLast
          />
        </div>
      </div>
    </div>
  );
}

function MetaRow({ label, value, isLast }) {
  return (
    <div
      className={`flex items-center justify-between gap-3 px-3.5 py-2.5 ${
        isLast
          ? ''
          : 'border-b border-zinc-100 dark:border-white/[0.05]'
      }`}
    >
      <span className="text-[12px] text-zinc-400 dark:text-zinc-500">
        {label}
      </span>

      <span className="text-[12.5px] text-zinc-600 dark:text-zinc-400">
        {value}
      </span>
    </div>
  );
}

// ─── COMMENTS TAB ───────────────────────────────────────────────────────────

function CommentsTabContent({
  comments,
  isLoading,
  currentUserId,
  onEditComment,
  onDeleteComment,
}) {
  const [editingId, setEditingId] = useState(null);
  const [editDraft, setEditDraft] = useState('');
  const [savingId, setSavingId] = useState(null);

  if (isLoading) {
    return (
      <div className="space-y-4">
        {[1, 2, 3].map((idx) => (
          <div key={idx} className="flex items-start gap-3">
            <Skeleton className="h-8 w-8 shrink-0 rounded-full" />
            <div className="min-w-0 flex-1 space-y-2">
              <Skeleton className="h-3.5 w-32" />
              <Skeleton className="h-3 w-4/5" />
            </div>
          </div>
        ))}
      </div>
    );
  }

  if (comments.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-zinc-200/80 bg-zinc-50/50 px-4 py-10 text-center dark:border-white/[0.08] dark:bg-white/[0.02]">
        <p className="text-[13px] font-medium text-zinc-600 dark:text-zinc-300">
          No comments yet
        </p>
        <p className="mt-1 text-[12px] text-zinc-400 dark:text-zinc-500">
          Start the conversation about this task below.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {comments.map((comment) => {
        const authorName = getUserName(comment.author);
        const initials = getInitials(comment.author);
        const avatarUrl = getMediaUrl(comment.author?.avatar);
        const isAuthor = Boolean(
          currentUserId && String(comment.author?.id) === String(currentUserId)
        );
        const isEditingThis = editingId === comment.id;

        return (
          <div key={comment.id} className="group flex items-start gap-3">
            {avatarUrl ? (
              <img
                src={avatarUrl}
                alt={authorName}
                className="h-8 w-8 shrink-0 rounded-full object-cover"
              />
            ) : (
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-500 text-[10px] font-bold text-white">
                {initials}
              </span>
            )}

            <div className="min-w-0 flex-1">
              <div className="flex items-baseline gap-2">
                <span
                  className={`text-[13px] font-semibold ${
                    isAuthor
                      ? 'text-emerald-600 dark:text-emerald-400'
                      : 'text-zinc-800 dark:text-zinc-200'
                  }`}
                >
                  {authorName}
                </span>

                <span className="text-[11px] text-zinc-400 dark:text-zinc-500">
                  {formatDateTime(comment.created_at)}
                </span>

                {comment.edited_at && (
                  <span className="text-[11px] text-zinc-400 dark:text-zinc-500">
                    (edited)
                  </span>
                )}

                {isAuthor && !isEditingThis && (
                  <div className="ml-auto flex items-center gap-2 opacity-0 transition-opacity group-hover:opacity-100">
                    <button
                      type="button"
                      onClick={() => {
                        setEditingId(comment.id);
                        setEditDraft(comment.content);
                      }}
                      className="text-[11.5px] font-medium text-zinc-400 hover:text-zinc-700 dark:text-zinc-500 dark:hover:text-zinc-200"
                    >
                      Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => onDeleteComment(comment.id)}
                      className="text-[11.5px] font-medium text-zinc-400 hover:text-red-600 dark:text-zinc-500 dark:hover:text-red-400"
                    >
                      Delete
                    </button>
                  </div>
                )}
              </div>

              {isEditingThis ? (
                <div className="mt-1.5 space-y-2">
                  <textarea
                    rows={2}
                    value={editDraft}
                    onChange={(e) => setEditDraft(e.target.value)}
                    disabled={savingId === comment.id}
                    className="w-full resize-none rounded-xl border border-zinc-200 bg-white p-2.5 text-[13px] text-zinc-800 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-white/[0.1] dark:bg-white/[0.04] dark:text-zinc-200"
                  />
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={savingId === comment.id}
                      onClick={async () => {
                        setSavingId(comment.id);
                        const ok = await onEditComment(comment.id, editDraft);
                        setSavingId(null);
                        if (ok) setEditingId(null);
                      }}
                      className="rounded-lg bg-indigo-600 px-2.5 py-1 text-[11.5px] font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                    >
                      {savingId === comment.id ? 'Saving...' : 'Save'}
                    </button>
                    <button
                      type="button"
                      disabled={savingId === comment.id}
                      onClick={() => setEditingId(null)}
                      className="rounded-lg px-2.5 py-1 text-[11.5px] font-medium text-zinc-500 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-white/[0.06]"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <p className="mt-0.5 whitespace-pre-wrap text-[13.5px] leading-relaxed text-zinc-700 dark:text-zinc-300">
                  {comment.content}
                </p>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

function CommentComposer({ taskId, isSubmitting, onSubmit }) {
  const commentDraftKey = taskId ? `collabrix:draft:task-comment:${taskId}` : null;
  const [draft, setDraft] = useState(() => {
    const saved = readDraft(commentDraftKey);
    return typeof saved?.data?.content === 'string' ? saved.data.content : '';
  });

  useEffect(() => {
    const saved = readDraft(commentDraftKey);
    setDraft(typeof saved?.data?.content === 'string' ? saved.data.content : '');
  }, [commentDraftKey]);

  useEffect(() => {
    if (!commentDraftKey) return undefined;
    const timer = setTimeout(() => {
      if (draft.trim()) {
        writeDraft(commentDraftKey, { content: draft });
      } else {
        clearDraft(commentDraftKey);
      }
    }, 250);
    return () => clearTimeout(timer);
  }, [commentDraftKey, draft]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!draft.trim() || isSubmitting) return;
    const ok = await onSubmit(draft);
    if (ok) {
      setDraft('');
      clearDraft(commentDraftKey);
    }
  };

  return (
    <form
      onSubmit={handleSubmit}
      className="shrink-0 border-t border-zinc-200/70 bg-white/95 px-5 py-3.5 backdrop-blur-xl dark:border-white/[0.06] dark:bg-[#111218]/95 sm:px-6"
    >
      <div className="flex items-center gap-2">
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          disabled={isSubmitting}
          placeholder="Write a comment..."
          aria-label="Write a comment"
          className="h-10 flex-1 rounded-xl border border-zinc-200 bg-zinc-100/60 px-3.5 text-[13.5px] text-zinc-900 placeholder:text-zinc-400 focus:outline-none focus:ring-2 focus:ring-indigo-500/30 disabled:opacity-60 dark:border-white/[0.07] dark:bg-white/[0.04] dark:text-zinc-100 dark:placeholder:text-zinc-500 dark:focus:ring-indigo-400/30"
        />

        <button
          type="submit"
          disabled={isSubmitting || !draft.trim()}
          aria-label="Send comment"
          className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-violet-600 text-white shadow-[0_2px_8px_-2px_rgba(79,70,229,0.4)] transition-all hover:-translate-y-px hover:shadow-[0_4px_14px_-2px_rgba(79,70,229,0.5)] disabled:cursor-not-allowed disabled:opacity-50 dark:from-indigo-500 dark:to-violet-500"
        >
          <SendIcon />
        </button>
      </div>
    </form>
  );
}

// ─── FILES TAB ──────────────────────────────────────────────────────────────

function FilesTabContent() {
  return (
    <div className="space-y-2.5">
      {FILES.map((file) => {
        const type =
          FILE_TYPE_CONFIG[file.type] || FILE_TYPE_CONFIG.other;

        return (
          <div
            key={file.id}
            className="flex items-center gap-3 rounded-xl border border-zinc-200/70 bg-white/70 p-3 backdrop-blur-sm transition-colors hover:border-zinc-300/80 hover:bg-zinc-50/60 dark:border-white/[0.06] dark:bg-white/[0.025] dark:hover:border-white/[0.1] dark:hover:bg-white/[0.035]"
          >
            <span
              className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${type.bg} ${type.text}`}
            >
              {type.icon}
            </span>

            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] font-medium text-zinc-900 dark:text-zinc-100">
                {file.name}
              </p>

              <p className="mt-0.5 truncate text-[11.5px] text-zinc-400 dark:text-zinc-500">
                {file.size} &middot; {file.uploader} &middot; {file.date}
              </p>
            </div>

            <div className="flex shrink-0 items-center gap-0.5">
              <button
                type="button"
                aria-label={`View ${file.name}`}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-600 dark:text-zinc-500 dark:hover:bg-white/[0.06] dark:hover:text-zinc-300"
              >
                <EyeIcon />
              </button>

              <button
                type="button"
                aria-label={`Download ${file.name}`}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-600 dark:text-zinc-500 dark:hover:bg-white/[0.06] dark:hover:text-zinc-300"
              >
                <DownloadIcon />
              </button>

              <details className="relative">
                <summary
                  aria-label={`More actions for ${file.name}`}
                  className="flex h-8 w-8 list-none items-center justify-center rounded-lg text-zinc-400 transition-colors marker:content-none hover:bg-zinc-100 hover:text-zinc-600 dark:text-zinc-500 dark:hover:bg-white/[0.06] dark:hover:text-zinc-300 [&::-webkit-details-marker]:hidden"
                >
                  <MoreVerticalIcon />
                </summary>

                <div className="absolute right-0 top-[calc(100%+6px)] z-30 w-40 overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/95 shadow-[0_8px_30px_-8px_rgba(24,24,27,0.14)] backdrop-blur-xl dark:border-white/[0.06] dark:bg-[#111218]/95 dark:shadow-[0_20px_50px_-12px_rgba(0,0,0,0.55)]">
                  <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.06] to-transparent dark:via-white/[0.1]" />

                  <div className="py-1.5">
                    <div className="flex items-center px-4 py-2.5 text-left text-[13px] font-medium text-zinc-700 transition-colors hover:bg-zinc-50/80 dark:text-zinc-300 dark:hover:bg-white/[0.04]">
                      Rename
                    </div>

                    <div className="flex items-center px-4 py-2.5 text-left text-[13px] font-medium text-zinc-700 transition-colors hover:bg-zinc-50/80 dark:text-zinc-300 dark:hover:bg-white/[0.04]">
                      Copy Link
                    </div>
                  </div>

                  <div className="h-px bg-zinc-100 dark:bg-white/[0.05]" />

                  <div className="py-1.5">
                    <div className="flex items-center px-4 py-2.5 text-left text-[13px] font-medium text-zinc-700 transition-colors hover:bg-red-50 hover:text-red-600 dark:text-zinc-300 dark:hover:bg-red-500/10 dark:hover:text-red-400">
                      Delete
                    </div>
                  </div>
                </div>
              </details>
            </div>
          </div>
        );
      })}
    </div>
  );
}

// ─── ICONS ─────────────────────────────────────────────────────────────────

function CloseIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="18" y1="6" x2="6" y2="18" />
      <line x1="6" y1="6" x2="18" y2="18" />
    </svg>
  );
}

function MoreHorizontalIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="5" cy="12" r="1.5" fill="currentColor" stroke="none" />
      <circle cx="12" cy="12" r="1.5" fill="currentColor" stroke="none" />
      <circle cx="19" cy="12" r="1.5" fill="currentColor" stroke="none" />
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

function BuildingIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="4" y="2" width="16" height="20" rx="1" />
      <line x1="9" y1="6" x2="9" y2="6.01" />
      <line x1="15" y1="6" x2="15" y2="6.01" />
      <line x1="9" y1="10" x2="9" y2="10.01" />
      <line x1="15" y1="10" x2="15" y2="10.01" />
      <line x1="9" y1="18" x2="15" y2="18" />
    </svg>
  );
}

function FolderIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2v11Z" />
    </svg>
  );
}

function UserIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
      <circle cx="12" cy="7" r="4" />
    </svg>
  );
}

function CalendarIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="4" width="18" height="18" rx="2" />
      <line x1="16" y1="2" x2="16" y2="6" />
      <line x1="8" y1="2" x2="8" y2="6" />
      <line x1="3" y1="10" x2="21" y2="10" />
    </svg>
  );
}

function FlagIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z" />
      <line x1="4" y1="22" x2="4" y2="15" />
    </svg>
  );
}

function LinkIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
      <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
    </svg>
  );
}

function CheckIcon() {
  return (
    <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12" />
    </svg>
  );
}

function PaperclipIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.83-2.83l8.49-8.48" />
    </svg>
  );
}

function SmileIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <path d="M8 14s1.5 2 4 2 4-2 4-2" />
      <line x1="9" y1="9" x2="9.01" y2="9" />
      <line x1="15" y1="9" x2="15.01" y2="9" />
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

function EyeIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8Z" />
      <circle cx="12" cy="12" r="3" />
    </svg>
  );
}

function DownloadIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <polyline points="7 10 12 15 17 10" />
      <line x1="12" y1="15" x2="12" y2="3" />
    </svg>
  );
}

function FileTextIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="16" y1="13" x2="8" y2="13" />
      <line x1="16" y1="17" x2="8" y2="17" />
    </svg>
  );
}

function ImageIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="3" width="18" height="18" rx="2" />
      <circle cx="8.5" cy="8.5" r="1.5" />
      <polyline points="21 15 16 10 5 21" />
    </svg>
  );
}

function FileIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
      <polyline points="14 2 14 8 20 8" />
    </svg>
  );
}