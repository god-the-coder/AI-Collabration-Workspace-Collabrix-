import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import {
  getProjectMilestones,
  createMilestone,
  updateMilestone,
  deleteMilestone,
} from '../../../api/project.api';
import { extractApiError } from '../../../utils/apiError';
import ConfirmDialog from '../../../components/ui/ConfirmDialog';

/* ======================================================================
   components/Milestones.jsx
   Project milestones — create/edit/delete + task-completion progress
   for each milestone.
====================================================================== */

const STATUS_CONFIG = {
  PENDING: { label: 'Pending', cl: 'bg-zinc-100 text-zinc-600 dark:bg-white/[0.06] dark:text-zinc-300' },
  IN_PROGRESS: { label: 'In Progress', cl: 'bg-indigo-50 text-indigo-600 dark:bg-indigo-500/10 dark:text-indigo-400' },
  COMPLETED: { label: 'Completed', cl: 'bg-emerald-50 text-emerald-600 dark:bg-emerald-500/10 dark:text-emerald-400' },
};

function formatDueDate(dateStr) {
  if (!dateStr) return '';
  const date = new Date(`${dateStr}T00:00:00`);
  if (Number.isNaN(date.getTime())) return dateStr;
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
}

export default function Milestones({ projectId }) {
  const [milestones, setMilestones] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  const [formState, setFormState] = useState(null); // null | { mode: 'create' } | { mode: 'edit', milestone }
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(null);

  const fetchMilestones = async () => {
    if (!projectId) {
      setIsLoading(false);
      return;
    }

    try {
      setIsLoading(true);
      setError(null);

      const response = await getProjectMilestones(projectId);
      setMilestones(response.data ?? []);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load milestones.'));
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchMilestones();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId]);

  const handleSaved = (savedMilestone, mode) => {
    setMilestones((prev) => {
      if (mode === 'create') {
        return [...prev, savedMilestone].sort((a, b) => (a.due_date > b.due_date ? 1 : -1));
      }
      return prev.map((m) => (m.id === savedMilestone.id ? savedMilestone : m));
    });
    setFormState(null);
  };

  const handleDeleteConfirm = async () => {
    if (!deleteTarget) return;

    try {
      setIsDeleting(true);
      setDeleteError(null);

      await deleteMilestone(projectId, deleteTarget.id);

      setMilestones((prev) => prev.filter((m) => m.id !== deleteTarget.id));
      setDeleteTarget(null);
    } catch (err) {
      setDeleteError(extractApiError(err, 'Failed to delete milestone.'));
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <section>
      <div className="mb-4 flex items-center justify-between">
        <h2 className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-100">
          Milestones
        </h2>

        <button
          type="button"
          onClick={() => setFormState({ mode: 'create' })}
          className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-200/70 px-3 py-1.5 text-[12.5px] font-medium text-zinc-700 transition-colors hover:bg-zinc-100 dark:border-white/[0.08] dark:text-zinc-300 dark:hover:bg-white/[0.06]"
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
            <line x1="12" y1="5" x2="12" y2="19" />
            <line x1="5" y1="12" x2="19" y2="12" />
          </svg>
          Add Milestone
        </button>
      </div>

      <div className="relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 p-5 backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025] sm:p-6">
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />

        {isLoading && (
          <p className="text-[13px] text-zinc-500 dark:text-zinc-400">Loading milestones...</p>
        )}

        {!isLoading && error && (
          <p className="text-[13px] text-red-500">{error}</p>
        )}

        {!isLoading && !error && milestones.length === 0 && (
          <p className="text-[13px] text-zinc-500 dark:text-zinc-400">
            No milestones yet. Add one to track major checkpoints for this project.
          </p>
        )}

        {!isLoading && !error && milestones.length > 0 && (
          <div className="space-y-4">
            {milestones.map((milestone) => {
              const statusCfg = STATUS_CONFIG[milestone.status] ?? STATUS_CONFIG.PENDING;
              const pct = milestone.tasks_count > 0
                ? Math.round((milestone.completed_tasks_count / milestone.tasks_count) * 100)
                : 0;

              return (
                <div
                  key={milestone.id}
                  className="rounded-xl border border-zinc-200/60 p-4 dark:border-white/[0.06]"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <p className="truncate text-[13.5px] font-semibold text-zinc-900 dark:text-zinc-100">
                          {milestone.title}
                        </p>
                        <span className={`shrink-0 rounded-full px-2 py-0.5 text-[10.5px] font-medium ${statusCfg.cl}`}>
                          {statusCfg.label}
                        </span>
                      </div>

                      {milestone.description && (
                        <p className="mt-1 text-[12.5px] text-zinc-500 dark:text-zinc-400">
                          {milestone.description}
                        </p>
                      )}

                      <p className="mt-1.5 text-[12px] text-zinc-400 dark:text-zinc-500">
                        Due {formatDueDate(milestone.due_date)} &middot; {milestone.completed_tasks_count}/{milestone.tasks_count} tasks done
                      </p>
                    </div>

                    <div className="flex shrink-0 items-center gap-1">
                      <button
                        type="button"
                        onClick={() => setFormState({ mode: 'edit', milestone })}
                        className="rounded-lg p-1.5 text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-white/[0.06] dark:hover:text-zinc-200"
                        aria-label="Edit milestone"
                      >
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                          <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
                        </svg>
                      </button>

                      <button
                        type="button"
                        onClick={() => { setDeleteTarget(milestone); setDeleteError(null); }}
                        className="rounded-lg p-1.5 text-zinc-400 transition-colors hover:bg-red-50 hover:text-red-500 dark:hover:bg-red-500/10 dark:hover:text-red-400"
                        aria-label="Delete milestone"
                      >
                        <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                          <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" />
                          <path d="M10 11v6M14 11v6" />
                        </svg>
                      </button>
                    </div>
                  </div>

                  <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-zinc-100 dark:bg-white/[0.06]">
                    <div
                      className="h-full rounded-full bg-indigo-500 transition-all duration-500"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {formState && (
        <MilestoneFormModal
          projectId={projectId}
          mode={formState.mode}
          milestone={formState.milestone}
          onClose={() => setFormState(null)}
          onSaved={(saved) => handleSaved(saved, formState.mode)}
        />
      )}

      <ConfirmDialog
        open={!!deleteTarget}
        title={`Delete "${deleteTarget?.title}"?`}
        message={deleteError || "This can't be undone. Tasks linked to this milestone must be unassigned first."}
        confirmLabel="Delete"
        variant="danger"
        isLoading={isDeleting}
        onConfirm={handleDeleteConfirm}
        onCancel={() => { setDeleteTarget(null); setDeleteError(null); }}
      />
    </section>
  );
}

function MilestoneFormModal({ projectId, mode, milestone, onClose, onSaved }) {
  const [title, setTitle] = useState(milestone?.title ?? '');
  const [description, setDescription] = useState(milestone?.description ?? '');
  const [dueDate, setDueDate] = useState(milestone?.due_date ?? '');
  const [statusVal, setStatusVal] = useState(milestone?.status ?? 'PENDING');
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    const handler = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', handler);
    document.body.style.overflow = 'hidden';
    return () => {
      document.removeEventListener('keydown', handler);
      document.body.style.overflow = '';
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!title.trim() || !dueDate) {
      setError('Title and due date are required.');
      return;
    }

    const payload = {
      title: title.trim(),
      description: description.trim(),
      due_date: dueDate,
      status: statusVal,
    };

    try {
      setIsSaving(true);
      setError(null);

      const response = mode === 'create'
        ? await createMilestone(projectId, payload)
        : await updateMilestone(projectId, milestone.id, payload);

      onSaved(response.data);
    } catch (err) {
      setError(extractApiError(err, 'Failed to save milestone.'));
    } finally {
      setIsSaving(false);
    }
  };

  return createPortal(
    <>
      <div
        className="fixed inset-0 z-[9998]"
        style={{ backgroundColor: 'rgba(0,0,0,0.50)', backdropFilter: 'blur(4px)' }}
        onClick={onClose}
      />

      <div className="fixed inset-0 z-[9999] flex items-center justify-center p-4 pointer-events-none">
        <div
          className="pointer-events-auto w-full max-w-[420px] rounded-2xl border border-zinc-200/70 bg-white p-6 shadow-[0_32px_64px_-16px_rgba(0,0,0,0.35)] dark:border-white/[0.08] dark:bg-[#18181b]"
          role="dialog"
          aria-modal="true"
        >
          <p className="text-[15px] font-semibold text-zinc-900 dark:text-zinc-50">
            {mode === 'create' ? 'Add Milestone' : 'Edit Milestone'}
          </p>

          <form onSubmit={handleSubmit} className="mt-4 space-y-3.5">
            <div>
              <label htmlFor="milestone-title" className="mb-1 block text-[12.5px] font-medium text-zinc-600 dark:text-zinc-300">
                Title
              </label>
              <input
                id="milestone-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-lg border border-zinc-200 bg-white px-3 py-2 text-[13px] text-zinc-900 outline-none focus:border-indigo-400 dark:border-white/[0.08] dark:bg-white/[0.03] dark:text-zinc-100"
                placeholder="e.g. Beta Launch"
              />
            </div>

            <div>
              <label htmlFor="milestone-description" className="mb-1 block text-[12.5px] font-medium text-zinc-600 dark:text-zinc-300">
                Description
              </label>
              <textarea
                id="milestone-description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={2}
                className="w-full resize-none rounded-lg border border-zinc-200 bg-white px-3 py-2 text-[13px] text-zinc-900 outline-none focus:border-indigo-400 dark:border-white/[0.08] dark:bg-white/[0.03] dark:text-zinc-100"
                placeholder="Optional"
              />
            </div>

            <div className="flex gap-3">
              <div className="flex-1">
                <label htmlFor="milestone-due-date" className="mb-1 block text-[12.5px] font-medium text-zinc-600 dark:text-zinc-300">
                  Due Date
                </label>
                <input
                  id="milestone-due-date"
                  type="date"
                  value={dueDate}
                  onChange={(e) => setDueDate(e.target.value)}
                  className="w-full rounded-lg border border-zinc-200 bg-white px-3 py-2 text-[13px] text-zinc-900 outline-none focus:border-indigo-400 dark:border-white/[0.08] dark:bg-white/[0.03] dark:text-zinc-100"
                />
              </div>

              <div className="flex-1">
                <label htmlFor="milestone-status" className="mb-1 block text-[12.5px] font-medium text-zinc-600 dark:text-zinc-300">
                  Status
                </label>
                <select
                  id="milestone-status"
                  value={statusVal}
                  onChange={(e) => setStatusVal(e.target.value)}
                  className="w-full rounded-lg border border-zinc-200 bg-white px-3 py-2 text-[13px] text-zinc-900 outline-none focus:border-indigo-400 dark:border-white/[0.08] dark:bg-white/[0.03] dark:text-zinc-100"
                >
                  <option value="PENDING">Pending</option>
                  <option value="IN_PROGRESS">In Progress</option>
                  <option value="COMPLETED">Completed</option>
                </select>
              </div>
            </div>

            {error && <p className="text-[12.5px] text-red-500">{error}</p>}

            <div className="mt-5 flex items-center justify-end gap-2.5">
              <button
                type="button"
                onClick={onClose}
                disabled={isSaving}
                className="rounded-xl border border-zinc-200/70 px-4 py-2 text-[13px] font-medium text-zinc-700 transition-colors hover:bg-zinc-100 disabled:opacity-50 dark:border-white/[0.08] dark:text-zinc-300 dark:hover:bg-white/[0.06]"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isSaving}
                className="rounded-xl bg-indigo-600 px-4 py-2 text-[13px] font-semibold text-white shadow-sm transition-colors hover:bg-indigo-700 disabled:opacity-50"
              >
                {isSaving ? 'Saving...' : mode === 'create' ? 'Add Milestone' : 'Save Changes'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </>,
    document.body
  );
}
