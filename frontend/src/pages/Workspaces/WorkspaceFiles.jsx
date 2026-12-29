import React, { useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import {
  getWorkspaceFiles,
  uploadWorkspaceFile,
  getFileDownloadUrl,
  renameFile,
  deleteFile,
} from '../../api/file.api';
import { validateUploadFile } from '../../lib/fileValidation';
import { extractApiError } from '../../utils/apiError';
import { timeAgo } from '../../utils/formatDate';
import SearchInput from '../../components/common/SearchInput';
import ConfirmDialog from '../../components/ui/ConfirmDialog';

/* ======================================================================
   WorkspaceFiles.jsx
   Rendered inside <DashboardLayout><Outlet /></DashboardLayout>.
   Real workspace file library — upload, search, sort, rename, download,
   delete — backed by the /v1/workspaces/<id>/files/ and /v1/files/<id>/
   endpoints.
====================================================================== */

const FILE_TYPE_CONFIG = {
  IMAGE:    { label: 'Images',    bg: 'bg-violet-50 dark:bg-violet-500/10', text: 'text-violet-500 dark:text-violet-400', icon: <ImageIcon /> },
  DOCUMENT: { label: 'Documents', bg: 'bg-indigo-50 dark:bg-indigo-500/10', text: 'text-indigo-500 dark:text-indigo-400', icon: <FileTextIcon /> },
  VIDEO:    { label: 'Videos',    bg: 'bg-rose-50   dark:bg-rose-500/10',   text: 'text-rose-500   dark:text-rose-400',   icon: <VideoIcon /> },
  AUDIO:    { label: 'Audio',     bg: 'bg-amber-50  dark:bg-amber-500/10',  text: 'text-amber-500  dark:text-amber-400',  icon: <MusicIcon /> },
  ARCHIVE:  { label: 'Archives',  bg: 'bg-cyan-50   dark:bg-cyan-500/10',   text: 'text-cyan-500   dark:text-cyan-400',   icon: <ArchiveIcon /> },
  OTHER:    { label: 'Other',     bg: 'bg-zinc-100  dark:bg-white/[0.06]',  text: 'text-zinc-500   dark:text-zinc-400',   icon: <FileIcon /> },
};

const FILE_TYPE_FILTERS = ['All Types', 'IMAGE', 'DOCUMENT', 'VIDEO', 'AUDIO', 'ARCHIVE', 'OTHER'];
const SORT_OPTIONS = ['Newest', 'Oldest', 'Largest', 'Smallest', 'A-Z'];

function formatFileSize(bytes) {
  if (!bytes && bytes !== 0) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// ─── MAIN COMPONENT ────────────────────────────────────────────────────────

export default function WorkspaceFiles() {
  const { workspaceId } = useParams();

  const [files, setFiles] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  const [searchQuery, setSearchQuery] = useState('');
  const [typeFilter, setTypeFilter] = useState('All Types');
  const [sortBy, setSortBy] = useState('Newest');

  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [uploadError, setUploadError] = useState(null);
  const [failedFile, setFailedFile] = useState(null);
  const fileInputRef = useRef(null);

  const fetchFiles = async () => {
    try {
      setIsLoading(true);
      setError(null);
      const resp = await getWorkspaceFiles(workspaceId);
      setFiles(resp.data?.results ?? []);
    } catch (err) {
      setError(extractApiError(err, 'Failed to load files.'));
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (workspaceId) fetchFiles();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workspaceId]);

  const handleFileSelect = async (selected) => {
    if (!selected) return;

    const validation = validateUploadFile(selected);
    if (!validation.valid) {
      setUploadError(validation.error);
      setFailedFile(null);
      if (fileInputRef.current) fileInputRef.current.value = '';
      return;
    }

    setIsUploading(true);
    setUploadProgress(0);
    setUploadError(null);
    setFailedFile(null);
    try {
      const resp = await uploadWorkspaceFile(workspaceId, selected, {
        onUploadProgress: (evt) => {
          if (evt.total) {
            setUploadProgress(Math.round((evt.loaded * 100) / evt.total));
          }
        },
      });
      setFiles((prev) => {
        const withoutDup = prev.filter((f) => f.id !== resp.data.id);
        return [resp.data, ...withoutDup];
      });
    } catch (err) {
      setUploadError(extractApiError(err, 'Failed to upload file.'));
      setFailedFile(selected);
    } finally {
      setIsUploading(false);
      setUploadProgress(0);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleRenamed = (fileId, newFile) => {
    setFiles((prev) => prev.map((f) => (f.id === fileId ? newFile : f)));
  };

  const handleDeleted = (fileId) => {
    setFiles((prev) => prev.filter((f) => f.id !== fileId));
  };

  // ── Search / filter / sort ─────────────────────────────────────────────
  const visibleFiles = files
    .filter((f) => {
      if (typeFilter !== 'All Types' && f.file_type !== typeFilter) return false;
      const q = searchQuery.trim().toLowerCase();
      if (!q) return true;
      return f.original_name?.toLowerCase().includes(q);
    })
    .sort((a, b) => {
      switch (sortBy) {
        case 'Oldest':
          return new Date(a.created_at) - new Date(b.created_at);
        case 'Largest':
          return b.file_size - a.file_size;
        case 'Smallest':
          return a.file_size - b.file_size;
        case 'A-Z':
          return a.original_name.localeCompare(b.original_name);
        case 'Newest':
        default:
          return new Date(b.created_at) - new Date(a.created_at);
      }
    });

  return (
    <div className="mx-auto max-w-[1200px] px-6 py-6 lg:px-8">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-[22px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-50 sm:text-[24px]">
            Workspace Files
          </h1>
          <p className="mt-1 text-[13.5px] text-zinc-500 dark:text-zinc-400">
            Access and manage files shared across this workspace.
          </p>
        </div>

        <input
          ref={fileInputRef}
          type="file"
          className="hidden"
          onChange={(e) => handleFileSelect(e.target.files?.[0] || null)}
        />
        <button
          type="button"
          onClick={() => fileInputRef.current?.click()}
          disabled={isUploading}
          className="group/btn relative shrink-0 overflow-hidden rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-2.5 text-[13px] font-semibold text-white shadow-[0_2px_12px_-3px_rgba(79,70,229,0.35)] transition-all duration-200 hover:-translate-y-px hover:shadow-[0_6px_20px_-4px_rgba(79,70,229,0.45)] focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/40 active:translate-y-0 active:scale-[0.985] disabled:cursor-not-allowed disabled:opacity-60 dark:from-indigo-500 dark:to-violet-500 dark:focus-visible:ring-indigo-400/40"
        >
          <span className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/12 to-transparent transition-transform duration-700 group-hover/btn:translate-x-full" />
          <span className="relative flex items-center gap-1.5">
            <UploadIcon />
            {isUploading ? `Uploading… ${uploadProgress}%` : 'Upload Files'}
          </span>
        </button>
      </div>

      {isUploading && (
        <div className="mt-3 overflow-hidden rounded-full bg-zinc-200/80 dark:bg-white/[0.08]">
          <div
            className="h-1.5 rounded-full bg-gradient-to-r from-indigo-500 to-violet-500 transition-all duration-150"
            style={{ width: `${Math.max(5, uploadProgress)}%` }}
          />
        </div>
      )}

      {uploadError && (
        <div className="mt-3 flex items-center gap-3 text-[13px] text-red-500">
          <span>{uploadError}</span>
          {failedFile && !isUploading && (
            <button
              type="button"
              onClick={() => handleFileSelect(failedFile)}
              className="rounded-lg bg-red-50 px-2.5 py-1 text-[12px] font-semibold text-red-600 hover:bg-red-100 dark:bg-red-500/10 dark:text-red-400"
            >
              Retry
            </button>
          )}
        </div>
      )}

      {/* Toolbar */}
      <div className="mt-6 flex flex-col gap-2.5 sm:flex-row sm:flex-wrap sm:items-center">
        <SearchInput
          value={searchQuery}
          onChange={setSearchQuery}
          placeholder="Search files..."
          className="sm:w-56"
        />

        <ToolbarSelect label="Type" value={typeFilter} onChange={setTypeFilter} options={FILE_TYPE_FILTERS} />
        <ToolbarSelect label="Sort" value={sortBy} onChange={setSortBy} options={SORT_OPTIONS} />
      </div>

      {/* Files list or empty state */}
      <div className="mt-6 pb-8">
        {isLoading ? (
          <div className="rounded-2xl border border-zinc-200/70 bg-white/70 px-4 py-16 text-center text-[13px] text-zinc-400 dark:border-white/[0.06] dark:bg-white/[0.025] dark:text-zinc-500">
            Loading files...
          </div>
        ) : error ? (
          <div className="rounded-2xl border border-red-200/70 bg-red-50/50 px-4 py-16 text-center text-[13px] text-red-600 dark:border-red-500/10 dark:bg-red-500/5 dark:text-red-400">
            {error}
          </div>
        ) : visibleFiles.length === 0 ? (
          <EmptyState
            hasFiles={files.length > 0}
            onUploadClick={() => fileInputRef.current?.click()}
          />
        ) : (
          <FilesList files={visibleFiles} onRenamed={handleRenamed} onDeleted={handleDeleted} />
        )}
      </div>
    </div>
  );
}

// ─── TOOLBAR SELECT ─────────────────────────────────────────────────────────

function ToolbarSelect({ label, value, onChange, options }) {
  return (
    <div className="flex h-9 shrink-0 items-center gap-2 rounded-xl border border-zinc-200 bg-white px-3.5 text-[12.5px] font-medium text-zinc-700 dark:border-white/[0.07] dark:bg-white/[0.03] dark:text-zinc-300">
      <span className="text-zinc-400 dark:text-zinc-500">{label}:</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="bg-transparent text-zinc-700 focus:outline-none dark:text-zinc-300 [&>option]:text-zinc-900"
      >
        {options.map((opt) => (
          <option key={opt} value={opt}>{opt}</option>
        ))}
      </select>
    </div>
  );
}

// ─── FILES LIST ─────────────────────────────────────────────────────────────

function FilesList({ files, onRenamed, onDeleted }) {
  return (
    <div className="flex flex-col gap-2.5">
      {files.map((file) => (
        <FileRow key={file.id} file={file} onRenamed={onRenamed} onDeleted={onDeleted} />
      ))}
    </div>
  );
}

function FileRow({ file, onRenamed, onDeleted }) {
  const type = FILE_TYPE_CONFIG[file.file_type] || FILE_TYPE_CONFIG.OTHER;

  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isRenaming, setIsRenaming] = useState(false);
  const [nameDraft, setNameDraft] = useState(file.original_name);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [rowError, setRowError] = useState(null);
  const menuRef = useRef(null);

  useEffect(() => {
    function handlePointerDown(e) {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setIsMenuOpen(false);
      }
    }
    document.addEventListener('mousedown', handlePointerDown);
    return () => document.removeEventListener('mousedown', handlePointerDown);
  }, []);

  const commitRename = async () => {
    const trimmed = nameDraft.trim();
    if (!trimmed || trimmed === file.original_name) {
      setNameDraft(file.original_name);
      setIsRenaming(false);
      return;
    }

    try {
      const resp = await renameFile(file.id, trimmed);
      onRenamed(file.id, resp.data);
      setIsRenaming(false);
    } catch (err) {
      setRowError(extractApiError(err, 'Failed to rename file.'));
      setNameDraft(file.original_name);
      setIsRenaming(false);
    }
  };

  const handleDelete = async () => {
    setIsDeleting(true);
    try {
      await deleteFile(file.id);
      onDeleted(file.id);
    } catch (err) {
      setRowError(extractApiError(err, 'Failed to delete file.'));
      setShowDeleteConfirm(false);
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className="group flex flex-col gap-3 rounded-2xl border border-zinc-200/70 bg-white/70 p-4 backdrop-blur-sm transition-colors duration-200 hover:border-zinc-300/80 hover:bg-zinc-50/60 dark:border-white/[0.06] dark:bg-white/[0.025] dark:hover:border-white/[0.1] dark:hover:bg-white/[0.035] sm:grid sm:grid-cols-[minmax(0,1fr)_170px_120px_120px] sm:items-center sm:gap-4">
      {/* File info */}
      <div className="flex min-w-0 items-center gap-3">
        {file.file_type === 'IMAGE' && file.url ? (
          <img
            src={file.url}
            alt={file.original_name}
            loading="lazy"
            className="h-10 w-10 shrink-0 rounded-xl border border-zinc-200/70 object-cover dark:border-white/[0.08]"
          />
        ) : (
          <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${type.bg} ${type.text}`}>
            {type.icon}
          </span>
        )}
        <div className="min-w-0 flex-1">
          {isRenaming ? (
            <input
              autoFocus
              value={nameDraft}
              onChange={(e) => setNameDraft(e.target.value)}
              onBlur={commitRename}
              onKeyDown={(e) => {
                if (e.key === 'Enter') commitRename();
                if (e.key === 'Escape') { setNameDraft(file.original_name); setIsRenaming(false); }
              }}
              className="w-full rounded-lg border border-indigo-300 bg-white px-2 py-1 text-[13.5px] font-medium text-zinc-900 focus:outline-none dark:border-indigo-500/40 dark:bg-white/[0.06] dark:text-zinc-100"
            />
          ) : (
            <p className="truncate text-[13.5px] font-medium text-zinc-900 dark:text-zinc-100">
              {file.original_name}
            </p>
          )}
          <p className="mt-0.5 text-[11.5px] text-zinc-400 dark:text-zinc-500">
            {(file.extension || '').toUpperCase()} &middot; {formatFileSize(file.file_size)}
          </p>
          {rowError && (
            <p className="mt-0.5 text-[11.5px] text-red-500">{rowError}</p>
          )}
        </div>
      </div>

      {/* Uploaded by */}
      <div className="flex items-center gap-2 pl-[52px] sm:pl-0">
        <span className="text-[11px] font-medium uppercase tracking-wider text-zinc-400 dark:text-zinc-500 sm:hidden">
          Uploaded by
        </span>
        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-indigo-500 text-[9px] font-bold text-white">
          {file.uploaded_by?.initials || '??'}
        </span>
        <span className="truncate text-[12.5px] text-zinc-600 dark:text-zinc-400">
          {file.uploaded_by?.username || 'Unknown'}
        </span>
      </div>

      {/* Uploaded date */}
      <div className="flex items-center gap-2 pl-[52px] sm:pl-0">
        <span className="text-[11px] font-medium uppercase tracking-wider text-zinc-400 dark:text-zinc-500 sm:hidden">
          Uploaded
        </span>
        <span className="text-[12.5px] text-zinc-500 dark:text-zinc-400">{timeAgo(file.created_at)}</span>
      </div>

      {/* Actions */}
      <div className="flex items-center justify-end gap-1 pl-[52px] opacity-80 transition-opacity group-hover:opacity-100 sm:pl-0">
        <a
          href={file.url}
          target="_blank"
          rel="noreferrer"
          aria-label={`View ${file.original_name}`}
          className="flex h-8 w-8 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-600 dark:text-zinc-500 dark:hover:bg-white/[0.06] dark:hover:text-zinc-300"
        >
          <EyeIcon />
        </a>
        <a
          href={getFileDownloadUrl(file.id)}
          download={file.original_name}
          aria-label={`Download ${file.original_name}`}
          className="flex h-8 w-8 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-600 dark:text-zinc-500 dark:hover:bg-white/[0.06] dark:hover:text-zinc-300"
        >
          <DownloadIcon />
        </a>

        <div ref={menuRef} className="relative">
          <button
            type="button"
            onClick={() => setIsMenuOpen((p) => !p)}
            aria-label={`More actions for ${file.original_name}`}
            className="flex h-8 w-8 items-center justify-center rounded-lg text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-600 dark:text-zinc-500 dark:hover:bg-white/[0.06] dark:hover:text-zinc-300"
          >
            <MoreVerticalIcon />
          </button>

          {isMenuOpen && (
            <div className="absolute right-0 top-[calc(100%+6px)] z-30 w-40 overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/95 shadow-[0_8px_30px_-8px_rgba(24,24,27,0.14)] backdrop-blur-xl dark:border-white/[0.06] dark:bg-[#111218]/95 dark:shadow-[0_20px_50px_-12px_rgba(0,0,0,0.55)]">
              <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.06] to-transparent dark:via-white/[0.1]" />
              <div className="py-1.5">
                <button
                  type="button"
                  onClick={() => { setIsMenuOpen(false); setIsRenaming(true); }}
                  className="flex w-full items-center px-4 py-2.5 text-left text-[13px] font-medium text-zinc-700 transition-colors hover:bg-zinc-50/80 dark:text-zinc-300 dark:hover:bg-white/[0.04]"
                >
                  Rename
                </button>
              </div>
              <div className="h-px bg-zinc-100 dark:bg-white/[0.05]" />
              <div className="py-1.5">
                <button
                  type="button"
                  onClick={() => { setIsMenuOpen(false); setShowDeleteConfirm(true); }}
                  className="flex w-full items-center px-4 py-2.5 text-left text-[13px] font-medium text-red-600 transition-colors hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-500/10"
                >
                  Delete
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={showDeleteConfirm}
        title="Delete this file?"
        message={`"${file.original_name}" will be permanently removed.`}
        confirmLabel="Delete"
        variant="danger"
        isLoading={isDeleting}
        onConfirm={handleDelete}
        onCancel={() => setShowDeleteConfirm(false)}
      />
    </div>
  );
}

// ─── EMPTY STATE ───────────────────────────────────────────────────────────

function EmptyState({ hasFiles, onUploadClick }) {
  return (
    <div className="relative overflow-hidden rounded-2xl border border-zinc-200/70 bg-white/70 px-6 py-16 text-center backdrop-blur-sm dark:border-white/[0.06] dark:bg-white/[0.025]">
      <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-zinc-900/[0.04] to-transparent dark:via-white/[0.06]" />

      <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-zinc-100 text-zinc-400 dark:bg-white/[0.05] dark:text-zinc-500">
        <FolderOpenIcon />
      </div>

      <p className="text-[15px] font-semibold text-zinc-700 dark:text-zinc-300">
        {hasFiles ? 'No files match your filters' : 'No files uploaded yet'}
      </p>
      <p className="mx-auto mt-1.5 max-w-sm text-[13px] leading-relaxed text-zinc-400 dark:text-zinc-500">
        {hasFiles
          ? 'Try a different search term or type filter.'
          : 'Upload documents, images and other files to collaborate with your team.'}
      </p>

      {!hasFiles && (
        <button
          type="button"
          onClick={onUploadClick}
          className="group/btn relative mt-6 inline-flex items-center gap-1.5 overflow-hidden rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 px-4 py-2.5 text-[13px] font-semibold text-white shadow-[0_2px_12px_-3px_rgba(79,70,229,0.35)] transition-all duration-200 hover:-translate-y-px hover:shadow-[0_6px_20px_-4px_rgba(79,70,229,0.45)] focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/40 active:translate-y-0 active:scale-[0.985] dark:from-indigo-500 dark:to-violet-500 dark:focus-visible:ring-indigo-400/40"
        >
          <span className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/12 to-transparent transition-transform duration-700 group-hover/btn:translate-x-full" />
          <span className="relative flex items-center gap-1.5">
            <UploadIcon />
            Upload Files
          </span>
        </button>
      )}
    </div>
  );
}

// ─── ICONS ─────────────────────────────────────────────────────────────────

function UploadIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
      <polyline points="17 8 12 3 7 8" />
      <line x1="12" y1="3" x2="12" y2="15" />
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

function MoreVerticalIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="5" r="1.5" fill="currentColor" stroke="none" />
      <circle cx="12" cy="12" r="1.5" fill="currentColor" stroke="none" />
      <circle cx="12" cy="19" r="1.5" fill="currentColor" stroke="none" />
    </svg>
  );
}

function FileTextIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="16" y1="13" x2="8" y2="13" />
      <line x1="16" y1="17" x2="8" y2="17" />
    </svg>
  );
}

function ImageIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="3" width="18" height="18" rx="2" />
      <circle cx="8.5" cy="8.5" r="1.5" />
      <polyline points="21 15 16 10 5 21" />
    </svg>
  );
}

function VideoIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <polygon points="23 7 16 12 23 17 23 7" />
      <rect x="1" y="5" width="15" height="14" rx="2" />
    </svg>
  );
}

function MusicIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 18V5l12-2v13" />
      <circle cx="6" cy="18" r="3" />
      <circle cx="18" cy="16" r="3" />
    </svg>
  );
}

function ArchiveIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="21 8 21 21 3 21 3 8" />
      <rect x="1" y="3" width="22" height="5" rx="1" />
      <line x1="10" y1="12" x2="14" y2="12" />
    </svg>
  );
}

function FileIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
      <polyline points="14 2 14 8 20 8" />
    </svg>
  );
}

function FolderOpenIcon() {
  return (
    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2v2" />
      <path d="M2 13l2.5-5h15l2.5 5" />
    </svg>
  );
}
