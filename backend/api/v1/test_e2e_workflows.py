import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

User = get_user_model()


class CollabrixEndToEndWorkflowTests(TransactionTestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp(prefix="collabrix_e2e_")
        self.user = User.objects.create_user(
            username="e2e_user",
            email="e2e@example.com",
            password="StrongPassword123!",
            first_name="E2E",
            last_name="Tester",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def tearDown(self):
        shutil.rmtree(self.media_dir, ignore_errors=True)

    def test_full_user_journey_workspace_project_task_search_file(self):
        with override_settings(MEDIA_ROOT=self.media_dir, TESTING=True):
            # 1. Create workspace
            ws_res = self.client.post(
                "/api/v1/workspaces/create/",
                {"name": "E2E Launchpad", "description": "End-to-end journey"},
                format="json",
            )
            self.assertIn(ws_res.status_code, (200, 201), ws_res.content)
            self.assertIn("X-Process-Time", ws_res.headers)
            ws_id = ws_res.json()["id"]

            # 2. Create project
            proj_res = self.client.post(
                "/api/v1/projects/create/",
                {
                    "workspace_id": ws_id,
                    "name": "E2E Alpha",
                    "description": "Alpha milestone",
                    "start_date": "2026-12-29",
                    "status": "ACTIVE",
                },
                format="json",
            )
            self.assertIn(proj_res.status_code, (200, 201), proj_res.content)
            proj_id = proj_res.json()["id"]

            # 3. Create task + add comment + update task
            task_res = self.client.post(
                f"/api/v1/tasks/{ws_id}/tasks/",
                {"title": "Verify E2E pipeline", "project_id": proj_id, "priority": "HIGH"},
                format="json",
            )
            self.assertEqual(task_res.status_code, 201, task_res.content)
            task_id = task_res.json()["id"]

            comment_res = self.client.post(
                f"/api/v1/tasks/{task_id}/comments/",
                {"content": "Initial E2E check"},
                format="json",
            )
            self.assertEqual(comment_res.status_code, 201, comment_res.content)

            patch_res = self.client.patch(
                f"/api/v1/tasks/{task_id}/",
                {"status": "COMPLETED"},
                format="json",
            )
            self.assertEqual(patch_res.status_code, 200, patch_res.content)
            self.assertEqual(patch_res.json()["status"], "COMPLETED")

            # 4. Global search finds workspace, project, and task
            search_res = self.client.get("/api/v1/search/", {"q": "E2E"})
            self.assertEqual(search_res.status_code, 200)
            self.assertGreaterEqual(search_res.json()["counts"]["workspaces"], 1)
            self.assertGreaterEqual(search_res.json()["counts"]["projects"], 1)
            self.assertGreaterEqual(search_res.json()["counts"]["tasks"], 1)

            # 5. Upload & download file
            upload = SimpleUploadedFile("e2e.txt", b"e2e-data", content_type="text/plain")
            up_res = self.client.post(f"/api/v1/workspaces/{ws_id}/files/", {"file": upload})
            self.assertEqual(up_res.status_code, 200)
            file_id = up_res.json()["id"]

            dl_res = self.client.get(f"/api/v1/files/{file_id}/download/")
            self.assertEqual(dl_res.status_code, 200)
            self.assertEqual(b"".join(dl_res.streaming_content), b"e2e-data")
            dl_res.close()

            # 6. Check notifications pagination endpoint
            notif_res = self.client.get("/api/v1/notifications/all/", {"page": 1, "page_size": 10})
            self.assertEqual(notif_res.status_code, 200)
            self.assertIn("pagination", notif_res.json())

    def test_create_workspace_with_logo_returns_logo_url(self):
        with override_settings(MEDIA_ROOT=self.media_dir, TESTING=True):
            logo = SimpleUploadedFile("ws_logo.png", b"\x89PNG\r\n\x1a\n", content_type="image/png")
            res = self.client.post(
                "/api/v1/workspaces/create/",
                {"name": "Branded Workspace", "description": "Has logo", "logo": logo},
            )
            self.assertEqual(res.status_code, 200, res.content)
            self.assertTrue(res.json().get("logo"))
