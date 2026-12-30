import io
import json
import urllib.error
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from rest_framework import status as drf_status
from rest_framework.test import APITestCase

from api.v1.ai.exceptions import (
    AIConfigurationError,
    AIProviderError,
    AITimeoutError,
)
from api.v1.ai.integrations.groq_provider import GroqProvider
from api.v1.ai.providers.base import ProviderRequest
from api.v1.ai.providers.factory import get_ai_provider
from api.v1.ai.services.ai_service import AIService
from api.v1.ai.context.builder import ContextBuilder
from api.v1.ai.context.engine import (
    ContextEngine,
    ContextScope,
    SecureContextRetrievalService,
)
from api.v1.ai.conversation.manager import ConversationManager
from api.v1.ai.intelligence import HybridRetriever, WorkspaceIntelligenceService
from api.v1.ai.monitoring import ai_metrics
from api.v1.ai.rag import (
    BaseEmbeddingProvider,
    DocumentIngestionService,
    EmbeddingService,
    TextChunker,
    VectorRetriever,
)
from api.v1.ai.prompts import PromptManager
from api.v1.ai.context.permission_filter import PermissionFilter
from api.v1.ai.intent import (
    IntentClassifier,
    QueryIntent,
    validate_classification_payload,
)
from api.v1.ai.providers.base import ProviderResponse
from api.v1.ai.context.retriever import ContextRetriever
from api.v1.ai.context.sources import (
    ActivityDataSource,
    ChatMessageDataSource,
    ProjectDataSource,
    TaskCommentDataSource,
    TaskDataSource,
    UserDataSource,
    WorkspaceDataSource,
    WorkspaceMemberDataSource,
)
from apps.accounts.models import UserModel
from apps.audit.models import EventLog, EventResourceType, EventType
from apps.communications.models import (
    Conversation,
    ConversationParticipant,
    ConversationType,
    Message,
)
from apps.projects.models import Project, ProjectStatus
from apps.tasks.models import Task, TaskComment, TaskPriorities, TaskStatus
from apps.workspaces.models import (
    Workspace,
    WorkspaceMember,
    WorkspaceRole,
    WorkspaceSetting,
)


class _FakeHTTPResponse:
    def __init__(self, payload: dict):
        self._body = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class AIProviderIntegrationTests(SimpleTestCase):
    @override_settings(AI_PROVIDER="groq", GROQ_API_KEY="gsk_test_123")
    def test_factory_selects_groq_provider(self):
        provider = get_ai_provider()
        self.assertIsInstance(provider, GroqProvider)
        self.assertEqual(provider.provider_name, "groq")

    @override_settings(AI_PROVIDER="unknown-provider")
    def test_factory_rejects_unknown_provider(self):
        with self.assertRaises(AIConfigurationError):
            get_ai_provider()

    def test_groq_provider_rejects_missing_or_placeholder_key(self):
        with self.assertRaises(AIConfigurationError):
            GroqProvider(api_key="")
        with self.assertRaises(AIConfigurationError):
            GroqProvider(api_key="your_groq_key")

    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    def test_groq_provider_generates_response(self, mock_urlopen):
        mock_urlopen.return_value = _FakeHTTPResponse(
            {
                "model": "llama-3.3-70b-versatile",
                "choices": [
                    {"message": {"role": "assistant", "content": "Hello from Groq!"}}
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 4, "total_tokens": 14},
            }
        )
        provider = GroqProvider(api_key="gsk_test_123", max_retries=0)
        res = provider.generate(
            ProviderRequest(
                system_prompt="Be concise.",
                messages=[{"role": "user", "content": "Say hi"}],
            )
        )
        self.assertEqual(res.content, "Hello from Groq!")
        self.assertEqual(res.provider_name, "groq")
        self.assertEqual(res.usage["total_tokens"], 14)

    @patch("api.v1.ai.integrations.groq_provider.time.sleep")
    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    def test_groq_provider_retries_on_503_then_succeeds(self, mock_urlopen, mock_sleep):
        http_503 = urllib.error.HTTPError(
            url="https://api.groq.com/openai/v1/chat/completions",
            code=503,
            msg="Service Unavailable",
            hdrs=None,
            fp=io.BytesIO(b'{"error":{"message":"Temporarily overloaded"}}'),
        )
        mock_urlopen.side_effect = [
            http_503,
            _FakeHTTPResponse(
                {"choices": [{"message": {"content": "Recovered!"}}]}
            ),
        ]
        provider = GroqProvider(api_key="gsk_test_123", max_retries=2, retry_backoff=0.1)
        res = provider.generate(
            ProviderRequest(system_prompt="", messages=[{"role": "user", "content": "Ping"}])
        )
        self.assertEqual(res.content, "Recovered!")
        self.assertEqual(mock_urlopen.call_count, 2)
        mock_sleep.assert_called_once()

    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    def test_groq_provider_does_not_retry_on_401(self, mock_urlopen):
        http_401 = urllib.error.HTTPError(
            url="https://api.groq.com/openai/v1/chat/completions",
            code=401,
            msg="Unauthorized",
            hdrs=None,
            fp=io.BytesIO(b'{"error":{"message":"Invalid API key"}}'),
        )
        mock_urlopen.side_effect = http_401
        provider = GroqProvider(api_key="gsk_bad", max_retries=2, retry_backoff=0)
        with self.assertRaises(AIProviderError) as ctx:
            provider.generate(
                ProviderRequest(system_prompt="", messages=[{"role": "user", "content": "Hi"}])
            )
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(mock_urlopen.call_count, 1)

    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    def test_groq_provider_timeout_raises_ai_timeout_error(self, mock_urlopen):
        mock_urlopen.side_effect = TimeoutError("timed out")
        provider = GroqProvider(api_key="gsk_test_123", max_retries=1, retry_backoff=0)
        with self.assertRaises(AITimeoutError):
            provider.generate(
                ProviderRequest(system_prompt="", messages=[{"role": "user", "content": "Hi"}])
            )
        self.assertEqual(mock_urlopen.call_count, 2)

    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    @override_settings(AI_PROVIDER="groq", GROQ_API_KEY="gsk_test_123")
    def test_ai_service_run_returns_generated_text(self, mock_urlopen):
        mock_urlopen.return_value = _FakeHTTPResponse(
            {"choices": [{"message": {"content": "Collabrix AI ready."}}]}
        )
        service = AIService()
        reply = service.run("Status check")
        self.assertEqual(reply, "Collabrix AI ready.")


