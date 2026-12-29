import api from "./axios";

export const getConversations = () =>
  api.get("v1/communications/conversations/");

export const createDirectConversation = (workspaceId, recipientId) =>
  api.post("v1/communications/conversations/direct/", {
    workspace_id: workspaceId,
    recipient_id: recipientId,
  });

export const getConversationMessages = (conversationId, cursor = null) =>
  api.get(`v1/communications/conversations/${conversationId}/messages/`, {
    params: cursor ? { cursor } : undefined,
  });

export const sendConversationMessage = (conversationId, content, files = []) => {
  if (files && files.length > 0) {
    const formData = new FormData();
    formData.append("content", content || "");
    files.forEach((file) => formData.append("attachments", file));
    return api.post(
      `v1/communications/conversations/${conversationId}/messages/`,
      formData,
      { headers: { "Content-Type": "multipart/form-data" } },
    );
  }
  return api.post(`v1/communications/conversations/${conversationId}/messages/`, {
    content,
  });
};

export const updateConversationMessage = (messageId, content) =>
  api.patch(`v1/communications/messages/${messageId}/`, { content });

export const deleteConversationMessage = (messageId) =>
  api.delete(`v1/communications/messages/${messageId}/`);

export const toggleMessageReaction = (messageId, reaction) =>
  api.post(`v1/communications/messages/${messageId}/reactions/`, { reaction });

export const togglePinMessage = (messageId) =>
  api.post(`v1/communications/messages/${messageId}/pin/`);

export const getPinnedMessages = (conversationId) =>
  api.get(`v1/communications/conversations/${conversationId}/pins/`);

export const searchConversationMessages = (conversationId, query) =>
  api.get(`v1/communications/conversations/${conversationId}/messages/search/`, {
    params: { q: query },
  });

export const markConversationRead = (conversationId) =>
  api.post(`v1/communications/conversations/${conversationId}/read/`);
