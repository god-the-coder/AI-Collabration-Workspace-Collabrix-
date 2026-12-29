import api from "./axios";

const COMMUNICATIONS = "v1/communications";

export const getAIStatus = () => api.get(`${COMMUNICATIONS}/ai/status/`);

export const getAIConversations = () =>
  api.get(`${COMMUNICATIONS}/ai/conversations/`);

export const createAIConversation = (workspaceId) =>
  api.post(`${COMMUNICATIONS}/ai/conversations/`, {
    workspace_id: workspaceId,
  });

export const getAIConversationMessages = (conversationId) =>
  api.get(`${COMMUNICATIONS}/ai/conversations/${conversationId}/messages/`);

export const sendAIConversationMessage = (conversationId, content) =>
  api.post(
    `${COMMUNICATIONS}/ai/conversations/${conversationId}/messages/`,
    { content },
  );

export const getConversationSummaries = (conversationId) =>
  api.get(`${COMMUNICATIONS}/conversations/${conversationId}/summaries/`);

export const createConversationSummary = (conversationId) =>
  api.post(`${COMMUNICATIONS}/conversations/${conversationId}/summaries/`);