class ContextDataSourceTests(TestCase):
    def setUp(self):
        self.user = UserModel.objects.create_user(
            username="alice",
            email="alice@example.com",
            password="Password123!",
            first_name="Alice",
            last_name="Smith",
        )
        self.outsider = UserModel.objects.create_user(
            username="bob",
            email="bob@example.com",
            password="Password123!",
        )
        self.workspace = Workspace.objects.create(
            name="Core Team",
            slug="core-team-ai",
            description="Main workspace",
            owner=self.user,
        )
        WorkspaceSetting.objects.create(
            workspace=self.workspace,
            ai_enabled=True,
            ai_file_access_enabled=False,
        )
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.user,
            role=WorkspaceRole.OWNER,
        )
        self.active_project = Project.objects.create(
            workspace=self.workspace,
            owner=self.user,
            name="Active Project",
            status=ProjectStatus.ACTIVE,
        )
        self.deleted_project = Project.objects.create(
            workspace=self.workspace,
            owner=self.user,
            name="Deleted Project",
            is_deleted=True,
        )
        self.task = Task.objects.create(
            workspace=self.workspace,
            project=self.active_project,
            created_by=self.user,
            assignee=self.user,
            title="Build AI Context",
            priority=TaskPriorities.HIGH,
            status=TaskStatus.IN_PROGRESS,
        )
        Task.objects.create(
            workspace=self.workspace,
            project=self.deleted_project,
            created_by=self.user,
            title="Hidden Deleted Project Task",
        )
        self.comment = TaskComment.objects.create(
            task=self.task,
            author=self.user,
            content="Looks good so far",
        )
        EventLog.objects.create(
            workspace=self.workspace,
            project=self.active_project,
            actor=self.user,
            event_type=EventType.TASK_CREATED,
            title="Task created",
            description="alice created Build AI Context",
            resource_type=EventResourceType.TASK,
            resource_id=self.task.id,
        )
        self.conversation = Conversation.objects.create(
            workspace=self.workspace,
            conversation_type=ConversationType.GENERAL,
            name="General",
        )
        ConversationParticipant.objects.create(
            conversation=self.conversation,
            user=self.user,
        )
        Message.objects.create(
            conversation=self.conversation,
            sender=self.user,
            content="Visible message",
        )
        Message.objects.create(
            conversation=self.conversation,
            sender=self.user,
            content="Deleted secret",
            is_deleted=True,
        )

    def test_authorized_data_sources_return_expected_fields(self):
        user_ctx = UserDataSource.get_user_context(self.user.id)
        self.assertEqual(user_ctx["username"], "alice")
        self.assertNotIn("password", user_ctx)

        ws_ctx = WorkspaceDataSource.get_workspace_context(self.user.id, self.workspace.id)
        self.assertEqual(ws_ctx["name"], "Core Team")
        self.assertTrue(ws_ctx["ai_enabled"])

        members = WorkspaceMemberDataSource.list_members(self.user.id, self.workspace.id)
        self.assertEqual(len(members), 1)

        projects = ProjectDataSource.list_projects(self.user.id, self.workspace.id)
        self.assertEqual([p["name"] for p in projects], ["Active Project"])

        tasks = TaskDataSource.list_tasks(self.user.id, self.workspace.id)
        self.assertEqual([t["title"] for t in tasks], ["Build AI Context"])

        comments = TaskCommentDataSource.list_comments(
            self.user.id, self.workspace.id, task_id=self.task.id
        )
        self.assertEqual([c["content"] for c in comments], ["Looks good so far"])

        activities = ActivityDataSource.list_activities(self.user.id, self.workspace.id)
        self.assertEqual(len(activities), 1)

        messages = ChatMessageDataSource.list_messages(self.user.id, self.workspace.id)
        self.assertEqual([m["content"] for m in messages], ["Visible message"])

    def test_unauthorized_user_and_missing_records_return_empty_or_none(self):
        self.assertIsNone(
            WorkspaceDataSource.get_workspace_context(self.outsider.id, self.workspace.id)
        )
        self.assertEqual(
            WorkspaceMemberDataSource.list_members(self.outsider.id, self.workspace.id), []
        )
        self.assertEqual(
            ProjectDataSource.list_projects(self.outsider.id, self.workspace.id), []
        )
        self.assertEqual(
            TaskDataSource.list_tasks(self.outsider.id, self.workspace.id), []
        )
        self.assertEqual(
            TaskCommentDataSource.list_comments(self.outsider.id, self.workspace.id), []
        )
        self.assertEqual(
            ActivityDataSource.list_activities(self.outsider.id, self.workspace.id), []
        )
        self.assertEqual(
            ChatMessageDataSource.list_messages(self.outsider.id, self.workspace.id), []
        )


class ContextRetrieverTests(TestCase):
    def setUp(self):
        self.user = UserModel.objects.create_user(
            username="carol",
            email="carol@example.com",
            password="Password123!",
        )
        self.workspace = Workspace.objects.create(
            name="Retriever WS",
            slug="retriever-ws",
            owner=self.user,
        )
        WorkspaceSetting.objects.create(workspace=self.workspace, ai_enabled=True)
        WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.user,
            role=WorkspaceRole.OWNER,
        )
        self.project = Project.objects.create(
            workspace=self.workspace,
            owner=self.user,
            name="Alpha Launch",
            status=ProjectStatus.ACTIVE,
        )
        self.task = Task.objects.create(
            workspace=self.workspace,
            project=self.project,
            created_by=self.user,
            title="Ship login fix",
            status=TaskStatus.TODO,
        )
        TaskComment.objects.create(
            task=self.task,
            author=self.user,
            content="Ready for QA",
        )
        EventLog.objects.create(
            workspace=self.workspace,
            project=self.project,
            actor=self.user,
            event_type=EventType.TASK_CREATED,
            title="Task created",
            description="carol created Ship login fix",
            resource_type=EventResourceType.TASK,
            resource_id=self.task.id,
        )
        self.conversation = Conversation.objects.create(
            workspace=self.workspace,
            conversation_type=ConversationType.GENERAL,
            name="General",
        )
        ConversationParticipant.objects.create(
            conversation=self.conversation,
            user=self.user,
        )
        Message.objects.create(
            conversation=self.conversation,
            sender=self.user,
            content="Let us ship today",
        )
        self.retriever = ContextRetriever()
        self.scope = ContextScope(user_id=self.user.id, workspace_id=self.workspace.id)

    def test_selective_retrieval_for_chat_query_avoids_unrelated_sources(self):
        ctx = self.retriever.retrieve(self.scope, "Summarize recent chat messages")
        self.assertEqual(len(ctx["user"]), 1)
        self.assertEqual(len(ctx["workspace"]), 1)
        self.assertEqual(len(ctx["conversations"]), 1)
        self.assertEqual(ctx["projects"], [])
        self.assertEqual(ctx["tasks"], [])
        self.assertEqual(ctx["activities"], [])

    def test_task_and_comment_query_retrieves_matching_tasks_and_comments(self):
        ctx = self.retriever.retrieve(self.scope, "Check task comments for login")
        self.assertEqual([t["title"] for t in ctx["tasks"]], ["Ship login fix"])
        self.assertEqual([c["content"] for c in ctx["comments"]], ["Ready for QA"])
        self.assertEqual(ctx["conversations"], [])

    def test_scoped_task_id_retrieves_task_and_comments(self):
        scoped = ContextScope(
            user_id=self.user.id,
            workspace_id=self.workspace.id,
            task_id=self.task.id,
        )
        ctx = self.retriever.retrieve(scoped, "What is the status?")
        self.assertEqual(len(ctx["tasks"]), 1)
        self.assertEqual(len(ctx["comments"]), 1)

    @patch("api.v1.ai.context.retriever.ProjectRetriever.retrieve", side_effect=RuntimeError("DB glitch"))
    def test_retriever_handles_source_failure_gracefully(self, _mock_proj):
        ctx = self.retriever.retrieve(self.scope, "Show project status")
        self.assertEqual(ctx["projects"], [])
        self.assertEqual(len(ctx["workspace"]), 1)


