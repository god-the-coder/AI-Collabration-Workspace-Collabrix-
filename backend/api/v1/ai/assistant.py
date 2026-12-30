"""AI Assistant orchestration layer."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from rest_framework.exceptions import NotFound, PermissionDenied

from api.v1.ai.context.engine import ContextEngine, ContextScope
from api.v1.ai.conversation.manager import ConversationManager
from api.v1.ai.exceptions import AIProviderError
from api.v1.ai.intelligence.hybrid_retriever import HybridRetriever
from api.v1.ai.intent.classifier import IntentClassifier
from api.v1.ai.intent.schema import QueryIntent
from api.v1.ai.prompts.manager import PromptManager
from api.v1.ai.services.ai_service import AIService
from apps.workspaces.models import Workspace, WorkspaceMember, WorkspaceSetting


@dataclass(frozen=True)
class AssistantRequest:
    """Incoming request payload passed to the AI Assistant."""

    user_id: UUID
    workspace_id: UUID
    prompt: str
    conversation_id: UUID | None = None
    project_id: UUID | None = None
    task_id: UUID | None = None
    prompt_version: str | None = None


@dataclass(frozen=True)
class AssistantResponse:
    """Normalized response returned by the AI Assistant."""

    conversation_id: UUID
    content: str
    metadata: dict[str, Any]


class BaseAIAssistant(ABC):
    """Coordinates conversation state, context assembly, and AI execution."""

    @abstractmethod
    def handle_request(self, request: AssistantRequest) -> AssistantResponse:
        """Process a user prompt within an authorized workspace scope."""


class BasicAIAssistant(BaseAIAssistant):
    """AI Assistant orchestrating session memory, intent, context, prompts, and AI."""

    def __init__(
        self,
        *,
        classifier: IntentClassifier | None = None,
        context_engine: ContextEngine | None = None,
        hybrid_retriever: HybridRetriever | None = None,
        prompt_manager: PromptManager | None = None,
        ai_service: AIService | None = None,
        conversation_manager: ConversationManager | None = None,
    ):
        self.ai_service = ai_service or AIService()
        self.classifier = classifier or IntentClassifier(ai_service=self.ai_service)
        self.context_engine = context_engine or ContextEngine()
        self.hybrid_retriever = hybrid_retriever or HybridRetriever(
            context_engine=self.context_engine
        )
        self.prompt_manager = prompt_manager or PromptManager()
        self.conversation_manager = conversation_manager or ConversationManager()

    def handle_request(self, request: AssistantRequest) -> AssistantResponse:
        self._authorize_workspace(request.user_id, request.workspace_id)
        session = self.conversation_manager.get_or_create_session(
            user_id=request.user_id,
            workspace_id=request.workspace_id,
            conversation_id=request.conversation_id,
            title=request.prompt[:80],
        )
        history = self.conversation_manager.get_history(session.id, request.user_id)

        classification = self.classifier.classify(request.prompt)

        if classification.intent == QueryIntent.AMBIGUOUS:
            reply = (
                classification.clarification_prompt
                or "Could you clarify what you'd like to know about your workspace?"
            )
            self.conversation_manager.append_turn(
                session.id, request.user_id, request.prompt, reply
            )
            return AssistantResponse(
                conversation_id=session.id,
                content=reply,
                metadata={
                    "intent": classification.intent.value,
                    "confidence": classification.confidence,
                    "needs_clarification": True,
                    "prompt_version": None,
                    "provider_name": None,
                    "model_name": None,
                    "context_metadata": None,
                },
            )

        if classification.intent == QueryIntent.UNSUPPORTED:
            reply = (
                "I can only help with Collabrix workspace data such as tasks, "
                "projects, team members, activity, and conversations."
            )
            self.conversation_manager.append_turn(
                session.id, request.user_id, request.prompt, reply
            )
            return AssistantResponse(
                conversation_id=session.id,
                content=reply,
                metadata={
                    "intent": classification.intent.value,
                    "confidence": classification.confidence,
                    "needs_clarification": False,
                    "prompt_version": None,
                    "provider_name": None,
                    "model_name": None,
                    "context_metadata": None,
                },
            )

        scope = ContextScope(
            user_id=request.user_id,
            workspace_id=request.workspace_id,
            project_id=request.project_id,
            task_id=request.task_id,
            conversation_id=None,
        )
        hybrid_result = self.hybrid_retriever.retrieve(scope, request.prompt)
        context = hybrid_result.context

        if self._is_context_insufficient(
            classification.intent, context, hybrid_result.document_chunks
        ):
            reply = (
                "I don't have enough authorized workspace data matching your "
                "request to answer that accurately."
            )
            self.conversation_manager.append_turn(
                session.id, request.user_id, request.prompt, reply
            )
            return AssistantResponse(
                conversation_id=session.id,
                content=reply,
                metadata={
                    "intent": classification.intent.value,
                    "confidence": classification.confidence,
                    "needs_clarification": False,
                    "prompt_version": None,
                    "provider_name": None,
                    "model_name": None,
                    "context_metadata": context.get("metadata"),
                    "sources": [],
                },
            )

        rendered = self.prompt_manager.render(
            classification.intent,
            request.prompt,
            context,
            version=request.prompt_version,
        )
        provider_response = self.ai_service.generate_response(
            prompt=rendered["user_prompt"],
            system_prompt=rendered["system_prompt"],
            context=context,
            history=history,
        )

        if not provider_response.content or not provider_response.content.strip():
            raise AIProviderError("AI provider returned an empty response.")

        final_content = provider_response.content.strip()
        self.conversation_manager.append_turn(
            session.id, request.user_id, request.prompt, final_content
        )

        return AssistantResponse(
            conversation_id=session.id,
            content=final_content,
            metadata={
                "intent": classification.intent.value,
                "confidence": classification.confidence,
                "needs_clarification": False,
                "prompt_version": rendered["version"],
                "provider_name": provider_response.provider_name,
                "model_name": provider_response.model_name,
                "context_metadata": context.get("metadata"),
                "sources": hybrid_result.sources,
            },
        )

    @staticmethod
    def _authorize_workspace(user_id: UUID, workspace_id: UUID) -> None:
        if not Workspace.objects.filter(id=workspace_id).exists():
            raise NotFound("Workspace not found.")

        if not WorkspaceMember.objects.filter(
            workspace_id=workspace_id,
            user_id=user_id,
        ).exists():
            raise PermissionDenied("You are not a member of this workspace.")

        ws_setting = (
            WorkspaceSetting.objects
            .filter(workspace_id=workspace_id)
            .only("ai_enabled")
            .first()
        )
        if ws_setting is not None and not ws_setting.ai_enabled:
            raise PermissionDenied("AI is disabled for this workspace.")

    @staticmethod
    def _is_context_insufficient(
        intent: QueryIntent,
        context: dict[str, Any],
        document_chunks: list[dict[str, Any]] | None = None,
    ) -> bool:
        facts = context.get("facts") or {}
        if not facts.get("workspace"):
            return True

        counts = (context.get("metadata") or {}).get("item_counts") or {}
        total_items = sum(counts.values()) + len(document_chunks or [])
        if total_items == 0 and intent in {
            QueryIntent.TASK_QUERY,
            QueryIntent.PROJECT_STATUS,
        }:
            return True
        return False
