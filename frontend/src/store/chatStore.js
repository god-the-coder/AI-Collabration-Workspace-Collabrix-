import { create } from "zustand";
import useAuthStore from "./authStore";

import {
  createDirectConversation as createDirectConversationRequest,
  deleteConversationMessage,
  getConversationMessages,
  getConversations,
  markConversationRead,
  sendConversationMessage,
  toggleMessageReaction,
  togglePinMessage,
  updateConversationMessage,
} from "../api/communication.api";

const getCursor = (url) => {
  if (!url) return null;
  try {
    return new URL(url, window.location.origin).searchParams.get("cursor");
  } catch {
    return null;
  }
};

const toChronological = (messages) => [...messages].reverse();

const mergeUniqueById = (existing, incoming, prepend = false) => {
  const seen = new Set(existing.map((msg) => msg.id));
  const uniqueIncoming = incoming.filter((msg) => !seen.has(msg.id));
  return prepend
    ? [...uniqueIncoming, ...existing]
    : [...existing, ...uniqueIncoming];
};

const syncLatestMessage = (conversations, conversationId, message) =>
  conversations.map((conversation) =>
    conversation.id === conversationId &&
    conversation.latest_message?.id === message.id
      ? { ...conversation, latest_message: message }
      : conversation,
  );

const sortConversationsByActivity = (conversations) =>
  [...conversations].sort((a, b) => {
    const aTime = new Date(a.latest_message?.created_at || a.created_at || 0).getTime();
    const bTime = new Date(b.latest_message?.created_at || b.created_at || 0).getTime();
    return bTime - aTime;
  });

const PRESENCE_TIMEOUT_MS = 75_000;
const TYPING_TIMEOUT_MS = 5_000;
const presenceTimers = new Map();
const typingTimers = new Map();

let latestMessagesRequestId = 0;