class _StubAIService:
    def __init__(self, content: str):
        self.content = content

    def generate_response(self, **_kwargs):
        return ProviderResponse(
            content=self.content,
            provider_name="stub",
            model_name="stub-model",
        )


class IntentClassificationTests(SimpleTestCase):
    def test_classifies_project_status_and_extracts_entities(self):
        stub = _StubAIService(
            json.dumps(
                {
                    "intent": "PROJECT_STATUS",
                    "confidence": 0.92,
                    "entities": {
                        "project_names": ["Alpha Launch"],
                        "task_ids": [],
                        "users": ["alice"],
                        "date_ranges": ["this week"],
                    },
                    "needs_clarification": False,
                    "clarification_prompt": None,
                }
            )
        )
        classifier = IntentClassifier(ai_service=stub)
        result = classifier.classify(
            "What is the status of Alpha Launch for @alice this week? task 11111111-1111-1111-1111-111111111111"
        )
        self.assertEqual(result.intent, QueryIntent.PROJECT_STATUS)
        self.assertAlmostEqual(result.confidence, 0.92)
        self.assertEqual(result.entities.project_names, ["Alpha Launch"])
        self.assertEqual(
            result.entities.task_ids,
            ["11111111-1111-1111-1111-111111111111"],
        )
        self.assertEqual(result.entities.users, ["alice"])
        self.assertEqual(result.entities.date_ranges, ["this week"])
        self.assertEqual(
            result.required_sources, ["user", "workspace", "projects", "tasks"]
        )
        self.assertFalse(result.needs_clarification)

    def test_blank_query_returns_ambiguous_without_provider_call(self):
        classifier = IntentClassifier(ai_service=_StubAIService("not-used"))
        result = classifier.classify(" ")
        self.assertEqual(result.intent, QueryIntent.AMBIGUOUS)
        self.assertTrue(result.needs_clarification)
        self.assertEqual(result.required_sources, [])

    def test_unsupported_intent_has_no_required_sources(self):
        stub = _StubAIService(
            json.dumps(
                {
                    "intent": "UNSUPPORTED",
                    "confidence": 0.95,
                    "entities": {},
                    "needs_clarification": False,
                }
            )
        )
        result = IntentClassifier(ai_service=stub).classify("What is the weather in Tokyo?")
        self.assertEqual(result.intent, QueryIntent.UNSUPPORTED)
        self.assertEqual(result.required_sources, [])

    def test_malformed_ai_json_falls_back_to_ambiguous(self):
        classifier = IntentClassifier(ai_service=_StubAIService("not valid json"))
        result = classifier.classify("Show team workload")
        self.assertEqual(result.intent, QueryIntent.AMBIGUOUS)
        self.assertTrue(result.needs_clarification)

    def test_validate_classification_payload_rejects_unknown_intent(self):
        with self.assertRaises(ValueError):
            validate_classification_payload({"intent": "MADE_UP"}, "test")


class PermissionFilterSecurityTests(TestCase):
    def setUp(self):
        self.user = UserModel.objects.create_user(
            username="sec_alice",
            email="sec_alice@example.com",
            password="Password123!",
        )
        self.other_user = UserModel.objects.create_user(
            username="sec_bob",
            email="sec_bob@example.com",
            password="Password123!",
        )
        self.ws_a = Workspace.objects.create(
            name="Workspace A",
            slug="ws-a-sec",
            owner=self.user,
        )
        self.ws_b = Workspace.objects.create(
            name="Workspace B",
            slug="ws-b-sec",
            owner=self.other_user,
        )
        self.ws_a_setting = WorkspaceSetting.objects.create(
            workspace=self.ws_a,
            ai_enabled=True,
        )
        WorkspaceSetting.objects.create(workspace=self.ws_b, ai_enabled=True)
        self.membership_a = WorkspaceMember.objects.create(
            workspace=self.ws_a,
            user=self.user,
            role=WorkspaceRole.OWNER,
        )
        WorkspaceMember.objects.create(
            workspace=self.ws_b,
            user=self.other_user,
            role=WorkspaceRole.OWNER,
        )

        self.proj_a = Project.objects.create(
            workspace=self.ws_a, owner=self.user, name="Proj A"
        )
        self.proj_b = Project.objects.create(
            workspace=self.ws_b, owner=self.other_user, name="Proj B Secret"
        )
        self.task_a = Task.objects.create(
            workspace=self.ws_a, project=self.proj_a, created_by=self.user, title="Task A"
        )
        self.task_b = Task.objects.create(
            workspace=self.ws_b, project=self.proj_b, created_by=self.other_user, title="Task B Secret"
        )

        self.convo_a = Conversation.objects.create(
            workspace=self.ws_a, conversation_type=ConversationType.GENERAL, name="General A"
        )
        ConversationParticipant.objects.create(conversation=self.convo_a, user=self.user)
        self.msg_a = Message.objects.create(
            conversation=self.convo_a, sender=self.user, content="Allowed A"
        )

        # Private conversation in Workspace A that self.user is NOT a participant of
        self.convo_private = Conversation.objects.create(
            workspace=self.ws_a,
            project=self.proj_a,
            conversation_type=ConversationType.PROJECT,
            name="Secret A",
        )
        ConversationParticipant.objects.create(
            conversation=self.convo_private, user=self.other_user
        )
        self.msg_private = Message.objects.create(
            conversation=self.convo_private, sender=self.other_user, content="Private A"
        )

        self.pf = PermissionFilter()

    def test_prevents_cross_workspace_and_non_participant_leakage(self):
        candidates = {
            "user": [{"id": str(self.user.id)}, {"id": str(self.other_user.id)}],
            "workspace": [{"id": str(self.ws_a.id)}, {"id": str(self.ws_b.id)}],
            "members": [{"user_id": str(self.user.id)}, {"user_id": str(self.other_user.id)}],
            "projects": [{"id": str(self.proj_a.id)}, {"id": str(self.proj_b.id)}],
            "tasks": [{"id": str(self.task_a.id)}, {"id": str(self.task_b.id)}],
            "comments": [
                {"id": "c1", "task_id": str(self.task_a.id)},
                {"id": "c2", "task_id": str(self.task_b.id)},
            ],
            "activities": [],
            "conversations": [
                {"id": str(self.msg_a.id), "conversation_id": str(self.convo_a.id)},
                {"id": str(self.msg_private.id), "conversation_id": str(self.convo_private.id)},
            ],
        }
        filtered = self.pf.filter_candidates(self.user.id, self.ws_a.id, candidates)
        self.assertEqual([u["id"] for u in filtered["user"]], [str(self.user.id)])
        self.assertEqual([w["id"] for w in filtered["workspace"]], [str(self.ws_a.id)])
        self.assertEqual([m["user_id"] for m in filtered["members"]], [str(self.user.id)])
        self.assertEqual([p["id"] for p in filtered["projects"]], [str(self.proj_a.id)])
        self.assertEqual([t["id"] for t in filtered["tasks"]], [str(self.task_a.id)])
        self.assertEqual([c["id"] for c in filtered["comments"]], ["c1"])
        self.assertEqual([m["id"] for m in filtered["conversations"]], [str(self.msg_a.id)])

    def test_revoked_membership_returns_empty_context(self):
        self.membership_a.delete()
        filtered = self.pf.filter_candidates(
            self.user.id,
            self.ws_a.id,
            {"projects": [{"id": str(self.proj_a.id)}], "tasks": [{"id": str(self.task_a.id)}]},
        )
        self.assertEqual(filtered["projects"], [])
        self.assertEqual(filtered["tasks"], [])

    def test_disabled_ai_setting_returns_empty_context(self):
        self.ws_a_setting.ai_enabled = False
        self.ws_a_setting.save(update_fields=["ai_enabled"])
        filtered = self.pf.filter_candidates(
            self.user.id,
            self.ws_a.id,
            {"projects": [{"id": str(self.proj_a.id)}]},
        )
        self.assertEqual(filtered["projects"], [])

    def test_secure_context_retrieval_service_returns_authorized_data(self):
        service = SecureContextRetrievalService()
        scope = ContextScope(user_id=self.user.id, workspace_id=self.ws_a.id)
        ctx = service.retrieve_authorized(scope, "Show tasks and chat messages")
        self.assertEqual([t["id"] for t in ctx["tasks"]], [str(self.task_a.id)])
        self.assertEqual([m["id"] for m in ctx["conversations"]], [str(self.msg_a.id)])


