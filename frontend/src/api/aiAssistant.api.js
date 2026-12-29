import api from "./axios";

const AI_BASE = "v1/ai";
const COMMUNICATIONS = "v1/communications";

export const sendAIChat = ({
  workspaceId,
  prompt,
  conversationId = null,
  projectId = null,
  taskId = null,
  promptVersion = null,
}) =>
  api.post(`${AI_BASE}/chat/`, {
    workspace_id: workspaceId,
    prompt,
    ...(conversationId ? { conversation_id: conversationId } : {}),
    ...(projectId ? { project_id: projectId } : {}),
    ...(taskId ? { task_id: taskId } : {}),
    ...(promptVersion ? { prompt_version: promptVersion } : {}),
  });

export const getAIConversations = (workspaceId = null) =>
  api.get(`${AI_BASE}/conversations/`, {
    params: workspaceId ? { workspace_id: workspaceId } : undefined,
  });

export const createAIConversation = (workspaceId, title = null) =>
  api.post(`${AI_BASE}/conversations/`, {
    workspace_id: workspaceId,
    ...(title ? { title } : {}),
  });

export const getAIConversationDetail = (conversationId) =>
  api.get(`${AI_BASE}/conversations/${conversationId}/`);

export const deleteAIConversation = (conversationId) =>
  api.delete(`${AI_BASE}/conversations/${conversationId}/`);

export const getKnowledgeDocuments = (workspaceId) =>
  api.get(`${AI_BASE}/knowledge/documents/`, {
    params: { workspace_id: workspaceId },
  });

export const ingestKnowledgeDocument = ({
  workspaceId,
  title,
  contentText = "",
  fileId = null,
  projectId = null,
}) =>
  api.post(`${AI_BASE}/knowledge/documents/`, {
    workspace_id: workspaceId,
    title,
    content_text: contentText,
    ...(fileId ? { file_id: fileId } : {}),
    ...(projectId ? { project_id: projectId } : {}),
  });

export const deleteKnowledgeDocument = (documentId) =>
  api.delete(`${AI_BASE}/knowledge/documents/${documentId}/`);

export const searchKnowledgeDocuments = ({
  workspaceId,
  query,
  topK = 5,
  projectId = null,
}) =>
  api.post(`${AI_BASE}/knowledge/search/`, {
    workspace_id: workspaceId,
    query,
    top_k: topK,
    ...(projectId ? { project_id: projectId } : {}),
  });

export const getWorkspaceIntelligenceSummary = ({
  workspaceId,
  projectId = null,
  includeAiNarrative = true,
}) =>
  api.post(`${AI_BASE}/intelligence/summary/`, {
    workspace_id: workspaceId,
    ...(projectId ? { project_id: projectId } : {}),
    include_ai_narrative: includeAiNarrative,
  });

export const getAIMetrics = () => api.get(`${AI_BASE}/metrics/`);

export const getConversationSummaries = (conversationId) =>
  api.get(`${COMMUNICATIONS}/conversations/${conversationId}/summaries/`);

export const createConversationSummary = (conversationId) =>
  api.post(`${COMMUNICATIONS}/conversations/${conversationId}/summaries/`);