const useChatStore = create((set, get) => ({
  conversations: [],
  selectedConversationId: null,
  messagesByConversation: {},
  nextCursorByConversation: {},
  isLoadingConversations: false,
  isLoadingMessages: false,
  isLoadingOlderByConversation: {},
  isSending: false,
  socketStatus: "idle",
  typingByConversation: {},
  onlineUserIds: {},
  error: null,

  clearError: () => set({ error: null }),
  setSocketStatus: (socketStatus) => set({ socketStatus }),

  fetchConversations: async () => {
    set({ isLoadingConversations: true, error: null });
    try {
      const response = await getConversations();
      const conversations = Array.isArray(response.data) ? response.data : [];
      set({ conversations });
      return conversations;
    } catch (error) {
      set({ error: error.response?.data || error });
      throw error;
    } finally {
      set({ isLoadingConversations: false });
    }
  },

  createDirectConversation: async (workspaceId, recipientId) => {
    set({ error: null });
    try {
      const response = await createDirectConversationRequest(
        workspaceId,
        recipientId,
      );
      const conversation = response.data;
      set((state) => ({
        conversations: sortConversationsByActivity([
          conversation,
          ...state.conversations.filter((item) => item.id !== conversation.id),
        ]),
        selectedConversationId: conversation.id,
      }));
      return conversation;
    } catch (error) {
      set({ error: error.response?.data || error });
      throw error;
    }
  },

  selectConversation: (conversationId) => {
    set({ selectedConversationId: conversationId, error: null });
  },

  fetchMessages: async (conversationId) => {
    const requestId = ++latestMessagesRequestId;
    set({ isLoadingMessages: true, error: null });
    try {
      const response = await getConversationMessages(conversationId);
      const payload = response.data || {};
      const newestFirst = payload.results || payload;
      const messages = Array.isArray(newestFirst) ? toChronological(newestFirst) : [];

      if (requestId !== latestMessagesRequestId) {
        return messages;
      }

      set((state) => ({
        messagesByConversation: {
          ...state.messagesByConversation,
          [conversationId]: messages,
        },
        nextCursorByConversation: {
          ...state.nextCursorByConversation,
          [conversationId]: getCursor(payload.next),
        },
      }));
      return messages;
    } catch (error) {
      if (requestId === latestMessagesRequestId) {
        set({ error: error.response?.data || error });
      }
      throw error;
    } finally {
      if (requestId === latestMessagesRequestId) {
        set({ isLoadingMessages: false });
      }
    }
  },

  loadOlderMessages: async (conversationId) => {
    const state = get();
    const cursor = state.nextCursorByConversation[conversationId];
    if (!cursor || state.isLoadingOlderByConversation[conversationId]) return;

    set((prev) => ({
      isLoadingOlderByConversation: {
        ...prev.isLoadingOlderByConversation,
        [conversationId]: true,
      },
      error: null,
    }));

    try {
      const response = await getConversationMessages(conversationId, cursor);
      const payload = response.data || {};
      const olderMessages = Array.isArray(payload.results)
        ? toChronological(payload.results)
        : [];

      set((prev) => ({
        messagesByConversation: {
          ...prev.messagesByConversation,
          [conversationId]: mergeUniqueById(
            prev.messagesByConversation[conversationId] || [],
            olderMessages,
            true,
          ),
        },
        nextCursorByConversation: {
          ...prev.nextCursorByConversation,
          [conversationId]: getCursor(payload.next),
        },
      }));
    } catch (error) {
      set({ error: error.response?.data || error });
      throw error;
    } finally {
      set((prev) => ({
        isLoadingOlderByConversation: {
          ...prev.isLoadingOlderByConversation,
          [conversationId]: false,
        },
      }));
    }
  },

  sendMessage: async (conversationId, content, files = []) => {
    const tempId = `temp-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const currentUser = useAuthStore.getState().user;
    const optimisticMessage = {
      id: tempId,
      conversation: conversationId,
      content,
      sender: currentUser
        ? {
            id: currentUser.id,
            username: currentUser.username,
            avatar: currentUser.avatar || null,
            initials:
              currentUser.initials ||
              (currentUser.username || "U").slice(0, 2).toUpperCase(),
          }
        : null,
      attachments: [],
      reactions: [],
      created_at: new Date().toISOString(),
      is_deleted: false,
      _optimistic: true,
    };

    set((state) => ({
      isSending: true,
      error: null,
      messagesByConversation: {
        ...state.messagesByConversation,
        [conversationId]: [
          ...(state.messagesByConversation[conversationId] || []),
          optimisticMessage,
        ],
      },
      conversations: state.conversations.map((conversation) =>
        conversation.id === conversationId
          ? { ...conversation, latest_message: optimisticMessage }
          : conversation,
      ),
    }));

    try {
      const response = await sendConversationMessage(conversationId, content, files);
      const message = response.data;

      set((state) => {
        const withoutTemp = (state.messagesByConversation[conversationId] || []).filter(
          (msg) => msg.id !== tempId,
        );
        return {
          messagesByConversation: {
            ...state.messagesByConversation,
            [conversationId]: mergeUniqueById(withoutTemp, [message]),
          },
          conversations: state.conversations.map((conversation) =>
            conversation.id === conversationId
              ? { ...conversation, latest_message: message }
              : conversation,
          ),
        };
      });
      return message;
    } catch (error) {
      set((state) => ({
        error: error.response?.data || error,
        messagesByConversation: {
          ...state.messagesByConversation,
          [conversationId]: (state.messagesByConversation[conversationId] || []).filter(
            (msg) => msg.id !== tempId,
          ),
        },
      }));
      throw error;
    } finally {
      set({ isSending: false });
    }
  },

  updateMessage: async (conversationId, messageId, content) => {
    set({ error: null });
    try {
      const response = await updateConversationMessage(messageId, content);
      const message = response.data;
      set((state) => ({
        messagesByConversation: {
          ...state.messagesByConversation,
          [conversationId]: (state.messagesByConversation[conversationId] || []).map(
            (item) => (item.id === messageId ? message : item),
          ),
        },
        conversations: syncLatestMessage(
          state.conversations,
          conversationId,
          message,
        ),
      }));
      return message;
    } catch (error) {
      set({ error: error.response?.data || error });
      throw error;
    }
  },

  deleteMessage: async (conversationId, messageId) => {
    set({ error: null });
    try {
      const response = await deleteConversationMessage(messageId);
      const message = response.data;
      set((state) => ({
        messagesByConversation: {
          ...state.messagesByConversation,
          [conversationId]: (state.messagesByConversation[conversationId] || []).map(
            (item) => (item.id === messageId ? message : item),
          ),
        },
        conversations: syncLatestMessage(
          state.conversations,
          conversationId,
          message,
        ),
      }));
      return message;
    } catch (error) {
      set({ error: error.response?.data || error });
      throw error;
    }
  },

  toggleReaction: async (conversationId, messageId, reaction) => {
    set({ error: null });
    try {
      const response = await toggleMessageReaction(messageId, reaction);
      const message = response.data;
      set((state) => ({
        messagesByConversation: {
          ...state.messagesByConversation,
          [conversationId]: (state.messagesByConversation[conversationId] || []).map(
            (item) => (item.id === messageId ? message : item),
          ),
        },
        conversations: syncLatestMessage(
          state.conversations,
          conversationId,
          message,
        ),
      }));
      return message;
    } catch (error) {
      set({ error: error.response?.data || error });
      throw error;
    }
  },

  togglePin: async (conversationId, messageId) => {
    set({ error: null });
    try {
      const response = await togglePinMessage(messageId);
      const message = response.data;
      set((state) => ({
        messagesByConversation: {
          ...state.messagesByConversation,
          [conversationId]: (state.messagesByConversation[conversationId] || []).map(
            (item) => (item.id === messageId ? message : item),
          ),
        },
        conversations: syncLatestMessage(
          state.conversations,
          conversationId,
          message,
        ),
      }));
      return message;
    } catch (error) {
      set({ error: error.response?.data || error });
      throw error;
    }
  },

  markRead: async (conversationId) => {
    try {
      await markConversationRead(conversationId);
      set((state) => ({
        conversations: state.conversations.map((conversation) =>
          conversation.id === conversationId
            ? { ...conversation, unread_count: 0 }
            : conversation,
        ),
      }));
    } catch (error) {
      set({ error: error.response?.data || error });
      throw error;
    }
  },

  handleRealtimeEvent: (event, currentUserId) => {
    if (!event || !event.type) {
      return { shouldMarkRead: false };
    }

    if (event.type === "presence.snapshot") {
      presenceTimers.forEach((timer) => clearTimeout(timer));
      presenceTimers.clear();
      const online = {};
      (event.online_user_ids || []).forEach((id) => {
        const userId = String(id);
        online[userId] = true;
        presenceTimers.set(
          userId,
          setTimeout(() => {
            set((prev) => {
              const next = { ...prev.onlineUserIds };
              delete next[userId];
              return { onlineUserIds: next };
            });
            presenceTimers.delete(userId);
          }, PRESENCE_TIMEOUT_MS),
        );
      });
      set({ onlineUserIds: online });
      return { shouldMarkRead: false };
    }

    if (event.type === "presence.updated" && event.user_id) {
      const userId = String(event.user_id);
      clearTimeout(presenceTimers.get(userId));
      presenceTimers.delete(userId);
      if (event.is_online) {
        presenceTimers.set(
          userId,
          setTimeout(() => {
            set((prev) => {
              const next = { ...prev.onlineUserIds };
              delete next[userId];
              return { onlineUserIds: next };
            });
            presenceTimers.delete(userId);
          }, PRESENCE_TIMEOUT_MS),
        );
      }
      set((prev) => {
        const next = { ...prev.onlineUserIds };
        if (event.is_online) {
          next[userId] = true;
        } else {
          delete next[userId];
        }
        return { onlineUserIds: next };
      });
      return { shouldMarkRead: false };
    }

    if (event.type === "typing.updated" && event.conversation_id && event.user?.id) {
      const convId = event.conversation_id;
      const typingUser = {
        id: String(event.user.id),
        username: event.user.username || "Someone",
      };
      const typingKey = `${convId}:${typingUser.id}`;
      clearTimeout(typingTimers.get(typingKey));
      typingTimers.delete(typingKey);
      if (event.is_typing) {
        typingTimers.set(
          typingKey,
          setTimeout(() => {
            set((prev) => ({
              typingByConversation: {
                ...prev.typingByConversation,
                [convId]: (prev.typingByConversation[convId] || []).filter(
                  (user) => user.id !== typingUser.id,
                ),
              },
            }));
            typingTimers.delete(typingKey);
          }, TYPING_TIMEOUT_MS),
        );
      }
      set((prev) => {
        const existing = prev.typingByConversation[convId] || [];
        const filtered = existing.filter((u) => u.id !== typingUser.id);
        return {
          typingByConversation: {
            ...prev.typingByConversation,
            [convId]: event.is_typing ? [...filtered, typingUser] : filtered,
          },
        };
      });
      return { shouldMarkRead: false };
    }

    if (!event.conversation_id) {
      return { shouldMarkRead: false };
    }

    const { type, conversation_id: conversationId, message } = event;
    if (!message || !message.id) {
      return { shouldMarkRead: false };
    }

    if (type === "message.created") {
      const state = get();
      const existsInSidebar = state.conversations.some(
        (conversation) => conversation.id === conversationId,
      );

      if (!existsInSidebar) {
        get().fetchConversations().catch(() => {});
      }

      const isSelected = state.selectedConversationId === conversationId;
      const isFromOther = Boolean(
        currentUserId && message.sender?.id && message.sender.id !== currentUserId,
      );

      set((prev) => {
        const hasLoadedHistory = Object.prototype.hasOwnProperty.call(
          prev.messagesByConversation,
          conversationId,
        );
        const alreadyPresent =
          hasLoadedHistory &&
          prev.messagesByConversation[conversationId].some(
            (item) => item.id === message.id,
          );

        const nextMessagesByConversation = hasLoadedHistory
          ? {
              ...prev.messagesByConversation,
              [conversationId]: mergeUniqueById(
                prev.messagesByConversation[conversationId],
                [message],
              ),
            }
          : prev.messagesByConversation;

        const nextConversations = sortConversationsByActivity(
          prev.conversations.map((conversation) => {
            if (conversation.id !== conversationId) return conversation;
            const shouldIncrementUnread =
              !alreadyPresent && isFromOther && !isSelected;
            return {
              ...conversation,
              latest_message: message,
              unread_count: shouldIncrementUnread
                ? (conversation.unread_count || 0) + 1
                : conversation.unread_count,
            };
          }),
        );

        return {
          messagesByConversation: nextMessagesByConversation,
          conversations: nextConversations,
        };
      });

      return { shouldMarkRead: isFromOther && isSelected };
    }

    if (type === "message.updated" || type === "message.deleted") {
      set((prev) => {
        const hasLoadedHistory = Object.prototype.hasOwnProperty.call(
          prev.messagesByConversation,
          conversationId,
        );
        return {
          messagesByConversation: hasLoadedHistory
            ? {
                ...prev.messagesByConversation,
                [conversationId]: prev.messagesByConversation[conversationId].map(
                  (item) => (item.id === message.id ? message : item),
                ),
              }
            : prev.messagesByConversation,
          conversations: syncLatestMessage(
            prev.conversations,
            conversationId,
            message,
          ),
        };
      });
    }

    return { shouldMarkRead: false };
  },

  refetchActiveState: async () => {
    const selectedId = get().selectedConversationId;
    const tasks = [get().fetchConversations().catch(() => {})];
    if (selectedId) {
      tasks.push(get().fetchMessages(selectedId).catch(() => {}));
    }
    await Promise.all(tasks);
  },
}));

export default useChatStore;