class ContextBuilderAndPromptTests(SimpleTestCase):
    def test_builder_separates_facts_and_derived_insights_and_deduplicates(self):
        builder = ContextBuilder(max_tokens=1500)
        payload = builder.build(
            {
                "user": [{"id": "u1", "username": "alice"}],
                "workspace": [{"id": "w1", "name": "Core", "description": ""}],
                "projects": [
                    {"id": "p1", "name": "Alpha", "status": "ACTIVE"},
                    {"id": "p1", "name": "Alpha", "status": "ACTIVE"},
                ],
                "tasks": [
                    {"id": "t1", "title": "Overdue", "status": "TODO", "due_date": "2020-01-01"},
                    {"id": "t2", "title": "Done", "status": "COMPLETED", "due_date": "2020-01-01"},
                ],
                "comments": [],
                "activities": [],
                "conversations": [],
                "members": [],
            }
        )
        self.assertEqual(len(payload["facts"]["projects"]), 1)
        self.assertNotIn("description", payload["facts"]["workspace"])
        self.assertEqual(payload["derived_insights"]["total_tasks"], 2)
        self.assertEqual(payload["derived_insights"]["completed_tasks"], 1)
        self.assertEqual(payload["derived_insights"]["overdue_tasks"], 1)
        self.assertIn("generated_at", payload["metadata"])
        self.assertFalse(payload["metadata"]["truncated"])

    def test_builder_enforces_token_budget_and_marks_truncated(self):
        builder = ContextBuilder(max_tokens=120)
        many_messages = [
            {"id": f"m{i}", "content": "x" * 120}
            for i in range(15)
        ]
        payload = builder.build(
            {
                "user": [{"id": "u1", "username": "alice"}],
                "workspace": [{"id": "w1", "name": "Core"}],
                "conversations": many_messages,
            }
        )
        self.assertTrue(payload["metadata"]["truncated"])
        self.assertLess(len(payload["facts"]["conversations"]), 15)

    def test_builder_handles_missing_context_cleanly(self):
        payload = ContextBuilder().build({})
        self.assertIsNone(payload["facts"]["requester"])
        self.assertIsNone(payload["facts"]["workspace"])
        self.assertEqual(
            payload["metadata"]["missing_sections"],
            ["requester", "workspace", "projects", "tasks"],
        )

    def test_prompt_manager_versions_and_rendering(self):
        pm = PromptManager()
        self.assertEqual(pm.list_versions(QueryIntent.GENERAL_QUESTION), ["v1", "v2"])

        rendered_v1 = pm.render(QueryIntent.TASK_QUERY, "Any overdue?", {"facts": {}})
        self.assertEqual(rendered_v1["version"], "v1")
        self.assertIn("Any overdue?", rendered_v1["user_prompt"])

        rendered_v2 = pm.render(
            QueryIntent.GENERAL_QUESTION, "Summary please", {"facts": {}}, version="v2"
        )
        self.assertEqual(rendered_v2["version"], "v2")
        self.assertIn("bullet points", rendered_v2["system_prompt"])

        with self.assertRaises(ValueError):
            pm.get_template(QueryIntent.TASK_QUERY, version="v99")


class ContextEngineIntegrationTests(TestCase):
    def test_context_engine_runs_retrieve_filter_and_build(self):
        user = UserModel.objects.create_user(
            username="eng_user", email="eng@example.com", password="Password123!"
        )
        ws = Workspace.objects.create(name="Eng WS", slug="eng-ws-p7", owner=user)
        WorkspaceSetting.objects.create(workspace=ws, ai_enabled=True)
        WorkspaceMember.objects.create(workspace=ws, user=user, role=WorkspaceRole.OWNER)
        proj = Project.objects.create(
            workspace=ws, owner=user, name="Engine Proj", status=ProjectStatus.ACTIVE
        )
        Task.objects.create(
            workspace=ws, project=proj, created_by=user, title="Verify pipeline", status=TaskStatus.TODO
        )

        engine = ContextEngine()
        ctx = engine.build_context(
            ContextScope(user_id=user.id, workspace_id=ws.id),
            "Show project and task status",
        )
        self.assertEqual(ctx["facts"]["workspace"]["name"], "Eng WS")
        self.assertEqual(ctx["derived_insights"]["active_projects"], 1)
        self.assertEqual(ctx["derived_insights"]["total_tasks"], 1)


