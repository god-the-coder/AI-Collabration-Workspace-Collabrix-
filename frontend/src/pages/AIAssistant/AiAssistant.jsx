import { useEffect, useMemo, useRef, useState } from "react";
import { getConversations } from "../../api/communication.api";
import {
  createAIConversation,
  createConversationSummary,
  getAIConversationMessages,
  getAIConversations,
  getAIStatus,
  getConversationSummaries,
  sendAIConversationMessage,
} from "../../api/aiAssistant.api";
import { globalWS } from "../../api/workspace.api";
import { extractApiError } from "../../utils/apiError";

const SUGGESTED_PROMPTS = [
  "Summarize my active projects",
  "What tasks are due soon?",
  "Show me high-priority tasks",
];

export default function AIAssistant() {
  const [workspaces, setWorkspaces] = useState([]);
  const [workspaceId, setWorkspaceId] = useState("");
  const [conversations, setConversations] = useState([]);
  const [selectedConversationId, setSelectedConversationId] = useState("");
  const [messages, setMessages] = useState([]);
  const [loadingConversationId, setLoadingConversationId] = useState("");
  const [draft, setDraft] = useState("");
  const [isConfigured, setIsConfigured] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState("");
  const [summaryOpen, setSummaryOpen] = useState(false);
  const [sourceConversations, setSourceConversations] = useState([]);
  const [sourceConversationId, setSourceConversationId] = useState("");
  const [summaries, setSummaries] = useState([]);
  const [isLoadingSummaries, setIsLoadingSummaries] = useState(false);
  const [isGeneratingSummary, setIsGeneratingSummary] = useState(false);
  const [summaryError, setSummaryError] = useState("");
  const [summaryNotice, setSummaryNotice] = useState("");
  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  const workspaceConversations = useMemo(
    () => conversations.filter((conversation) => conversation.workspace?.id === workspaceId),
    [conversations, workspaceId],
  );
  const activeConversation = workspaceConversations.find(
    (conversation) => conversation.id === selectedConversationId,
  );

  useEffect(() => {
    let active = true;
    Promise.all([globalWS(), getAIConversations(), getAIStatus()])
      .then(([workspaceResponse, conversationResponse, statusResponse]) => {
        if (!active) return;
        const nextWorkspaces = workspaceResponse.data?.workspaces || [];
        const nextConversations = Array.isArray(conversationResponse.data)
          ? conversationResponse.data
          : [];
        setWorkspaces(nextWorkspaces);
        setConversations(nextConversations);
        setIsConfigured(Boolean(statusResponse.data?.configured));
        const initialWorkspace =
          nextConversations[0]?.workspace?.id || nextWorkspaces[0]?.id || "";
        setWorkspaceId(initialWorkspace);
        const initialConversation = nextConversations.find(
          (conversation) => conversation.workspace?.id === initialWorkspace,
        );
        setSelectedConversationId(initialConversation?.id || "");
        setLoadingConversationId(initialConversation?.id || "");
      })
      .catch((requestError) => {
        if (active) setError(extractApiError(requestError, "Unable to load the AI assistant."));
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedConversationId) return undefined;
    let active = true;
    getAIConversationMessages(selectedConversationId)
      .then((response) => {
        if (active) setMessages(Array.isArray(response.data) ? response.data : []);
      })
      .catch((requestError) => {
        if (active) setError(extractApiError(requestError, "Unable to load this AI conversation."));
      })
      .finally(() => {
        if (active) setLoadingConversationId("");
      });
    return () => {
      active = false;
    };
  }, [selectedConversationId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending]);

  const handleWorkspaceChange = (nextWorkspaceId) => {
    setWorkspaceId(nextWorkspaceId);
    const firstConversation = conversations.find(
      (conversation) => conversation.workspace?.id === nextWorkspaceId,
    );
    setSelectedConversationId(firstConversation?.id || "");
    setLoadingConversationId(firstConversation?.id || "");
    setMessages([]);
    setDraft("");
    setError("");
  };

  const handleNewConversation = async () => {
    if (!workspaceId) return;
    setError("");
    try {
      const response = await createAIConversation(workspaceId);
      const conversation = response.data;
      setConversations((current) => [conversation, ...current]);
      setSelectedConversationId(conversation.id);
      setLoadingConversationId(conversation.id);
      setMessages([]);
      setDraft("");
      inputRef.current?.focus();
    } catch (requestError) {
      setError(extractApiError(requestError, "Unable to start an AI conversation."));
    }
  };

  const handleSend = async (event) => {
    event.preventDefault();
    const content = draft.trim();
    if (!content || !selectedConversationId || isSending || !isConfigured) return;
    setDraft("");
    setError("");
    setIsSending(true);
    try {
      const response = await sendAIConversationMessage(selectedConversationId, content);
      const { user_message: userMessage, assistant_message: assistantMessage } = response.data;
      setMessages((current) => [...current, userMessage, assistantMessage]);
      setConversations((current) =>
        current.map((conversation) =>
          conversation.id === selectedConversationId
            ? {
                ...conversation,
                name: conversation.name === "New AI chat" ? content.slice(0, 32) : conversation.name,
                latest_message: assistantMessage,
                updated_at: assistantMessage.created_at,
              }
            : conversation,
        ),
      );
    } catch (requestError) {
      setDraft(content);
      setError(extractApiError(requestError, "The AI response could not be generated."));
    } finally {
      setIsSending(false);
    }
  };

  const openSummaryPanel = async () => {
    setSummaryOpen(true);
    setSummaryError("");
    setSummaryNotice("");
    try {
      const response = await getConversations();
      const visible = (Array.isArray(response.data) ? response.data : []).filter(
        (conversation) =>
          conversation.workspace?.id === workspaceId &&
          ["GENERAL", "PROJECT", "DIRECT"].includes(conversation.conversation_type),
      );
      setSourceConversations(visible);
      const currentSource = visible[0]?.id || "";
      setSourceConversationId(currentSource);
      if (currentSource) await loadSummaries(currentSource);
      else setSummaries([]);
    } catch (requestError) {
      setSummaryError(extractApiError(requestError, "Unable to load workspace chats."));
    }
  };

  const loadSummaries = async (conversationId) => {
    setIsLoadingSummaries(true);
    setSummaryError("");
    try {
      const response = await getConversationSummaries(conversationId);
      setSummaries(Array.isArray(response.data) ? response.data : []);
    } catch (requestError) {
      setSummaryError(extractApiError(requestError, "Unable to load saved summaries."));
    } finally {
      setIsLoadingSummaries(false);
    }
  };

  const handleSourceChange = async (conversationId) => {
    setSourceConversationId(conversationId);
    setSummaries([]);
    if (conversationId) await loadSummaries(conversationId);
  };

  const handleGenerateSummary = async () => {
    if (!sourceConversationId || !isConfigured || isGeneratingSummary) return;
    setIsGeneratingSummary(true);
    setSummaryError("");
    setSummaryNotice("");
    try {
      const response = await createConversationSummary(sourceConversationId);
      setSummaries((current) => [response.data, ...current]);
      setSummaryNotice("Summary generated and saved.");
    } catch (requestError) {
      setSummaryError(extractApiError(requestError, "Unable to summarize this conversation."));
    } finally {
      setIsGeneratingSummary(false);
    }
  };

  return (
    <div className="flex overflow-hidden bg-[#F5F5F4] dark:bg-[#0B0C10]" style={{ height: "calc(100vh - 3.5rem)" }}>
      <aside className="flex w-72 shrink-0 flex-col border-r border-zinc-200/70 bg-white/70 dark:border-white/[0.06] dark:bg-[#111218]/70">
        <div className="border-b border-zinc-200/70 p-4 dark:border-white/[0.06]">
          <label className="mb-2 block text-[11px] font-medium uppercase tracking-wide text-zinc-500 dark:text-zinc-400">
            Workspace
          </label>
          <select
            aria-label="Select workspace"
            value={workspaceId}
            onChange={(event) => handleWorkspaceChange(event.target.value)}
            disabled={!workspaces.length}
            className="h-9 w-full rounded-lg border border-zinc-200 bg-white px-2.5 text-[12px] text-zinc-800 outline-none focus:ring-2 focus:ring-indigo-500/30 dark:border-white/[0.08] dark:bg-white/[0.04] dark:text-zinc-100"
          >
            {workspaces.length ? (
              workspaces.map((workspace) => (
                <option key={workspace.id} value={workspace.id}>{workspace.name}</option>
              ))
            ) : (
              <option value="">No workspaces</option>
            )}
          </select>
          <button
            type="button"
            onClick={handleNewConversation}
            disabled={!workspaceId || isLoading}
            className="mt-3 flex h-9 w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 text-[12px] font-medium text-white transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <PlusIcon /> New AI conversation
          </button>
          <button
            type="button"
            onClick={openSummaryPanel}
            disabled={!workspaceId || !isConfigured}
            className="mt-2 h-9 w-full rounded-lg border border-zinc-200 text-[12px] font-medium text-zinc-600 transition-colors hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-white/[0.08] dark:text-zinc-300 dark:hover:bg-white/[0.04]"
          >
            Summarize a team chat
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          <p className="px-2 py-2 text-[10px] font-semibold uppercase tracking-wide text-zinc-400 dark:text-zinc-500">
            AI conversations
          </p>
          {isLoading ? (
            <p className="px-3 py-5 text-center text-[12px] text-zinc-500">Loading…</p>
          ) : workspaceConversations.length ? (
            workspaceConversations.map((conversation) => (
              <button
                type="button"
                key={conversation.id}
                onClick={() => {
                  setSelectedConversationId(conversation.id);
                  setLoadingConversationId(conversation.id);
                  setMessages([]);
                  setError("");
                }}
                className={`mb-1 w-full rounded-lg px-3 py-2.5 text-left text-[12px] transition-colors ${
                  conversation.id === selectedConversationId
                    ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-500/10 dark:text-indigo-300"
                    : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-white/[0.04]"
                }`}
              >
                <span className="block truncate font-medium">{conversation.name}</span>
                <span className="mt-1 block truncate text-[10px] opacity-70">
                  {conversation.latest_message?.content || "No messages yet"}
                </span>
              </button>
            ))
          ) : (
            <p className="px-3 py-5 text-center text-[11px] leading-relaxed text-zinc-500">
              Start a conversation to ask about workspace projects and tasks.
            </p>
          )}
        </div>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex shrink-0 items-center gap-3 border-b border-zinc-200/70 bg-white/80 px-5 py-3 dark:border-white/[0.06] dark:bg-[#111218]/80">
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-500 text-white">
            <SparkleIcon />
          </div>
          <div className="min-w-0">
            <h1 className="text-[14px] font-semibold text-zinc-900 dark:text-zinc-100">
              {activeConversation?.name || "AI Assistant"}
            </h1>
            <p className="text-[11px] text-zinc-500 dark:text-zinc-400">
              {workspaces.find((workspace) => workspace.id === workspaceId)?.name || "Workspace assistant"}
            </p>
          </div>
          <span className="ml-auto hidden max-w-sm text-right text-[10px] leading-relaxed text-zinc-400 dark:text-zinc-500 sm:block">
            Prompts and authorized workspace context are sent to your configured AI provider.
          </span>
        </header>

        {!isConfigured && (
          <div role="status" className="border-b border-amber-200 bg-amber-50 px-5 py-2.5 text-[12px] text-amber-800 dark:border-amber-500/20 dark:bg-amber-500/10 dark:text-amber-200">
            AI is not configured. Set <code>OPENAI_API_KEY</code> in the backend environment to enable responses and summaries.
          </div>
        )}
        {error && (
          <div role="alert" className="border-b border-red-200 bg-red-50 px-5 py-2.5 text-[12px] text-red-700 dark:border-red-500/20 dark:bg-red-500/10 dark:text-red-300">
            {error}
          </div>
        )}

        <section className="flex-1 overflow-y-auto">
          <div className="mx-auto flex min-h-full w-full max-w-3xl flex-col px-4 py-6 sm:px-6">
            {Boolean(selectedConversationId) && loadingConversationId === selectedConversationId ? (
              <p className="m-auto text-[13px] text-zinc-500">Loading conversation…</p>
            ) : messages.length ? (
              <div className="flex flex-col gap-5">
                {messages.map((message) => (
                  <AIChatMessage key={message.id} message={message} />
                ))}
                {isSending && (
                  <div className="flex items-center gap-2 text-[12px] text-zinc-500">
                    <SparkleIcon /> Thinking…
                  </div>
                )}
              </div>
            ) : (
              <div className="m-auto w-full max-w-xl text-center">
                <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-violet-500 text-white">
                  <SparkleIcon />
                </div>
                <h2 className="text-[20px] font-semibold tracking-tight text-zinc-900 dark:text-zinc-50">
                  {workspaceId ? "How can I help with your work?" : "Choose a workspace"}
                </h2>
                <p className="mx-auto mt-2 max-w-md text-[13px] leading-relaxed text-zinc-500 dark:text-zinc-400">
                  Answers can use workspace projects and tasks you are authorized to see. You can also generate a saved summary from a team chat.
                </p>
                {workspaceId && (
                  <div className="mt-6 grid gap-2 sm:grid-cols-3">
                    {SUGGESTED_PROMPTS.map((prompt) => (
                      <button
                        key={prompt}
                        type="button"
                        onClick={() => {
                          setDraft(prompt);
                          inputRef.current?.focus();
                        }}
                        className="rounded-xl border border-zinc-200 bg-white/80 px-3 py-3 text-left text-[11px] font-medium text-zinc-600 transition-colors hover:border-indigo-300 hover:text-indigo-700 dark:border-white/[0.07] dark:bg-white/[0.03] dark:text-zinc-300 dark:hover:text-indigo-300"
                      >
                        {prompt}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )}
            <div ref={bottomRef} />
          </div>
        </section>

        <form onSubmit={handleSend} className="shrink-0 border-t border-zinc-200/70 bg-white/75 px-4 py-4 dark:border-white/[0.06] dark:bg-[#111218]/75 sm:px-6">
          <div className="mx-auto max-w-3xl">
            <div className="flex items-end gap-2 rounded-2xl border border-zinc-200 bg-white p-2 shadow-sm focus-within:ring-2 focus-within:ring-indigo-500/20 dark:border-white/[0.08] dark:bg-white/[0.04]">
              <textarea
                ref={inputRef}
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    event.currentTarget.form?.requestSubmit();
                  }
                }}
                disabled={!selectedConversationId || !isConfigured || isSending}
                rows={1}
                maxLength={4000}
                placeholder={
                  !workspaceId
                    ? "Join a workspace to use the AI assistant"
                    : !isConfigured
                      ? "Configure the AI provider to start chatting"
                      : selectedConversationId
                        ? "Ask about your workspace…"
                        : "Start a new AI conversation to begin"
                }
                aria-label="Message the AI assistant"
                className="max-h-36 min-h-10 flex-1 resize-y bg-transparent px-2 py-2 text-[13px] text-zinc-800 outline-none placeholder:text-zinc-400 disabled:cursor-not-allowed dark:text-zinc-100 dark:placeholder:text-zinc-500"
              />
              <button
                type="submit"
                disabled={!draft.trim() || !selectedConversationId || !isConfigured || isSending}
                aria-label="Send message"
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white transition-colors hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <SendIcon />
              </button>
            </div>
            <p className="mt-2 text-center text-[10px] text-zinc-400 dark:text-zinc-500">
              AI can make mistakes. Verify important workspace details.
            </p>
          </div>
        </form>
      </main>

      {summaryOpen && (
        <SummaryDialog
          conversations={sourceConversations}
          selectedConversationId={sourceConversationId}
          summaries={summaries}
          isLoading={isLoadingSummaries}
          isGenerating={isGeneratingSummary}
          error={summaryError}
          notice={summaryNotice}
          isConfigured={isConfigured}
          onClose={() => setSummaryOpen(false)}
          onSelect={handleSourceChange}
          onGenerate={handleGenerateSummary}
        />
      )}
    </div>
  );
}

function AIChatMessage({ message }) {
  const isUser = message.role === "USER";
  return (
    <div className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}>
      {!isUser && (
        <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-violet-500 text-white">
          <SparkleIcon />
        </div>
      )}
      <div className={`max-w-[85%] ${isUser ? "order-first" : ""}`}>
        <div className={`rounded-2xl px-4 py-3 ${isUser ? "rounded-br-sm bg-indigo-600 text-white dark:bg-indigo-500" : "rounded-tl-sm border border-zinc-200/70 bg-white/80 text-zinc-700 dark:border-white/[0.06] dark:bg-white/[0.04] dark:text-zinc-200"}`}>
          <p className="whitespace-pre-wrap break-words text-[13px] leading-relaxed">{message.content}</p>
        </div>
        <p className={`mt-1 text-[10px] text-zinc-400 ${isUser ? "text-right" : ""}`}>
          {message.role === "USER" ? "You" : "AI"} · {formatTime(message.created_at)}
        </p>
      </div>
      {isUser && (
        <div className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-zinc-200 text-[10px] font-semibold text-zinc-600 dark:bg-white/[0.08] dark:text-zinc-300">
          You
        </div>
      )}
    </div>
  );
}

function SummaryDialog({
  conversations,
  selectedConversationId,
  summaries,
  isLoading,
  isGenerating,
  error,
  notice,
  isConfigured,
  onClose,
  onSelect,
  onGenerate,
}) {
  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key === "Escape" && !isGenerating) onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isGenerating, onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !isGenerating) onClose();
      }}
    >
      <div role="dialog" aria-modal="true" aria-labelledby="summary-title" className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-zinc-200 bg-white p-5 shadow-2xl dark:border-white/[0.08] dark:bg-[#171820]">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id="summary-title" className="text-[16px] font-semibold text-zinc-900 dark:text-zinc-100">Team chat summaries</h2>
            <p className="mt-1 text-[12px] text-zinc-500 dark:text-zinc-400">
              Summaries use messages you can access, omit deleted messages, and are saved for you.
            </p>
          </div>
          <button type="button" onClick={onClose} disabled={isGenerating} aria-label="Close summaries" className="rounded-lg px-2 py-1 text-zinc-400 hover:bg-zinc-100 dark:hover:bg-white/[0.06]">×</button>
        </div>

        {conversations.length > 0 ? (
          <div className="mt-4 flex flex-col gap-2 sm:flex-row">
            <select
              value={selectedConversationId}
              onChange={(event) => onSelect(event.target.value)}
              aria-label="Choose a team conversation"
              className="h-10 min-w-0 flex-1 rounded-xl border border-zinc-200 bg-white px-3 text-[12px] text-zinc-800 dark:border-white/[0.08] dark:bg-white/[0.04] dark:text-zinc-100"
            >
              {conversations.map((conversation) => (
                <option key={conversation.id} value={conversation.id}>
                  {getSourceTitle(conversation)}
                </option>
              ))}
            </select>
            <button type="button" onClick={onGenerate} disabled={!selectedConversationId || !isConfigured || isGenerating} className="h-10 shrink-0 rounded-xl bg-indigo-600 px-4 text-[12px] font-medium text-white hover:bg-indigo-700 disabled:opacity-50">
              {isGenerating ? "Summarizing…" : "Generate summary"}
            </button>
          </div>
        ) : (
          <p className="mt-5 rounded-xl bg-zinc-50 px-4 py-6 text-center text-[12px] text-zinc-500 dark:bg-white/[0.04] dark:text-zinc-400">
            No team conversations are available in this workspace.
          </p>
        )}
        {error && <p role="alert" className="mt-3 text-[12px] text-red-600 dark:text-red-400">{error}</p>}
        {notice && <p role="status" className="mt-3 text-[12px] text-emerald-700 dark:text-emerald-400">{notice}</p>}
        {!isConfigured && <p className="mt-3 text-[11px] text-amber-700 dark:text-amber-300">Configure OPENAI_API_KEY on the backend to generate summaries.</p>}

        <div className="mt-5 flex flex-col gap-3">
          {isLoading ? (
            <p className="py-5 text-center text-[12px] text-zinc-500">Loading saved summaries…</p>
          ) : summaries.length ? (
            summaries.map((summary) => (
              <article key={summary.id} className="rounded-xl border border-zinc-200/70 bg-zinc-50/70 p-4 dark:border-white/[0.06] dark:bg-white/[0.025]">
                <p className="whitespace-pre-wrap text-[13px] leading-relaxed text-zinc-700 dark:text-zinc-200">{summary.content}</p>
                <p className="mt-3 text-[10px] text-zinc-400">Saved {formatTime(summary.created_at)}</p>
              </article>
            ))
          ) : selectedConversationId && !isLoading ? (
            <p className="py-5 text-center text-[12px] text-zinc-500">No saved summaries yet.</p>
          ) : null}
        </div>
      </div>
    </div>
  );
}

function getSourceTitle(conversation) {
  if (conversation.conversation_type === "PROJECT") {
    return `${conversation.project?.name || conversation.name} · Project`;
  }
  if (conversation.conversation_type === "DIRECT") {
    return `${conversation.direct_user?.username || "Direct message"} · Direct`;
  }
  return `${conversation.workspace?.name || conversation.name} · General`;
}

function formatTime(value) {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? ""
    : date.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

function SparkleIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Z" />
      <path d="m19 16 .8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z" />
    </svg>
  );
}

function PlusIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
      <line x1="12" y1="5" x2="12" y2="19" />
      <line x1="5" y1="12" x2="19" y2="12" />
    </svg>
  );
}

function SendIcon() {
  return (
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="m22 2-7 20-4-9-9-4Z" />
      <path d="M22 2 11 13" />
    </svg>
  );
}
