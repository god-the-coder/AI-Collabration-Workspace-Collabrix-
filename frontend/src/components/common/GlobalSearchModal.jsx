import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { globalSearch } from "../../api/search.api";
import { getRecentItems, QUICK_NAV_COMMANDS } from "../../lib/navigationHistory";
import { flattenSearchResults } from "../../lib/searchHelpers";
import { extractApiError } from "../../utils/apiError";
import { Skeleton } from "../ui/Skeleton";

const CATEGORIES = [
  { id: "all", label: "All" },
  { id: "tasks", label: "Tasks" },
  { id: "projects", label: "Projects" },
  { id: "workspaces", label: "Workspaces" },
  { id: "users", label: "People" },
];

export default function GlobalSearchModal({ isOpen, onClose }) {
  const navigate = useNavigate();
  const inputRef = useRef(null);

  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [data, setData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [activeIndex, setActiveIndex] = useState(0);
  const [retryTick, setRetryTick] = useState(0);

  useEffect(() => {
    if (!isOpen) return undefined;
    const timer = setTimeout(() => inputRef.current?.focus(), 20);
    return () => clearTimeout(timer);
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const trimmed = query.trim();
    if (!trimmed) {
      return undefined;
    }

    const controller = new AbortController();
    const timer = setTimeout(async () => {
      setIsLoading(true);
      setError(null);
      try {
        const res = await globalSearch({
          q: trimmed,
          type: category,
          limit: 8,
          signal: controller.signal,
        });
        setData(res.data);
        setActiveIndex(0);
      } catch (err) {
        if (err?.name === "CanceledError" || err?.code === "ERR_CANCELED") {
          return;
        }
        setError(extractApiError(err, "Search failed. Please try again."));
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      }
    }, 250);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [isOpen, query, category, retryTick]);

  const handleQueryChange = (next) => {
    setQuery(next);
    if (!next.trim()) {
      setData(null);
      setError(null);
      setIsLoading(false);
    }
  };

  const flatItems = useMemo(() => {
    if (query.trim()) {
      return flattenSearchResults(data?.results);
    }
    const kindByCategory = {
      tasks: "task",
      projects: "project",
      workspaces: "workspace",
      users: "user",
    };
    const targetKind = kindByCategory[category];
    const recent = getRecentItems(4).filter((r) => !targetKind || r.kind === targetKind);
    const seen = new Set(recent.map((r) => r.to));
    const commands = QUICK_NAV_COMMANDS.filter((c) => {
      if (seen.has(c.to)) return false;
      if (category === "all") return true;
      if (category === "tasks") return c.to === "/tasks";
      if (category === "projects") return c.to === "/projects";
      if (category === "workspaces") return c.to === "/workspaces";
      return false;
    });
    return [...recent, ...commands];
  }, [query, data, category]);

  const handleSelect = (item) => {
    if (!item?.to) return;
    onClose();
    navigate(item.to);
  };

  const handleKeyDown = (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      onClose();
      return;
    }
    if (flatItems.length === 0) return;

    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((prev) => (prev + 1) % flatItems.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) => (prev - 1 + flatItems.length) % flatItems.length);
    } else if (e.key === "Enter") {
      e.preventDefault();
      handleSelect(flatItems[activeIndex]);
    }
  };

  if (!isOpen) return null;

  return (
    <div
      onClick={onClose}
      className="fixed inset-0 z-50 flex items-start justify-center bg-zinc-900/40 px-4 pt-[10vh] backdrop-blur-sm dark:bg-black/60"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Global search"
        onClick={(e) => e.stopPropagation()}
        onKeyDown={handleKeyDown}
        className="w-full max-w-2xl overflow-hidden rounded-2xl border border-zinc-200/80 bg-white shadow-2xl dark:border-white/[0.08] dark:bg-[#111218]"
      >
        {/* Search input */}
        <div className="flex items-center gap-3 border-b border-zinc-200/70 px-4 py-3 dark:border-white/[0.06]">
          <svg
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            className="shrink-0 text-zinc-400"
          >
            <circle cx="11" cy="11" r="8" />
            <line x1="21" y1="21" x2="16.65" y2="16.65" />
          </svg>
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => handleQueryChange(e.target.value)}
            placeholder="Search workspaces, projects, tasks, or people..."
            className="w-full bg-transparent text-[14px] text-zinc-900 placeholder:text-zinc-400 focus:outline-none dark:text-zinc-100 dark:placeholder:text-zinc-500"
          />
          {query && (
            <button
              type="button"
              onClick={() => handleQueryChange("")}
              className="rounded-md px-2 py-0.5 text-[11px] font-medium text-zinc-500 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-white/[0.06]"
            >
              Clear
            </button>
          )}
          <kbd className="rounded-md border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 text-[10px] font-medium text-zinc-400 dark:border-white/[0.08] dark:bg-white/[0.04]">
            ESC
          </kbd>
        </div>

        {/* Category filters */}
        <div className="flex items-center gap-1.5 border-b border-zinc-200/70 px-4 py-2 dark:border-white/[0.06]">
          {CATEGORIES.map((cat) => {
            const count =
              cat.id === "all" ? data?.counts?.total : data?.counts?.[cat.id];
            const active = category === cat.id;
            return (
              <button
                key={cat.id}
                type="button"
                onClick={() => {
                  setCategory(cat.id);
                  setActiveIndex(0);
                }}
                className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[12px] font-medium transition-colors ${
                  active
                    ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300"
                    : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-white/[0.05]"
                }`}
              >
                <span>{cat.label}</span>
                {typeof count === "number" && query.trim() && (
                  <span className="rounded-full bg-black/5 px-1.5 text-[10px] dark:bg-white/10">
                    {count}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {/* Results & Command Palette */}
        <div className="max-h-[55vh] overflow-y-auto p-2">
          {!query.trim() ? (
            <div>
              <p className="px-3 pb-1.5 pt-1 text-[11px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
                Quick Navigation &amp; Recent
              </p>
              {flatItems.length === 0 ? (
                <p className="px-3 py-6 text-center text-[13px] text-zinc-500 dark:text-zinc-400">
                  Type to search {category === "users" ? "people" : category}...
                </p>
              ) : (
              <ul className="space-y-1">
                {flatItems.map((item, idx) => {
                  const isSelected = idx === activeIndex;
                  return (
                    <li key={item.id}>
                      <button
                        type="button"
                        onMouseEnter={() => setActiveIndex(idx)}
                        onClick={() => handleSelect(item)}
                        className={`flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2 text-left transition-colors ${
                          isSelected
                            ? "bg-indigo-50/80 dark:bg-indigo-500/15"
                            : "hover:bg-zinc-50 dark:hover:bg-white/[0.04]"
                        }`}
                      >
                        <div className="min-w-0">
                          <p className="truncate text-[13px] font-medium text-zinc-900 dark:text-zinc-100">
                            {item.title}
                          </p>
                          {item.subtitle && (
                            <p className="truncate text-[11.5px] text-zinc-500 dark:text-zinc-400">
                              {item.subtitle}
                            </p>
                          )}
                        </div>
                        <kbd className="shrink-0 rounded-md border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 text-[10px] font-medium text-zinc-500 dark:border-white/[0.08] dark:bg-white/[0.04] dark:text-zinc-400">
                          {item.badge}
                        </kbd>
                      </button>
                    </li>
                  );
                })}
              </ul>
              )}
            </div>
          ) : isLoading ? (
            <div className="space-y-2 p-2">
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="flex items-center justify-between rounded-xl p-2.5">
                  <div className="space-y-1.5">
                    <Skeleton className="h-3.5 w-48" />
                    <Skeleton className="h-3 w-32" />
                  </div>
                  <Skeleton className="h-5 w-16 rounded-full" />
                </div>
              ))}
            </div>
          ) : error ? (
            <div className="flex flex-col items-center gap-2 px-4 py-8 text-center">
              <p className="text-[13px] text-red-500 dark:text-red-400">{error}</p>
              <button
                type="button"
                onClick={() => setRetryTick((t) => t + 1)}
                className="rounded-lg bg-zinc-100 px-3 py-1.5 text-[12px] font-medium text-zinc-700 hover:bg-zinc-200 dark:bg-white/[0.06] dark:text-zinc-200"
              >
                Retry
              </button>
            </div>
          ) : flatItems.length === 0 ? (
            <p className="px-3 py-8 text-center text-[13px] text-zinc-500 dark:text-zinc-400">
              No results found for &ldquo;{query.trim()}&rdquo;.
            </p>
          ) : (
            <ul className="space-y-1">
              {flatItems.map((item, idx) => {
                const isSelected = idx === activeIndex;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      onMouseEnter={() => setActiveIndex(idx)}
                      onClick={() => handleSelect(item)}
                      className={`flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2.5 text-left transition-colors ${
                        isSelected
                          ? "bg-indigo-50/80 dark:bg-indigo-500/15"
                          : "hover:bg-zinc-50 dark:hover:bg-white/[0.04]"
                      }`}
                    >
                      <div className="min-w-0">
                        <p className="truncate text-[13.5px] font-medium text-zinc-900 dark:text-zinc-100">
                          {item.title}
                        </p>
                        {item.subtitle && (
                          <p className="truncate text-[11.5px] text-zinc-500 dark:text-zinc-400">
                            {item.subtitle}
                          </p>
                        )}
                      </div>
                      <span className="shrink-0 rounded-full bg-zinc-100 px-2 py-0.5 text-[10px] font-semibold tracking-wide text-zinc-600 dark:bg-white/[0.07] dark:text-zinc-300">
                        {item.badge}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