class BasicAIAssistantAPITests(APITestCase):
    def setUp(self):
        self.user = UserModel.objects.create_user(
            username="ai_user", email="ai_user@example.com", password="Password123!"
        )
        self.outsider = UserModel.objects.create_user(
            username="ai_outsider", email="ai_outsider@example.com", password="Password123!"
        )
        self.ws = Workspace.objects.create(
            name="AI Workspace", slug="ai-ws-p8", owner=self.user
        )
        self.ws_setting = WorkspaceSetting.objects.create(
            workspace=self.ws, ai_enabled=True
        )
        WorkspaceMember.objects.create(
            workspace=self.ws, user=self.user, role=WorkspaceRole.OWNER
        )
        self.proj = Project.objects.create(
            workspace=self.ws, owner=self.user, name="Collabrix AI", status=ProjectStatus.ACTIVE
        )
        self.task = Task.objects.create(
            workspace=self.ws,
            project=self.proj,
            created_by=self.user,
            title="Finish Phase 8",
            status=TaskStatus.IN_PROGRESS,
        )
        self.url = reverse("ai:ai-chat")

    def test_requires_authentication(self):
        res = self.client.post(
            self.url,
            {"workspace_id": str(self.ws.id), "prompt": "What tasks are open?"},
            format="json",
        )
        self.assertEqual(res.status_code, drf_status.HTTP_401_UNAUTHORIZED)

    def test_rejects_non_member_and_disabled_ai(self):
        self.client.force_authenticate(user=self.outsider)
        res = self.client.post(
            self.url,
            {"workspace_id": str(self.ws.id), "prompt": "What tasks are open?"},
            format="json",
        )
        self.assertEqual(res.status_code, drf_status.HTTP_403_FORBIDDEN)


class Phase12EvaluationAndMonitoringTests(APITestCase):
    def setUp(self):
        ai_metrics.reset()
        self.user = UserModel.objects.create_user(
            username="p12_alice", email="p12_alice@example.com", password="Password123!"
        )
        self.outsider = UserModel.objects.create_user(
            username="p12_bob", email="p12_bob@example.com", password="Password123!"
        )
        self.ws = Workspace.objects.create(
            name="Eval WS", slug="eval-ws-p12", owner=self.user
        )
        WorkspaceSetting.objects.create(
            workspace=self.ws, ai_enabled=True, ai_file_access_enabled=True
        )
        WorkspaceMember.objects.create(
            workspace=self.ws, user=self.user, role=WorkspaceRole.OWNER
        )
        self.proj = Project.objects.create(
            workspace=self.ws, owner=self.user, name="Eval Proj", status=ProjectStatus.ACTIVE
        )
        Task.objects.create(
            workspace=self.ws,
            project=self.proj,
            created_by=self.user,
            title="Audit security",
            status=TaskStatus.TODO,
        )

    def test_intent_and_retrieval_evaluation_across_queries(self):
        samples = [
            ("What tasks are open?", "TASK_QUERY", {"tasks"}),
            ("How is Eval Proj progressing?", "PROJECT_STATUS", {"projects", "tasks"}),
            ("Give me a workspace overview", "WORKSPACE_OVERVIEW", {"projects", "tasks", "members"}),
            ("Summarize recent activity logs", "ACTIVITY_SUMMARY", {"activities", "conversations"}),
            ("Show team workload by member", "TEAM_WORKLOAD", {"members", "tasks"}),
        ]
        for query, expected_intent, expected_sources in samples:
            stub = _StubAIService(
                json.dumps(
                    {
                        "intent": expected_intent,
                        "confidence": 0.9,
                        "entities": {},
                        "needs_clarification": False,
                    }
                )
            )
            res = IntentClassifier(ai_service=stub).classify(query)
            self.assertEqual(res.intent.value, expected_intent)
            self.assertTrue(expected_sources.issubset(set(res.required_sources)))

    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    @override_settings(AI_PROVIDER="groq", GROQ_API_KEY="gsk_test_123")
    def test_monitoring_records_latency_tokens_cost_and_errors(self, mock_urlopen):
        mock_urlopen.return_value = _FakeHTTPResponse(
            {
                "model": "openai/gpt-oss-20b",
                "choices": [{"message": {"content": "Tracked response"}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
            }
        )
        service = AIService()
        self.assertEqual(service.run("Ping"), "Tracked response")

        mock_urlopen.side_effect = TimeoutError("timed out")
        with self.assertRaises(AITimeoutError):
            service.run("Ping timeout")

        self.client.force_authenticate(user=self.user)
        metrics_res = self.client.get(reverse("ai:ai-metrics"))
        self.assertEqual(metrics_res.status_code, drf_status.HTTP_200_OK)
        self.assertEqual(metrics_res.data["total_requests"], 2)
        self.assertEqual(metrics_res.data["failed_requests"], 1)
        self.assertEqual(metrics_res.data["timeout_requests"], 1)
        self.assertEqual(metrics_res.data["total_tokens"], 150)
        self.assertGreater(metrics_res.data["estimated_cost_usd"], 0.0)

    def test_intelligence_cache_is_permission_scoped(self):
        svc = WorkspaceIntelligenceService()
        first = svc.generate_summary(
            user_id=self.user.id,
            workspace_id=self.ws.id,
            include_ai_narrative=False,
            use_cache=True,
        )
        second = svc.generate_summary(
            user_id=self.user.id,
            workspace_id=self.ws.id,
            include_ai_narrative=False,
            use_cache=True,
        )
        self.assertEqual(first, second)

        # Outsider is still blocked even when authorized user's summary is cached
        with self.assertRaises(Exception):
            svc.generate_summary(
                user_id=self.outsider.id,
                workspace_id=self.ws.id,
                include_ai_narrative=False,
                use_cache=True,
            )

        self.client.force_authenticate(user=self.user)
        self.ws_setting.ai_enabled = False
        self.ws_setting.save(update_fields=["ai_enabled"])
        res_disabled = self.client.post(
            self.url,
            {"workspace_id": str(self.ws.id), "prompt": "What tasks are open?"},
            format="json",
        )
        self.assertEqual(res_disabled.status_code, drf_status.HTTP_403_FORBIDDEN)

    @patch("api.v1.ai.services.ai_service.AIService.generate_response")
    def test_task_query_uses_workspace_data_and_returns_response(self, mock_gen):
        mock_gen.side_effect = [
            ProviderResponse(
                content=json.dumps(
                    {
                        "intent": "TASK_QUERY",
                        "confidence": 0.95,
                        "entities": {},
                        "needs_clarification": False,
                    }
                ),
                provider_name="stub",
                model_name="stub-model",
            ),
            ProviderResponse(
                content="You have 1 task in progress: Finish Phase 8.",
                provider_name="stub",
                model_name="stub-model",
            ),
        ]
        self.client.force_authenticate(user=self.user)
        res = self.client.post(
            self.url,
            {"workspace_id": str(self.ws.id), "prompt": "What tasks are in progress?"},
            format="json",
        )
        self.assertEqual(res.status_code, drf_status.HTTP_200_OK)
        self.assertEqual(res.data["intent"], "TASK_QUERY")
        self.assertIn("Finish Phase 8", res.data["content"])
        self.assertEqual(res.data["prompt_version"], "v1")

    @patch("api.v1.ai.services.ai_service.AIService.generate_response")
    def test_insufficient_context_returns_honest_response(self, mock_gen):
        self.task.delete()
        self.proj.delete()
        mock_gen.return_value = ProviderResponse(
            content=json.dumps(
                {
                    "intent": "TASK_QUERY",
                    "confidence": 0.9,
                    "entities": {},
                    "needs_clarification": False,
                }
            ),
            provider_name="stub",
            model_name="stub-model",
        )
        self.client.force_authenticate(user=self.user)
        res = self.client.post(
            self.url,
            {"workspace_id": str(self.ws.id), "prompt": "List my tasks"},
            format="json",
        )
        self.assertEqual(res.status_code, drf_status.HTTP_200_OK)
        self.assertIn("don't have enough authorized workspace data", res.data["content"])
        self.assertEqual(mock_gen.call_count, 1)

    @patch("api.v1.ai.services.ai_service.AIService.generate_response")
    def test_general_question_reaches_ai_provider_even_when_tasks_empty(self, mock_gen):
        self.task.delete()
        self.proj.delete()
        mock_gen.side_effect = [
            ProviderResponse(
                content=json.dumps(
                    {
                        "intent": "GENERAL_QUESTION",
                        "confidence": 0.9,
                        "entities": {},
                        "needs_clarification": False,
                    }
                ),
                provider_name="stub",
                model_name="stub-model",
            ),
            ProviderResponse(
                content="Your workspace currently has 1 member and no active projects yet.",
                provider_name="stub",
                model_name="stub-model",
            ),
        ]
        self.client.force_authenticate(user=self.user)
        res = self.client.post(
            self.url,
            {"workspace_id": str(self.ws.id), "prompt": "What is in my workspace right now?"},
            format="json",
        )
        self.assertEqual(res.status_code, drf_status.HTTP_200_OK)
        self.assertIn("1 member", res.data["content"])
        self.assertEqual(mock_gen.call_count, 2)

    @patch("api.v1.ai.services.ai_service.AIService.generate_response")
    def test_provider_timeout_returns_504(self, mock_gen):
        mock_gen.side_effect = [
            ProviderResponse(
                content=json.dumps(
                    {
                        "intent": "PROJECT_STATUS",
                        "confidence": 0.9,
                        "entities": {},
                        "needs_clarification": False,
                    }
                ),
                provider_name="stub",
                model_name="stub-model",
            ),
            AITimeoutError("Groq API request timed out."),
        ]
        self.client.force_authenticate(user=self.user)
        res = self.client.post(
            self.url,
            {"workspace_id": str(self.ws.id), "prompt": "How is Collabrix AI going?"},
            format="json",
        )
        self.assertEqual(res.status_code, drf_status.HTTP_504_GATEWAY_TIMEOUT)


class ConversationManagementAndMemoryTests(APITestCase):
    def setUp(self):
        self.user = UserModel.objects.create_user(
            username="mem_alice", email="mem_alice@example.com", password="Password123!"
        )
        self.teammate = UserModel.objects.create_user(
            username="mem_bob", email="mem_bob@example.com", password="Password123!"
        )
        self.ws = Workspace.objects.create(
            name="Memory WS", slug="memory-ws-p9", owner=self.user
        )
        WorkspaceSetting.objects.create(workspace=self.ws, ai_enabled=True)
        WorkspaceMember.objects.create(
            workspace=self.ws, user=self.user, role=WorkspaceRole.OWNER
        )
        WorkspaceMember.objects.create(
            workspace=self.ws, user=self.teammate, role=WorkspaceRole.MEMBER
        )
        self.proj = Project.objects.create(
            workspace=self.ws, owner=self.user, name="Mem Proj", status=ProjectStatus.ACTIVE
        )
        Task.objects.create(
            workspace=self.ws,
            project=self.proj,
            created_by=self.user,
            title="Mem Task",
            status=TaskStatus.TODO,
        )
        self.chat_url = reverse("ai:ai-chat")
        self.list_url = reverse("ai:ai-conversations")

    @patch("api.v1.ai.services.ai_service.AIService.generate_response")
    def test_multi_turn_chat_persists_and_passes_history(self, mock_gen):
        intent_json = json.dumps(
            {
                "intent": "TASK_QUERY",
                "confidence": 0.9,
                "entities": {},
                "needs_clarification": False,
            }
        )
        mock_gen.side_effect = [
            ProviderResponse(content=intent_json, provider_name="stub", model_name="m"),
            ProviderResponse(content="First reply about Mem Task.", provider_name="stub", model_name="m"),
            ProviderResponse(content=intent_json, provider_name="stub", model_name="m"),
            ProviderResponse(content="Follow-up reply.", provider_name="stub", model_name="m"),
        ]
        self.client.force_authenticate(user=self.user)

        r1 = self.client.post(
            self.chat_url,
            {"workspace_id": str(self.ws.id), "prompt": "What tasks exist?"},
            format="json",
        )
        self.assertEqual(r1.status_code, drf_status.HTTP_200_OK)
        convo_id = r1.data["conversation_id"]

        r2 = self.client.post(
            self.chat_url,
            {
                "workspace_id": str(self.ws.id),
                "conversation_id": convo_id,
                "prompt": "Tell me more about it",
            },
            format="json",
        )
        self.assertEqual(r2.status_code, drf_status.HTTP_200_OK)
        self.assertEqual(r2.data["conversation_id"], convo_id)

        fourth_call_kwargs = mock_gen.call_args_list[3].kwargs
        self.assertEqual(
            fourth_call_kwargs["history"],
            [
                {"role": "user", "content": "What tasks exist?"},
                {"role": "assistant", "content": "First reply about Mem Task."},
            ],
        )

    def test_conversation_list_retrieve_delete_and_ownership_isolation(self):
        self.client.force_authenticate(user=self.user)
        create_res = self.client.post(
            self.list_url,
            {"workspace_id": str(self.ws.id), "title": "My Private AI Session"},
            format="json",
        )
        self.assertEqual(create_res.status_code, drf_status.HTTP_201_CREATED)
        convo_id = create_res.data["id"]

        list_res = self.client.get(self.list_url, {"workspace_id": str(self.ws.id)})
        self.assertEqual(list_res.status_code, drf_status.HTTP_200_OK)
        self.assertEqual(len(list_res.data), 1)

        detail_url = reverse("ai:ai-conversation-detail", args=[convo_id])

        # Teammate in same workspace cannot access or delete someone else's AI session
        self.client.force_authenticate(user=self.teammate)
        self.assertEqual(
            self.client.get(detail_url).status_code, drf_status.HTTP_403_FORBIDDEN
        )
        self.assertEqual(
            self.client.delete(detail_url).status_code, drf_status.HTTP_403_FORBIDDEN
        )

        # Owner can retrieve and delete
        self.client.force_authenticate(user=self.user)
        self.assertEqual(
            self.client.get(detail_url).status_code, drf_status.HTTP_200_OK
        )
        self.assertEqual(
            self.client.delete(detail_url).status_code, drf_status.HTTP_200_OK
        )
        self.assertEqual(len(self.client.get(self.list_url).data), 0)

    def test_history_trimming_respects_token_budget(self):
        manager = ConversationManager(max_history_messages=10, max_history_tokens=100)
        session = manager.get_or_create_session(self.user.id, self.ws.id)
        for i in range(5):
            manager.append_turn(session.id, self.user.id, "Q" * 120, f"A{i}" * 60)

        history = manager.get_history(session.id, self.user.id)
        total_chars = sum(len(item["content"]) for item in history)
        self.assertLessEqual(total_chars, 400)
        self.assertGreater(len(history), 0)


class _FakeEmbeddingProvider(BaseEmbeddingProvider):
    model_name = "fake-embed-v1"

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            lower = text.lower()
            vectors.append(
                [
                    1.0 if "auth" in lower or "login" in lower else 0.1,
                    1.0 if "deploy" in lower or "docker" in lower else 0.1,
                    1.0 if "billing" in lower else 0.1,
                ]
            )
        return vectors


class KnowledgeBaseAndRAGTests(APITestCase):
    def setUp(self):
        self.user = UserModel.objects.create_user(
            username="rag_alice", email="rag_alice@example.com", password="Password123!"
        )
        self.outsider = UserModel.objects.create_user(
            username="rag_bob", email="rag_bob@example.com", password="Password123!"
        )
        self.ws = Workspace.objects.create(
            name="RAG WS", slug="rag-ws-p10", owner=self.user
        )
        self.ws_setting = WorkspaceSetting.objects.create(
            workspace=self.ws, ai_enabled=True, ai_file_access_enabled=True
        )
        WorkspaceMember.objects.create(
            workspace=self.ws, user=self.user, role=WorkspaceRole.OWNER
        )
        self.other_ws = Workspace.objects.create(
            name="Other RAG WS", slug="other-rag-ws-p10", owner=self.outsider
        )
        WorkspaceSetting.objects.create(
            workspace=self.other_ws, ai_enabled=True, ai_file_access_enabled=True
        )
        WorkspaceMember.objects.create(
            workspace=self.other_ws, user=self.outsider, role=WorkspaceRole.OWNER
        )
        self.embed_service = EmbeddingService(provider=_FakeEmbeddingProvider())

    def test_text_chunker_splits_with_overlap(self):
        chunker = TextChunker(chunk_size=120, chunk_overlap=20)
        text = "Sentence one about auth. " * 12
        chunks = chunker.split(text)
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk), 120)

    def test_ingestion_and_vector_search_ranks_relevant_chunk_and_isolates_workspaces(self):
        ingestor = DocumentIngestionService(
            chunker=TextChunker(chunk_size=300, chunk_overlap=30),
            embedding_service=self.embed_service,
        )
        ingestor.ingest(
            user_id=self.user.id,
            workspace_id=self.ws.id,
            title="Auth Runbook",
            content_text="JWT login flow and authentication refresh tokens.",
        )
        ingestor.ingest(
            user_id=self.user.id,
            workspace_id=self.ws.id,
            title="Deploy Guide",
            content_text="Docker deployment steps for production.",
        )
        ingestor.ingest(
            user_id=self.outsider.id,
            workspace_id=self.other_ws.id,
            title="Other WS Auth Secret",
            content_text="Secret auth token in another workspace.",
        )

        retriever = VectorRetriever(embedding_service=self.embed_service)
        results = retriever.search(
            user_id=self.user.id,
            workspace_id=self.ws.id,
            query="How does auth login work?",
            top_k=2,
        )
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["document_title"], "Auth Runbook")
        self.assertNotIn("Other WS Auth Secret", [r["document_title"] for r in results])

        # Outsider cannot search self.ws
        self.assertEqual(
            retriever.search(
                user_id=self.outsider.id,
                workspace_id=self.ws.id,
                query="auth",
            ),
            [],
        )

        # Disabling ai_file_access_enabled blocks vector retrieval
        self.ws_setting.ai_file_access_enabled = False
        self.ws_setting.save(update_fields=["ai_file_access_enabled"])
        self.assertEqual(
            retriever.search(
                user_id=self.user.id,
                workspace_id=self.ws.id,
                query="auth",
            ),
            [],
        )

    @patch("api.v1.ai.rag.embeddings.get_embedding_provider")
    def test_knowledge_api_ingest_list_search_delete(self, mock_get_provider):
        mock_get_provider.return_value = _FakeEmbeddingProvider()
        self.client.force_authenticate(user=self.user)

        docs_url = reverse("ai:ai-knowledge-documents")
        create_res = self.client.post(
            docs_url,
            {
                "workspace_id": str(self.ws.id),
                "title": "API Auth Spec",
                "content_text": "Authentication uses cookie JWT.",
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, drf_status.HTTP_201_CREATED)
        doc_id = create_res.data["id"]

        list_res = self.client.get(docs_url, {"workspace_id": str(self.ws.id)})
        self.assertEqual(list_res.status_code, drf_status.HTTP_200_OK)
        self.assertEqual(len(list_res.data), 1)

        search_res = self.client.post(
            reverse("ai:ai-knowledge-search"),
            {"workspace_id": str(self.ws.id), "query": "auth cookie"},
            format="json",
        )
        self.assertEqual(search_res.status_code, drf_status.HTTP_200_OK)
        self.assertEqual(len(search_res.data["results"]), 1)

        del_res = self.client.delete(
            reverse("ai:ai-knowledge-document-detail", args=[doc_id])
        )
        self.assertEqual(del_res.status_code, drf_status.HTTP_200_OK)


class HybridRetrievalAndIntelligenceTests(APITestCase):
    def setUp(self):
        self.user = UserModel.objects.create_user(
            username="int_alice", email="int_alice@example.com", password="Password123!"
        )
        self.outsider = UserModel.objects.create_user(
            username="int_bob", email="int_bob@example.com", password="Password123!"
        )
        self.ws = Workspace.objects.create(
            name="Intel WS", slug="intel-ws-p11", owner=self.user
        )
        WorkspaceSetting.objects.create(
            workspace=self.ws, ai_enabled=True, ai_file_access_enabled=True
        )
        WorkspaceMember.objects.create(
            workspace=self.ws, user=self.user, role=WorkspaceRole.OWNER
        )
        self.proj = Project.objects.create(
            workspace=self.ws,
            owner=self.user,
            name="Payment Gateway",
            status=ProjectStatus.AT_RISK,
        )
        self.overdue_task = Task.objects.create(
            workspace=self.ws,
            project=self.proj,
            created_by=self.user,
            title="Fix Stripe webhook",
            priority=TaskPriorities.CRITICAL,
            status=TaskStatus.IN_PROGRESS,
            due_date="2020-01-01",
        )
        embed_svc = EmbeddingService(provider=_FakeEmbeddingProvider())
        DocumentIngestionService(embedding_service=embed_svc).ingest(
            user_id=self.user.id,
            workspace_id=self.ws.id,
            project_id=self.proj.id,
            title="Auth & Webhook Decision",
            content_text="Authentication uses JWT and Stripe webhook verifies HMAC.",
        )
        self.embed_svc = embed_svc

    def test_hybrid_retriever_combines_sql_and_rag_with_source_references(self):
        retriever = HybridRetriever(
            vector_retriever=VectorRetriever(embedding_service=self.embed_svc)
        )
        scope = ContextScope(user_id=self.user.id, workspace_id=self.ws.id)
        result = retriever.retrieve(scope, "Check auth task status and Stripe webhook")
        source_types = {src["source_type"] for src in result.sources}
        self.assertIn("task", source_types)
        self.assertIn("knowledge_chunk", source_types)
        self.assertGreater(len(result.document_chunks), 0)

    @patch("api.v1.ai.services.ai_service.AIService.run", return_value="Executive summary: 1 AT_RISK project.")
    def test_workspace_intelligence_separates_facts_risks_and_recommendations(self, _mock_run):
        self.client.force_authenticate(user=self.user)
        res = self.client.post(
            reverse("ai:ai-intelligence-summary"),
            {"workspace_id": str(self.ws.id)},
            format="json",
        )
        self.assertEqual(res.status_code, drf_status.HTTP_200_OK)
        self.assertEqual(len(res.data["facts"]["overdue_tasks"]), 1)
        self.assertEqual(len(res.data["facts"]["at_risk_projects"]), 1)
        self.assertGreater(len(res.data["derived_insights"]["risks"]), 0)
        self.assertGreater(len(res.data["derived_insights"]["recommendations"]), 0)
        self.assertEqual(
            res.data["derived_insights"]["ai_summary"],
            "Executive summary: 1 AT_RISK project.",
        )
        self.assertGreater(len(res.data["sources"]), 0)

    def test_workspace_intelligence_blocks_unauthorized_user(self):
        self.client.force_authenticate(user=self.outsider)
        res = self.client.post(
            reverse("ai:ai-intelligence-summary"),
            {"workspace_id": str(self.ws.id)},
            format="json",
        )
        self.assertEqual(res.status_code, drf_status.HTTP_403_FORBIDDEN)


class Phase12EvaluationAndMonitoringTests(APITestCase):
    def setUp(self):
        ai_metrics.reset()
        self.user = UserModel.objects.create_user(
            username="p12_alice", email="p12_alice@example.com", password="Password123!"
        )
        self.outsider = UserModel.objects.create_user(
            username="p12_bob", email="p12_bob@example.com", password="Password123!"
        )
        self.ws = Workspace.objects.create(
            name="Eval WS", slug="eval-ws-p12", owner=self.user
        )
        WorkspaceSetting.objects.create(
            workspace=self.ws, ai_enabled=True, ai_file_access_enabled=True
        )
        WorkspaceMember.objects.create(
            workspace=self.ws, user=self.user, role=WorkspaceRole.OWNER
        )
        self.proj = Project.objects.create(
            workspace=self.ws, owner=self.user, name="Eval Proj", status=ProjectStatus.ACTIVE
        )
        Task.objects.create(
            workspace=self.ws,
            project=self.proj,
            created_by=self.user,
            title="Audit security",
            status=TaskStatus.TODO,
        )

    def test_intent_and_retrieval_evaluation_across_queries(self):
        samples = [
            ("What tasks are open?", "TASK_QUERY", {"tasks"}),
            ("How is Eval Proj progressing?", "PROJECT_STATUS", {"projects", "tasks"}),
            ("Give me a workspace overview", "WORKSPACE_OVERVIEW", {"projects", "tasks", "members"}),
            ("Summarize recent activity logs", "ACTIVITY_SUMMARY", {"activities", "conversations"}),
            ("Show team workload by member", "TEAM_WORKLOAD", {"members", "tasks"}),
        ]
        for query, expected_intent, expected_sources in samples:
            stub = _StubAIService(
                json.dumps(
                    {
                        "intent": expected_intent,
                        "confidence": 0.9,
                        "entities": {},
                        "needs_clarification": False,
                    }
                )
            )
            res = IntentClassifier(ai_service=stub).classify(query)
            self.assertEqual(res.intent.value, expected_intent)
            self.assertTrue(expected_sources.issubset(set(res.required_sources)))

    @patch("api.v1.ai.integrations.groq_provider.urllib.request.urlopen")
    @override_settings(AI_PROVIDER="groq", GROQ_API_KEY="gsk_test_123")
    def test_monitoring_records_latency_tokens_cost_and_errors(self, mock_urlopen):
        mock_urlopen.return_value = _FakeHTTPResponse(
            {
                "model": "openai/gpt-oss-20b",
                "choices": [{"message": {"content": "Tracked response"}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
            }
        )
        service = AIService()
        self.assertEqual(service.run("Ping"), "Tracked response")

        mock_urlopen.side_effect = TimeoutError("timed out")
        with self.assertRaises(AITimeoutError):
            service.run("Ping timeout")

        self.client.force_authenticate(user=self.user)
        metrics_res = self.client.get(reverse("ai:ai-metrics"))
        self.assertEqual(metrics_res.status_code, drf_status.HTTP_200_OK)
        self.assertEqual(metrics_res.data["total_requests"], 2)
        self.assertEqual(metrics_res.data["failed_requests"], 1)
        self.assertEqual(metrics_res.data["timeout_requests"], 1)
        self.assertEqual(metrics_res.data["total_tokens"], 150)
        self.assertGreater(metrics_res.data["estimated_cost_usd"], 0.0)

    def test_intelligence_cache_is_permission_scoped(self):
        svc = WorkspaceIntelligenceService()
        first = svc.generate_summary(
            user_id=self.user.id,
            workspace_id=self.ws.id,
            include_ai_narrative=False,
            use_cache=True,
        )
        second = svc.generate_summary(
            user_id=self.user.id,
            workspace_id=self.ws.id,
            include_ai_narrative=False,
            use_cache=True,
        )
        self.assertEqual(first, second)

        # Outsider is still blocked even when authorized user's summary is cached
        with self.assertRaises(Exception):
            svc.generate_summary(
                user_id=self.outsider.id,
                workspace_id=self.ws.id,
                include_ai_narrative=False,
                use_cache=True,
            )
